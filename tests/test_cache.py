"""Mocked unit and API tests for cache/result_cache.py, cache/sql_cache.py, and cache endpoints."""

import json
import os
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from api.main import app, reset_rate_limits
from cache import clear_all_caches
from cache.result_cache import get_cached_result, set_cached_result
from cache.sql_cache import get_cached_sql, set_cached_sql
from config import Config
from pipeline.run import answer_question


def _test_config(
    db_path: Path = Path("data/nl2sql.db"),
    cache_enabled: bool = True,
    cache_max_entries: int = 100,
    cache_ttl_seconds: int = 1800,
) -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=db_path,
        max_rows=500,
        query_timeout_seconds=10,
        cache_enabled=cache_enabled,
        cache_max_entries=cache_max_entries,
        cache_ttl_seconds=cache_ttl_seconds,
    )


@pytest.fixture(autouse=True)
def _clean_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_all_caches()
    reset_rate_limits()
    monkeypatch.setattr("api.main.load_config", lambda: _test_config())


def test_result_cache_whitespace_and_case_variants_hit(tmp_path: Path) -> None:
    """Normalized SQL (lowercase, collapsed whitespace, no trailing ;) hits result cache."""
    db_file = tmp_path / "test.db"
    db_file.write_bytes(b"sqlite-placeholder")
    df = pd.DataFrame({"cnt": [42]})

    set_cached_result("  SELECT   COUNT(*)  AS cnt FROM customer;  ", db_file, df)
    hit = get_cached_result("select count(*) as cnt\nfrom   customer", db_file)
    assert hit is not None
    assert hit.equals(df)


def test_result_cache_invalidates_when_db_file_changes(tmp_path: Path) -> None:
    """Modifying the DB file (size/mtime) invalidates the result cache key."""
    db_file = tmp_path / "test.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE t (x INTEGER)")
    conn.execute("INSERT INTO t VALUES (1)")
    conn.commit()
    conn.close()

    df = pd.DataFrame({"x": [1]})
    set_cached_result("SELECT x FROM t", db_file, df)
    assert get_cached_result("SELECT x FROM t", db_file) is not None

    # Modify DB file (changes size and mtime_ns)
    conn = sqlite3.connect(db_file)
    conn.execute("INSERT INTO t VALUES (2)")
    conn.commit()
    conn.close()
    st = db_file.stat()
    os.utime(db_file, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))

    assert get_cached_result("SELECT x FROM t", db_file) is None


def test_cache_ttl_expiry(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Entries expire after CACHE_TTL_SECONDS."""
    db_file = tmp_path / "test.db"
    db_file.write_bytes(b"v1")

    now = [1000.0]
    monkeypatch.setattr("cache._lru.time.monotonic", lambda: now[0])

    set_cached_result("SELECT 1", db_file, pd.DataFrame({"a": [1]}))
    assert get_cached_result("SELECT 1", db_file, ttl_seconds=60) is not None

    now[0] = 1061.0
    assert get_cached_result("SELECT 1", db_file, ttl_seconds=60) is None


def test_cache_lru_eviction(tmp_path: Path) -> None:
    """Least-recently-used entry is evicted when CACHE_MAX_ENTRIES is exceeded."""
    db_file = tmp_path / "test.db"
    db_file.write_bytes(b"v1")

    set_cached_result("SELECT 1", db_file, pd.DataFrame({"a": [1]}), max_entries=2)
    set_cached_result("SELECT 2", db_file, pd.DataFrame({"a": [2]}), max_entries=2)
    # Touch SELECT 1 so SELECT 2 becomes LRU
    assert get_cached_result("SELECT 1", db_file, max_entries=2) is not None

    set_cached_result("SELECT 3", db_file, pd.DataFrame({"a": [3]}), max_entries=2)

    assert get_cached_result("SELECT 2", db_file, max_entries=2) is None
    assert get_cached_result("SELECT 1", db_file, max_entries=2) is not None
    assert get_cached_result("SELECT 3", db_file, max_entries=2) is not None


def test_failures_and_cannot_answer_are_not_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    """Failed SQL queries and CANNOT_ANSWER are never stored in sql_cache."""
    cfg = _test_config()
    set_cached_sql("What is the weather?", "TABLE customer (UCIC TEXT)", "CANNOT_ANSWER")
    assert get_cached_sql("What is the weather?", "TABLE customer (UCIC TEXT)") is None

    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: "SELECT nonexistent_col FROM nonexistent_table",
    )
    res = answer_question("Show nonexistent data", config=cfg)
    assert res.error is not None
    assert res.cache == {"sql": "miss", "result": "miss", "explanation": "miss"}

    # Second call still attempts SQL generation (not cached)
    calls = {"n": 0}

    def counting_gen(*args: object, **kwargs: object) -> str:
        calls["n"] += 1
        return "CANNOT_ANSWER"

    monkeypatch.setattr("pipeline.sql_generator.generate", counting_gen)
    res2 = answer_question("Show nonexistent data", config=cfg)
    assert res2.error is not None
    assert calls["n"] == 1


def test_identical_question_twice_makes_zero_llm_calls_on_second(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Asking the identical question twice makes 0 LLM calls on the second run."""
    cfg = _test_config()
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

    first = answer_question("Count customers by gender", config=cfg)
    assert first.error is None
    assert first.cache == {"sql": "miss", "result": "miss", "explanation": "miss"}
    assert llm_calls == {"sql": 1, "explain": 1, "chart": 1}

    second = answer_question("  count   customers by   gender  ", config=cfg)
    assert second.error is None
    assert second.cache == {"sql": "hit", "result": "hit", "explanation": "hit"}
    assert second.explanation == "Customer counts by gender."
    assert llm_calls == {"sql": 1, "explain": 1, "chart": 1}


def test_cache_api_stats_and_clear_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    """GET /api/cache/stats and POST /api/cache/clear report and reset cache state."""
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: "SELECT COUNT(*) AS cnt FROM customer",
    )
    monkeypatch.setattr(
        "pipeline.explainer.generate",
        lambda *args, **kwargs: "Total count.",
    )
    monkeypatch.setattr(
        "pipeline.charts.generate",
        lambda *args, **kwargs: '{"chart": "none"}',
    )

    client = TestClient(app)
    resp1 = client.post("/api/ask", json={"question": "How many customers?"})
    assert resp1.status_code == 200
    assert resp1.json()["cache"] == {"sql": "miss", "result": "miss", "explanation": "miss"}

    resp2 = client.post("/api/ask", json={"question": "How many customers?"})
    assert resp2.status_code == 200
    assert resp2.json()["cache"] == {"sql": "hit", "result": "hit", "explanation": "hit"}

    stats_resp = client.get("/api/cache/stats")
    assert stats_resp.status_code == 200
    stats_data = stats_resp.json()
    assert stats_data["enabled"] is True
    assert stats_data["caches"]["sql"]["hits"] == 1
    assert stats_data["caches"]["result"]["hits"] == 1
    assert stats_data["caches"]["explanation"]["hits"] == 1

    clear_resp = client.post("/api/cache/clear")
    assert clear_resp.status_code == 200
    assert clear_resp.json()["status"] == "ok"

    stats_after = client.get("/api/cache/stats").json()
    assert stats_after["caches"]["sql"]["size"] == 0
    assert stats_after["caches"]["result"]["size"] == 0
    assert stats_after["caches"]["explanation"]["size"] == 0

