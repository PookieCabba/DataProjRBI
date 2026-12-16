"""Mocked unit tests for CacheBackend, InMemoryBackend, and fail-open HazelcastBackend."""

import json
import logging
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from api.main import app, reset_rate_limits
from cache import clear_all_caches, reset_cache_backend, set_cache_backend
from cache.backends import CacheBackend, HazelcastBackend, InMemoryBackend
from cache.result_cache import deserialize_dataframe_json, serialize_dataframe_json
from config import Config
from pipeline.run import answer_question


def _test_config(cache_backend: str = "memory", ttl_seconds: int = 1800) -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        cache_enabled=True,
        cache_max_entries=100,
        cache_ttl_seconds=ttl_seconds,
        cache_backend=cache_backend,
    )


class _FakeBlockingMap:
    """In-memory fake mimicking hazelcast BlockingMap."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.put_ttls: list[int] = []

    def get(self, key: str) -> str | None:
        return self.store.get(key)

    def put(self, key: str, value: str, ttl: int = 0) -> None:
        self.put_ttls.append(ttl)
        self.store[key] = value

    def delete(self, key: str) -> None:
        self.store.pop(key, None)

    def clear(self) -> None:
        self.store.clear()

    def size(self) -> int:
        return len(self.store)


class _FakeMapWrapper:
    def __init__(self, bmap: _FakeBlockingMap) -> None:
        self._bmap = bmap

    def blocking(self) -> _FakeBlockingMap:
        return self._bmap


class _FakeHazelcastClient:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.maps: dict[str, _FakeBlockingMap] = {}

    def get_map(self, name: str) -> _FakeMapWrapper:
        if name not in self.maps:
            self.maps[name] = _FakeBlockingMap()
        return _FakeMapWrapper(self.maps[name])


class _FakeCacheBackend(CacheBackend):
    """Minimal fake CacheBackend implementation for testing."""

    def __init__(self) -> None:
        self.data: dict[str, dict[str, str]] = {}
        self.ttls: list[int] = []
        self.hits = 0
        self.misses = 0

    def get(self, map_name: str, key: str, ttl_seconds: int = 1800) -> str | None:
        val = self.data.get(map_name, {}).get(key)
        if val is None:
            self.misses += 1
        else:
            self.hits += 1
        return val

    def set(self, map_name: str, key: str, value: str, ttl_seconds: int = 1800) -> None:
        self.ttls.append(ttl_seconds)
        self.data.setdefault(map_name, {})[key] = value

    def delete(self, map_name: str, key: str) -> None:
        self.data.get(map_name, {}).pop(key, None)

    def clear(self, map_name: str | None = None) -> dict[str, int]:
        if map_name is not None:
            cnt = len(self.data.get(map_name, {}))
            self.data.pop(map_name, None)
            return {map_name: cnt}
        counts = {k: len(v) for k, v in self.data.items()}
        self.data.clear()
        return counts

    def stats(self) -> dict[str, Any]:
        return {
            "backend": "fake",
            "maps": {
                name: {
                    "size": len(self.data.get(name, {})),
                    "hits": self.hits,
                    "misses": self.misses,
                }
                for name in ("result", "sql", "explanation")
            },
        }


@pytest.fixture(autouse=True)
def _clean_cache_state() -> None:
    reset_cache_backend()
    reset_rate_limits()
    yield
    reset_cache_backend()


def test_dataframe_json_round_trip() -> None:
    """DataFrames serialize via JSON (orient='split', date_format='iso') and deserialize back."""
    df = pd.DataFrame(
        {
            "UCIC": ["UC001", "UC002"],
            "cnt": [10, 25],
            "created": pd.to_datetime(["2024-01-15", "2024-06-30"]),
        }
    )
    raw = serialize_dataframe_json(df, max_rows=500)
    parsed = json.loads(raw)
    assert "dataframe_json" in parsed
    assert parsed["columns"] == ["UCIC", "cnt", "created"]

    restored = deserialize_dataframe_json(raw)
    assert restored is not None
    assert list(restored.columns) == ["UCIC", "cnt", "created"]
    assert restored["UCIC"].tolist() == ["UC001", "UC002"]
    assert restored["cnt"].tolist() == [10, 25]

    empty_df = pd.DataFrame(columns=["A", "B"])
    restored_empty = deserialize_dataframe_json(serialize_dataframe_json(empty_df))
    assert restored_empty is not None
    assert restored_empty.empty
    assert list(restored_empty.columns) == ["A", "B"]


def test_hazelcast_backend_passes_ttl_to_put_and_reports_stats() -> None:
    """HazelcastBackend passes ttl_seconds to blocking().put and reports hazelcast stats."""
    fake_client = _FakeHazelcastClient()
    backend = HazelcastBackend(
        cluster_name="dev",
        cluster_members=("127.0.0.1:5701",),
        map_prefix="nl2sql",
        client_factory=lambda **kw: fake_client,
    )
    assert backend.active_backend == "hazelcast"

    backend.set("sql", "k1", '{"sql": "SELECT 1"}', ttl_seconds=450)
    assert fake_client.maps["nl2sql_sql"].put_ttls == [450]
    assert backend.get("sql", "k1") == '{"sql": "SELECT 1"}'
    assert backend.get("sql", "missing") is None

    st = backend.stats()
    assert st["backend"] == "hazelcast"
    assert st["maps"]["sql"] == {"size": 1, "hits": 1, "misses": 1}


def test_hazelcast_fail_open_logs_one_warning_and_retries_after_60s(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unreachable Hazelcast logs ONE warning, falls back to InMemoryBackend, retries after 60s."""
    now = [100.0]
    monkeypatch.setattr("cache.backends.time.monotonic", lambda: now[0])

    connect_calls = {"n": 0}

    def failing_factory(**kwargs: Any) -> Any:
        connect_calls["n"] += 1
        raise ConnectionError("Hazelcast down")

    with caplog.at_level(logging.WARNING, logger="cache.backends"):
        backend = HazelcastBackend(
            retry_interval_seconds=60.0,
            client_factory=failing_factory,
        )
        assert backend.active_backend == "memory"
        backend.set("sql", "k1", '{"sql": "SELECT 1"}', ttl_seconds=120)
        assert backend.get("sql", "k1") == '{"sql": "SELECT 1"}'

        # Within 60s: no retry, no second warning
        now[0] = 130.0
        assert backend.get("sql", "k1") == '{"sql": "SELECT 1"}'
        assert connect_calls["n"] == 1

        # After 60s: retries once, still fails open without raising
        now[0] = 161.0
        assert backend.get("sql", "k1") == '{"sql": "SELECT 1"}'
        assert connect_calls["n"] == 2

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert backend.stats()["backend"] == "memory"


@pytest.mark.parametrize("backend_kind", ["memory", "hazelcast", "fake"])
def test_identical_question_twice_zero_llm_calls_on_all_backends(
    monkeypatch: pytest.MonkeyPatch,
    backend_kind: str,
) -> None:
    """Asking the identical question twice makes 0 LLM calls on the second run on every backend."""
    cfg = _test_config(cache_backend="memory" if backend_kind != "hazelcast" else "hazelcast", ttl_seconds=900)
    if backend_kind == "memory":
        set_cache_backend(InMemoryBackend(max_entries=100))
    elif backend_kind == "hazelcast":
        fake_client = _FakeHazelcastClient()
        set_cache_backend(HazelcastBackend(client_factory=lambda **kw: fake_client))
    else:
        set_cache_backend(_FakeCacheBackend())

    llm_calls = {"sql": 0, "explain": 0, "chart": 0}

    def fake_sql(*args: object, **kwargs: object) -> str:
        llm_calls["sql"] += 1
        return "SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER"

    def fake_explain(*args: object, **kwargs: object) -> str:
        llm_calls["explain"] += 1
        return "Customer counts by gender."

    def fake_chart(*args: object, **kwargs: object) -> str:
        llm_calls["chart"] += 1
        return json.dumps({"chart": "none"})

    monkeypatch.setattr("pipeline.sql_generator.generate", fake_sql)
    monkeypatch.setattr("pipeline.explainer.generate", fake_explain)
    monkeypatch.setattr("pipeline.charts.generate", fake_chart)

    r1 = answer_question("Count customers by gender", config=cfg)
    assert r1.error is None
    assert r1.cache == {"sql": "miss", "result": "miss", "explanation": "miss"}
    assert llm_calls == {"sql": 1, "explain": 1, "chart": 1}

    r2 = answer_question("count customers by gender", config=cfg)
    assert r2.error is None
    assert r2.cache == {"sql": "hit", "result": "hit", "explanation": "hit"}
    assert llm_calls == {"sql": 1, "explain": 1, "chart": 1}


def test_api_cache_stats_includes_active_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    """GET /api/cache/stats reports active backend and per-map hits, misses, and sizes."""
    fake_client = _FakeHazelcastClient()
    set_cache_backend(HazelcastBackend(client_factory=lambda **kw: fake_client))
    monkeypatch.setattr("api.main.load_config", lambda: _test_config(cache_backend="hazelcast"))

    client = TestClient(app)
    resp = client.get("/api/cache/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert body["backend"] == "hazelcast"
    assert set(body["caches"].keys()) == {"result", "sql", "explanation"}
    for m in body["caches"].values():
        assert set(m.keys()) == {"size", "hits", "misses"}

