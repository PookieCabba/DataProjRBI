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


def test_h01_list_vs_count_prompt_and_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    """H01 ('which customers...') preserves list ask type (UCIC, CUSTOMER_NAME) rather than count."""
    cfg = _test_config()
    chunks = [
        {
            "para_path": "42(3)(v)",
            "pages": "43",
            "text": "Accounts of customers who were minor at the time of opening shall obtain fresh photograph on becoming major (age 18).",
            "dense_score": 0.90,
            "refs": [],
        }
    ]
    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": chunks,
            "retrieved": chunks,
            "best_dense_score": 0.90,
            "concept_term": None,
            "coverage": "ok",
            "related_sections": [],
            "no_coverage_answer": "",
        },
    )

    seen_sys_prompts: list[str] = []

    def fake_extract(system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        seen_sys_prompts.append(system_prompt)
        return json.dumps(
            {
                "coverage": "full",
                "rules": [
                    {
                        "para_path": "42(3)(v)",
                        "statement": "Customers who were minors at account opening must update KYC upon turning 18.",
                        "parameters": {"age_threshold": 18},
                    }
                ],
                "data_question": (
                    "List UCIC and CUSTOMER_NAME of individual customers (CUST_GENDER <> 'O') "
                    "who were under 18 at CUSTOMER_CREATION_DATE and are 18 or older now."
                ),
                "assumptions": ["CUSTOMER_CREATION_DATE is used as account opening date."],
                "missing_data": [],
            }
        )

    monkeypatch.setattr("chat.hybrid.generate", fake_extract)
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: (
            "SELECT UCIC, CUSTOMER_NAME FROM customer WHERE CUST_GENDER <> 'O' "
            "AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18 "
            "AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) >= 18 "
            "ORDER BY UCIC ASC"
        ),
    )
    monkeypatch.setattr("pipeline.explainer.generate", lambda *args, **kwargs: "Listed 131 customers.")
    monkeypatch.setattr("pipeline.charts.generate", lambda *args, **kwargs: '{"chart": "none"}')

    res = run_hybrid(
        standalone_question="Which customers were minors at account creation and are 18 or older now?",
        sub_questions=["minor turned major"],
        config=cfg,
    )

    assert len(seen_sys_prompts) == 1
    assert "UCIC and CUSTOMER_NAME" in seen_sys_prompts[0]
    assert "count" in seen_sys_prompts[0].lower()
    assert res.coverage == "full"
    assert res.data_question is not None
    assert "UCIC" in res.data_question and "CUSTOMER_NAME" in res.data_question
    assert list(res.dataframe.columns) == ["UCIC", "CUSTOMER_NAME"]
    assert len(res.dataframe) == 131


def test_h04_relative_interval_and_numeric_param_retry_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """H04 retries once when numeric parameter 10 is missing from data_question, then uses relative interval."""
    cfg = _test_config()
    chunks = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "Periodic updation of KYC shall be carried out at least once in every ten years for low risk customers.",
            "dense_score": 0.91,
            "refs": [],
        }
    ]
    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": chunks,
            "retrieved": chunks,
            "best_dense_score": 0.91,
            "concept_term": None,
            "coverage": "ok",
            "related_sections": [],
            "no_coverage_answer": "",
        },
    )

    extract_prompts: list[str] = []
    extract_replies = iter(
        [
            # Attempt 1: erroneously invents a fixed calendar date and omits numeric param 10.
            json.dumps(
                {
                    "coverage": "full",
                    "rules": [
                        {
                            "para_path": "42(1)",
                            "statement": "Low-risk customers require periodic KYC updation every 10 years.",
                            "parameters": {"low_risk_years": 10},
                        }
                    ],
                    "data_question": (
                        "How many low-risk senior citizens (RISK_CATEGORY = 'L', SENIOR_CITIZEN_FLAG IN ('S', 'SS')) "
                        "have LAST_KYC_UPDATE_DATE before 2016-01-01?"
                    ),
                    "assumptions": ["SENIOR_CITIZEN_FLAG IN ('S', 'SS') identifies senior citizens."],
                    "missing_data": [],
                }
            ),
            # Attempt 2 (retry): uses relative interval with 10 years before today.
            json.dumps(
                {
                    "coverage": "full",
                    "rules": [
                        {
                            "para_path": "42(1)",
                            "statement": "Low-risk customers require periodic KYC updation every 10 years.",
                            "parameters": {"low_risk_years": 10},
                        }
                    ],
                    "data_question": (
                        "How many customers with RISK_CATEGORY L and SENIOR_CITIZEN_FLAG IN ('S', 'SS') "
                        "have LAST_KYC_UPDATE_DATE more than 10 years before today?"
                    ),
                    "assumptions": ["SENIOR_CITIZEN_FLAG IN ('S', 'SS') identifies senior citizens."],
                    "missing_data": [],
                }
            ),
        ]
    )

    def fake_extract(system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        assert "never invent a fixed calendar date" in system_prompt.lower()
        extract_prompts.append(user_prompt)
        return next(extract_replies)

    monkeypatch.setattr("chat.hybrid.generate", fake_extract)
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: (
            "SELECT COUNT(*) AS overdue_low_risk_seniors FROM customer "
            "WHERE RISK_CATEGORY = 'L' AND SENIOR_CITIZEN_FLAG IN ('S', 'SS') "
            "AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 10"
        ),
    )
    monkeypatch.setattr(
        "pipeline.explainer.generate",
        lambda *args, **kwargs: "37 low-risk senior citizens are overdue for periodic KYC updation.",
    )
    monkeypatch.setattr("pipeline.charts.generate", lambda *args, **kwargs: '{"chart": "none"}')

    res = run_hybrid(
        standalone_question="How many low-risk senior citizen customers are overdue for periodic KYC updation?",
        sub_questions=["periodic KYC updation low risk 10 years"],
        config=cfg,
    )

    # Retried exactly once with validation feedback mentioning missing parameter 10.
    assert len(extract_prompts) == 2
    assert "10" in extract_prompts[1]
    assert "relative to today" in extract_prompts[1].lower()
    assert res.coverage == "full"
    assert res.data_question is not None and "10 years before today" in res.data_question
    assert int(res.dataframe.iloc[0, 0]) == 37


def test_h06_coverage_none_still_checks_missing_column(monkeypatch: pytest.MonkeyPatch) -> None:
    """H06 sets missing_data naming credit score even when rule coverage is 'none' (retrieval or extractor)."""
    cfg = _test_config()

    # Case A: retrieval coverage is 'none' (low score).
    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": [],
            "retrieved": [],
            "best_dense_score": 0.12,
            "concept_term": None,
            "coverage": "none",
            "related_sections": [],
            "no_coverage_answer": "The Directions do not give a direct answer to this.",
        },
    )

    res_low = run_hybrid(
        standalone_question="How many customers have a credit score below 600?",
        sub_questions=["credit score KYC"],
        config=cfg,
    )
    assert res_low.coverage == "none"
    assert res_low.sql is None
    assert len(res_low.missing_data) >= 1
    assert any("credit score" in m.lower() for m in res_low.missing_data)
    assert "**Missing Data:**" in res_low.answer
    assert "credit score" in res_low.answer.lower()

    # Case B: retrieval succeeds, but extractor returns coverage='none' and empty missing_data.
    chunks = _sample_chunks()
    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": chunks,
            "retrieved": chunks,
            "best_dense_score": 0.70,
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

    res_ext = run_hybrid(
        standalone_question="How many customers have a credit score below 600?",
        sub_questions=["credit score KYC"],
        config=cfg,
    )
    assert res_ext.coverage == "none"
    assert res_ext.sql is None
    assert len(res_ext.missing_data) >= 1
    assert any("credit score" in m.lower() for m in res_ext.missing_data)
    assert "**Missing Data:**" in res_ext.answer
    assert "credit score" in res_ext.answer.lower()


def test_h01_glossary_and_extraction_prompt_minor_at_opening_guidance() -> None:
    """Glossary and rule-extraction prompt guide 'age at account opening' and warn against MINOR_FLAG."""
    from chat.hybrid import RULE_EXTRACTION_SYSTEM_PROMPT_TEMPLATE
    from llm.prompts import load_glossary

    glossary_text = load_glossary()
    assert "Age at account opening / minor at opening" in glossary_text
    assert (
        "(strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) "
        "- (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))"
    ) in glossary_text
    assert "CUST_GENDER <> 'O'" in glossary_text
    assert "MINOR_FLAG" in glossary_text and "SENIOR_CITIZEN_FLAG" in glossary_text
    assert "status TODAY" in glossary_text
    assert "at the time of account opening" in glossary_text

    assert "age at account opening" in RULE_EXTRACTION_SYSTEM_PROMPT_TEMPLATE
    assert "MINOR_FLAG" in RULE_EXTRACTION_SYSTEM_PROMPT_TEMPLATE



