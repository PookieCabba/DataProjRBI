"""A follow-up transform on a result that hit the row cap must re-query the DB, not reuse the cut-off rows."""

import json
from pathlib import Path

import pandas as pd
import pytest

from chat import orchestrator, sessions
from chat.state import build_data_state
from config import Config


def _cfg(max_rows: int) -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=max_rows,
        query_timeout_seconds=10,
    )


@pytest.fixture(autouse=True)
def _clean_sessions() -> None:
    sessions.clear_all()


def _store(session_id: str, n_rows: int) -> None:
    df = pd.DataFrame({"UCIC": [f"U{i:03d}" for i in range(n_rows)], "AGE": list(range(n_rows))})
    sessions.append_turn(session_id, "List customers", "data", f"{n_rows} rows")
    sessions.set_last_data_state(
        session_id,
        build_data_state(
            question="List customers",
            standalone_question="List customers",
            sql="SELECT UCIC, AGE FROM customer",
            dataframe=df,
        ),
    )


def _route_as_transform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Oldest 3 customers",
                "sub_questions": [],
                "followup_type": "transform_result",
                "reason": "test",
            }
        ),
    )


def test_capped_result_goes_to_refine_sql(monkeypatch: pytest.MonkeyPatch) -> None:
    _store("s-cap", n_rows=5)
    _route_as_transform(monkeypatch)
    monkeypatch.setattr(
        "chat.orchestrator.generate",
        lambda *args, **kwargs: pytest.fail("transform LLM must not be called on a capped result"),
    )
    calls: list[str] = []

    def fake_refine(last_data, followup_message, standalone, cfg):
        calls.append(followup_message)
        df = pd.DataFrame({"UCIC": ["U999"], "AGE": [99]})
        return "SELECT UCIC, AGE FROM customer ORDER BY AGE DESC LIMIT 3", df, [], None, "Re-queried.", None, {}

    monkeypatch.setattr("chat.orchestrator._run_refine_sql", fake_refine)

    resp = orchestrator.handle("s-cap", "show the oldest 3", config=_cfg(max_rows=5))
    assert calls == ["show the oldest 3"]
    assert resp.followup_type == "refine_sql"
    assert resp.source == "db"
    assert resp.rows == [["U999", 99]]


def test_uncapped_result_still_uses_pandas_transform(monkeypatch: pytest.MonkeyPatch) -> None:
    _store("s-small", n_rows=4)
    _route_as_transform(monkeypatch)
    monkeypatch.setattr(
        "chat.orchestrator.generate",
        lambda *args, **kwargs: json.dumps([{"op": "sort", "column": "AGE", "ascending": False}, {"op": "limit", "n": 1}]),
    )
    monkeypatch.setattr("chat.orchestrator.explain", lambda **kwargs: "Oldest one.")
    monkeypatch.setattr(
        "chat.orchestrator._run_refine_sql",
        lambda **kwargs: pytest.fail("refine_sql must not run for a small, complete result"),
    )

    resp = orchestrator.handle("s-small", "show the oldest", config=_cfg(max_rows=5))
    assert resp.followup_type == "transform_result"
    assert resp.source == "previous_result"
    assert resp.rows == [["U003", 3]]
