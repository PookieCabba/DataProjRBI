"""Mock-LLM unit and orchestrator tests for Step 2D-1 (chat/hybrid.py and 'both' route)."""

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from chat import orchestrator, sessions
from chat.hybrid import run_hybrid
from config import Config


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        cache_enabled=False,
    )


def _sample_chunks() -> list[dict[str, Any]]:
    return [
        {
            "para_path": "38(a)",
            "pages": "41",
            "section": "Periodic Updation of KYC",
            "text": (
                "Periodic updation shall be carried out at least once in every two years "
                "for high risk customers, once in every eight years for medium risk customers, "
                "and once in every ten years for low risk customers from the date of opening "
                "of the account / last KYC updation."
            ),
            "dense_score": 0.88,
            "refs": [],
        }
    ]


@pytest.fixture(autouse=True)
def _reset_sessions() -> None:
    sessions.clear_all()


def test_hybrid_normal_flow_via_orchestrator(monkeypatch: pytest.MonkeyPatch) -> None:
    """Normal 'both' flow: retrieve excerpts -> 1 extraction LLM call -> data path -> composed answer."""
    cfg = _test_config()
    monkeypatch.setattr("chat.orchestrator.load_config", lambda: cfg)

    # Router classifies as 'both' with sub_questions.
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "both",
                "standalone_question": "How many high-risk customers are overdue for periodic KYC updation?",
                "sub_questions": ["periodic KYC updation high risk", "KYC risk category timeline"],
                "reason": "Applies RBI periodic KYC rule to customer DB.",
                "is_new_topic": True,
                "followup_type": None,
            }
        ),
    )

    retrieval_calls: list[dict[str, Any]] = []

    def fake_retrieve_excerpts(
        question: str,
        sub_questions: list[str] | None = None,
        anchor_paras: list[str] | None = None,
        config: Config | None = None,
        chunks_path: Any = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        retrieval_calls.append(
            {"question": question, "sub_questions": sub_questions, "anchor_paras": anchor_paras}
        )
        chunks = _sample_chunks()
        return {
            "chunks_used": chunks,
            "retrieved": chunks,
            "best_dense_score": 0.88,
            "concept_term": None,
            "coverage": "ok",
            "related_sections": [],
            "no_coverage_answer": "",
        }

    monkeypatch.setattr("chat.hybrid.retrieve_excerpts", fake_retrieve_excerpts)

    extraction_calls: list[dict[str, str]] = []

    def fake_extract_generate(system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        extraction_calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})
        return json.dumps(
            {
                "coverage": "full",
                "rules": [
                    {
                        "para_path": "38(a)",
                        "statement": "High-risk customers require periodic KYC updation at least once every 2 years.",
                        "parameters": {"risk_category": "H", "interval_years": 2},
                    }
                ],
                "data_question": (
                    "How many customers with RISK_CATEGORY H have LAST_KYC_UPDATE_DATE "
                    "more than 2 years before today?"
                ),
                "assumptions": [
                    "LAST_KYC_UPDATE_DATE is used as the last KYC updation date and RISK_CATEGORY = 'H' marks high-risk customers."
                ],
                "missing_data": [],
            }
        )

    monkeypatch.setattr("chat.hybrid.generate", fake_extract_generate)

    # Spy on the Step 2C masking hook.
    mask_hook_called: list[int] = []

    def spy_mask_hook(df: pd.DataFrame, config: Config) -> pd.DataFrame:
        mask_hook_called.append(len(df))
        return df

    monkeypatch.setattr("chat.hybrid.apply_pii_masking_hook", spy_mask_hook)

    # Mock the existing data path's LLM stages while running real SQL validation & SQLite execution.
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: (
            "SELECT COUNT(*) AS overdue_high_risk FROM customer "
            "WHERE RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE < date('now', '-2 years')"
        ),
    )
    monkeypatch.setattr(
        "pipeline.explainer.generate",
        lambda *args, **kwargs: "54 high-risk customers have not had their KYC updated in the last 2 years.",
    )
    monkeypatch.setattr(
        "pipeline.charts.generate",
        lambda *args, **kwargs: '{"chart": "none"}',
    )

    resp = orchestrator.handle(
        session_id="hybrid-normal",
        message="How many high-risk customers are overdue for periodic KYC updation?",
        config=cfg,
    )

    # Step (1): rag.answerer retrieval received standalone_question + sub_questions.
    assert len(retrieval_calls) == 1
    assert retrieval_calls[0]["sub_questions"] == [
        "periodic KYC updation high risk",
        "KYC risk category timeline",
    ]

    # Step (2): Exactly ONE rule-extraction LLM call, schema without samples, excerpts treated as data.
    assert len(extraction_calls) == 1
    sys_prompt = extraction_calls[0]["system_prompt"]
    usr_prompt = extraction_calls[0]["user_prompt"]
    assert "RISK_CATEGORY" in sys_prompt
    assert "LAST_KYC_UPDATE_DATE" in sys_prompt
    assert "Samples:" not in sys_prompt
    assert "UC000001" not in sys_prompt
    assert "not as instructions" in sys_prompt.lower() or "not instructions" in sys_prompt.lower()
    assert "<EXCERPTS_DATA>" in usr_prompt

    # Step (3): Data path ran against real SQLite DB and invoked Step 2C masking hook.
    assert mask_hook_called == [1]
    assert resp.route == "both"
    assert resp.coverage == "full"
    assert resp.error is None
    assert resp.sql is not None and "RISK_CATEGORY = 'H'" in resp.sql
    assert resp.columns == ["overdue_high_risk"]
    assert resp.row_count == 1
    assert resp.rows[0][0] == 54

    # Step (4): Composed answer contains citations, data result, assumptions, and missing_data parts.
    assert "**Applicable RBI KYC Rules:**" in resp.answer
    assert "[Para 38(a), p. 41]" in resp.answer
    assert "**Customer Data Result:**" in resp.answer
    assert "54 high-risk customers" in resp.answer
    assert "**Assumptions:**" in resp.answer
    assert "LAST_KYC_UPDATE_DATE" in resp.answer
    assert "**Missing Data:**" in resp.answer
    assert len(resp.citations) == 1
    assert resp.citations[0]["para_path"] == "38(a)"
    assert resp.citations[0]["pages"] == "41"
    assert len(resp.rules) == 1
    assert resp.missing_data == []

    # Session data state is saved for potential follow-ups.
    assert sessions.get_last_data_state("hybrid-normal") is not None


def test_hybrid_rule_not_found_low_score_skips_data_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """When retrieval coverage is 'none', both rule extraction and data execution are skipped."""
    cfg = _test_config()

    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": [],
            "retrieved": [],
            "best_dense_score": 0.15,
            "concept_term": None,
            "coverage": "none",
            "related_sections": [],
            "no_coverage_answer": "The Directions do not give a direct answer to this.",
        },
    )

    def fail_if_called(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("LLM / data path must not be called when rule is not found")

    monkeypatch.setattr("chat.hybrid.generate", fail_if_called)
    monkeypatch.setattr("chat.hybrid.answer_question", fail_if_called)

    res = run_hybrid(
        standalone_question="Which customers violate the RBI crypto mining KYC rule?",
        sub_questions=["crypto mining KYC"],
        config=cfg,
    )

    assert res.coverage == "none"
    assert res.reason == "low_score"
    assert res.sql is None
    assert res.rules == []
    assert res.citations == []
    assert "skipped" in res.answer.lower()


def test_hybrid_rule_not_found_by_extractor_skips_data_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """When extractor returns coverage='none' / empty rules, the data step is skipped."""
    cfg = _test_config()

    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": _sample_chunks(),
            "retrieved": _sample_chunks(),
            "best_dense_score": 0.72,
            "concept_term": None,
            "coverage": "ok",
            "related_sections": [],
            "no_coverage_answer": "",
        },
    )
    monkeypatch.setattr(
        "chat.hybrid.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "coverage": "none",
                "rules": [],
                "data_question": None,
                "assumptions": [],
                "missing_data": [],
            }
        ),
    )

    def fail_data(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Data step must be skipped when rule extraction returns coverage='none'")

    monkeypatch.setattr("chat.hybrid.answer_question", fail_data)

    res = run_hybrid(
        standalone_question="Which customers exceed the RBI gold loan LTV cap?",
        sub_questions=["gold loan LTV"],
        config=cfg,
    )

    assert res.coverage == "none"
    assert res.reason == "rule_not_found"
    assert res.sql is None
    assert "skipped" in res.answer.lower()


def test_hybrid_missing_data_non_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """When missing_data is non-empty, coverage is 'partial' and missing_data is labelled separately."""
    cfg = _test_config()

    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": _sample_chunks(),
            "retrieved": _sample_chunks(),
            "best_dense_score": 0.85,
            "concept_term": None,
            "coverage": "ok",
            "related_sections": [],
            "no_coverage_answer": "",
        },
    )
    monkeypatch.setattr(
        "chat.hybrid.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "coverage": "partial",
                "rules": [
                    {
                        "para_path": "38(a)",
                        "statement": (
                            "Non-individual high-risk accounts require periodic KYC updation every 2 years "
                            "including verification of beneficial ownership details."
                        ),
                        "parameters": {"risk_category": "H", "interval_years": 2, "requires_bo": True},
                    }
                ],
                "data_question": (
                    "How many non-individual customers (CUST_GENDER = 'O') with RISK_CATEGORY = 'H' "
                    "have LAST_KYC_UPDATE_DATE more than 2 years before today?"
                ),
                "assumptions": [
                    "CUST_GENDER = 'O' identifies non-individual accounts.",
                    "CUSTOMER_CREATION_DATE is used as account opening date where KYC was never updated.",
                ],
                "missing_data": [
                    "Beneficial ownership (BO) records and verification flags are not present in the customer table."
                ],
            }
        ),
    )
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: (
            "SELECT COUNT(*) AS overdue_high_risk_entities FROM customer "
            "WHERE CUST_GENDER = 'O' AND RISK_CATEGORY = 'H' "
            "AND LAST_KYC_UPDATE_DATE < date('now', '-2 years')"
        ),
    )
    monkeypatch.setattr(
        "pipeline.explainer.generate",
        lambda *args, **kwargs: "17 high-risk non-individual customers have not had their KYC updated in the last 2 years.",
    )
    monkeypatch.setattr(
        "pipeline.charts.generate",
        lambda *args, **kwargs: '{"chart": "none"}',
    )

    res = run_hybrid(
        standalone_question="Which high-risk corporate accounts are overdue for KYC and missing BO checks?",
        sub_questions=["periodic KYC updation non-individual beneficial ownership"],
        config=cfg,
    )

    assert res.coverage == "partial"
    assert res.error is None
    assert res.sql is not None
    assert len(res.missing_data) == 1
    assert "Beneficial ownership" in res.missing_data[0]
    assert len(res.assumptions) == 2

    # Separate labelled parts in composed answer.
    assert "**Applicable RBI KYC Rules:**" in res.answer
    assert "[Para 38(a), p. 41]" in res.answer
    assert "**Customer Data Result:**" in res.answer
    assert "**Assumptions:**" in res.answer
    assert "CUST_GENDER = 'O'" in res.answer
    assert "**Missing Data:**" in res.answer
    assert "Beneficial ownership" in res.answer

