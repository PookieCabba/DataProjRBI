"""Mocked unit tests for data follow-ups (state, router, orchestrator)."""

import json
from pathlib import Path

import pandas as pd
import pytest

from chat import orchestrator, sessions
from chat.router import route_question
from chat.state import MAX_STORED_ROWS, build_data_state
from config import Config


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
    )


@pytest.fixture(autouse=True)
def _clean_sessions() -> None:
    sessions.clear_all()


def test_build_data_state_caps_rows_at_2000_and_builds_summary() -> None:
    """DataSessionState caps stored rows at 2000 and computes numeric summary_stats."""
    df = pd.DataFrame({"branch": [f"B{i}" for i in range(2500)], "cnt": list(range(2500))})
    state = build_data_state(
        question="Count by branch",
        standalone_question="Count by branch",
        sql="SELECT branch, cnt FROM t",
        dataframe=df,
    )
    assert state.row_count == MAX_STORED_ROWS
    assert len(state.dataframe) == MAX_STORED_ROWS
    assert state.columns == ["branch", "cnt"]
    assert state.summary_stats["numeric_stats"]["cnt"]["max"] == 1999


@pytest.mark.parametrize("ftype", ["refine_sql", "transform_result", "explain_result", "new_query"])
def test_router_followup_type_when_prev_was_data(
    monkeypatch: pytest.MonkeyPatch, ftype: str
) -> None:
    """Router returns followup_type when previous assistant turn had route=data."""
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Follow up question",
                "sub_questions": [],
                "followup_type": ftype,
                "reason": "test",
            }
        ),
    )
    history = [
        {"role": "user", "content": "Count accounts by branch"},
        {"role": "assistant", "content": "Returned 5 branches.", "route": "data"},
    ]
    res = route_question("only top 3", history=history, config=_test_config())
    assert res["route"] == "data"
    assert res["followup_type"] == ftype


def test_router_followup_type_none_when_prev_not_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """Router sets followup_type=None when previous turn was not data."""
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Count accounts by branch",
                "sub_questions": [],
                "followup_type": "refine_sql",
                "reason": "test",
            }
        ),
    )
    res = route_question("Count accounts by branch", history=[], config=_test_config())
    assert res["route"] == "data"
    assert res["followup_type"] is None


def test_orchestrator_new_query_stores_state_and_sets_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Initial data query stores DataSessionState and returns source='db'."""
    cfg = _test_config()
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Count customers by gender",
                "sub_questions": [],
                "reason": "DB query",
            }
        ),
    )
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: "SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER",
    )
    monkeypatch.setattr(
        "pipeline.explainer.generate",
        lambda *args, **kwargs: "There are M and F customers.",
    )
    monkeypatch.setattr(
        "pipeline.charts.generate",
        lambda *args, **kwargs: '{"chart": "none"}',
    )

    resp = orchestrator.handle("s-new", "Count customers by gender", config=cfg)
    assert resp.route == "data"
    assert resp.source == "db"
    assert resp.followup_type is None
    assert resp.error is None

    state = sessions.get_last_data_state("s-new")
    assert state is not None
    assert state.sql == "SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER"
    assert state.row_count > 0


def test_orchestrator_refine_sql_passes_previous_sql_and_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """refine_sql sends previous question, previous SQL, and follow-up to SQL generator."""
    cfg = _test_config()
    initial_df = pd.DataFrame({"CUST_GENDER": ["M", "F"], "cnt": [60, 40]})
    sessions.append_turn("s-ref", "Count by gender", "data", "60 M, 40 F")
    sessions.set_last_data_state(
        "s-ref",
        build_data_state(
            question="Count by gender",
            standalone_question="Count by gender",
            sql="SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER",
            dataframe=initial_df,
        ),
    )

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Count senior citizens by gender",
                "sub_questions": [],
                "followup_type": "refine_sql",
                "reason": "Adds senior filter",
            }
        ),
    )

    captured_prompts: list[str] = []

    def fake_sql_gen(**kwargs: object) -> str:
        captured_prompts.append(str(kwargs.get("question", "")))
        return (
            "SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer "
            "WHERE SENIOR_CITIZEN_FLAG = 'Y' GROUP BY CUST_GENDER"
        )

    monkeypatch.setattr("chat.orchestrator.generate_sql", fake_sql_gen)
    monkeypatch.setattr(
        "chat.orchestrator.explain",
        lambda **kwargs: "Refined senior citizen counts by gender.",
    )
    monkeypatch.setattr(
        "chat.orchestrator.suggest_chart",
        lambda **kwargs: {"chart": "none"},
    )

    resp = orchestrator.handle("s-ref", "only seniors", config=cfg)
    assert resp.followup_type == "refine_sql"
    assert resp.source == "db"
    assert resp.error is None
    assert "Previous SQL:" in captured_prompts[0]
    assert "modify the previous SQL to satisfy the new request; keep everything else" in captured_prompts[0]
    assert "SENIOR_CITIZEN_FLAG" in (resp.sql or "")


def test_orchestrator_transform_result_applies_pandas_ops_without_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """transform_result applies sort, filter, add_percentage, limit, chart on stored DataFrame."""
    cfg = _test_config()
    initial_df = pd.DataFrame(
        {
            "branch": ["Pune", "Mumbai", "Delhi", "Goa"],
            "cnt": [20, 50, 30, 0],
        }
    )
    sessions.append_turn("s-tr", "Count by branch", "data", "4 branches")
    sessions.set_last_data_state(
        "s-tr",
        build_data_state(
            question="Count by branch",
            standalone_question="Count by branch",
            sql="SELECT branch, cnt FROM customer GROUP BY branch",
            dataframe=initial_df,
        ),
    )

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Filter > 0, add pct, sort desc, top 2, bar chart",
                "sub_questions": [],
                "followup_type": "transform_result",
                "reason": "Transforms shown rows",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.generate",
        lambda *args, **kwargs: json.dumps(
            [
                {"op": "filter", "column": "cnt", "operator": ">", "value": 0},
                {"op": "add_percentage", "column": "cnt", "name": "pct"},
                {"op": "sort", "column": "cnt", "ascending": False},
                {"op": "limit", "n": 2},
                {"op": "chart", "type": "bar", "x": "branch", "y": "cnt", "title": "Top 2"},
            ]
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.explain",
        lambda **kwargs: "Mumbai leads with 50% followed by Delhi at 30%.",
    )
    # Fail loudly if DB or SQL generator is touched
    monkeypatch.setattr(
        "chat.orchestrator.execute_sql",
        lambda *args, **kwargs: pytest.fail("DB should not be called for transform_result"),
    )
    monkeypatch.setattr(
        "chat.orchestrator.generate_sql",
        lambda *args, **kwargs: pytest.fail("SQL generator should not be called for transform_result"),
    )

    resp = orchestrator.handle("s-tr", "top 2 with percentage as a bar chart", config=cfg)
    assert resp.followup_type == "transform_result"
    assert resp.source == "previous_result"
    assert resp.columns == ["branch", "cnt", "pct"]
    assert resp.row_count == 2
    assert resp.rows[0] == ["Mumbai", 50, 50.0]
    assert resp.rows[1] == ["Delhi", 30, 30.0]
    assert resp.chart is not None
    assert resp.chart["spec"]["chart"] == "bar"


def test_orchestrator_transform_result_falls_back_to_refine_sql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When transform_result op references a missing column, it falls back to refine_sql."""
    cfg = _test_config()
    initial_df = pd.DataFrame({"CUST_GENDER": ["M", "F"], "cnt": [60, 40]})
    sessions.append_turn("s-fb", "Count by gender", "data", "60 M, 40 F")
    sessions.set_last_data_state(
        "s-fb",
        build_data_state(
            question="Count by gender",
            standalone_question="Count by gender",
            sql="SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER",
            dataframe=initial_df,
        ),
    )

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Filter by nonexistent column",
                "sub_questions": [],
                "followup_type": "transform_result",
                "reason": "Transform attempt",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.generate",
        lambda *args, **kwargs: json.dumps(
            [{"op": "filter", "column": "COM_AREA_PINCODE", "operator": "==", "value": "400001"}]
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.generate_sql",
        lambda **kwargs: "SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer WHERE COM_AREA_PINCODE = '400001' GROUP BY CUST_GENDER",
    )
    monkeypatch.setattr(
        "chat.orchestrator.explain",
        lambda **kwargs: "Filtered in SQL via fallback.",
    )
    monkeypatch.setattr(
        "chat.orchestrator.suggest_chart",
        lambda **kwargs: {"chart": "none"},
    )

    resp = orchestrator.handle("s-fb", "only pincode 400001", config=cfg)
    assert resp.followup_type == "refine_sql"
    assert resp.source == "db"
    assert resp.error is None
    assert "400001" in (resp.sql or "")


def test_orchestrator_explain_result_uses_stored_summary_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """explain_result calls explainer on stored DataFrame without touching SQL or DB."""
    cfg = _test_config()
    initial_df = pd.DataFrame({"CUST_GENDER": ["M", "F"], "cnt": [600, 40]})
    sessions.append_turn("s-exp", "Count by gender", "data", "600 M, 40 F")
    sessions.set_last_data_state(
        "s-exp",
        build_data_state(
            question="Count by gender",
            standalone_question="Count by gender",
            sql="SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER",
            dataframe=initial_df,
        ),
    )

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Why is the first one so high?",
                "sub_questions": [],
                "followup_type": "explain_result",
                "reason": "Asks about shown numbers",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.explain",
        lambda **kwargs: "M has 600 rows compared to 40 for F in the shown summary.",
    )
    monkeypatch.setattr(
        "chat.orchestrator.execute_sql",
        lambda *args, **kwargs: pytest.fail("DB should not be called for explain_result"),
    )

    resp = orchestrator.handle("s-exp", "why is the first one so high?", config=cfg)
    assert resp.followup_type == "explain_result"
    assert resp.source == "previous_result"
    assert "600" in resp.answer
    assert resp.row_count == 2
