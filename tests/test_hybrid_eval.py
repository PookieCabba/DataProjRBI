"""Mock-LLM pytest suite for Step 2D-2 (eval/hybrid_questions.json & eval/run_hybrid_eval.py)."""

import json
from pathlib import Path
import sqlite3
from typing import Any

import pandas as pd
import pytest

from chat.hybrid import HybridResult
from config import Config
from eval import run_hybrid_eval
from pipeline.validator import validate_sql

DB_PATH = Path("data/nl2sql.db")


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=DB_PATH,
        max_rows=500,
        query_timeout_seconds=10,
        cache_enabled=False,
    )


def test_hybrid_questions_json_schema_and_gold_sqls() -> None:
    """eval/hybrid_questions.json has 6 valid questions and H01-H04 gold SQLs execute cleanly."""
    items = run_hybrid_eval.load_hybrid_questions()
    assert len(items) == 6
    assert [it["id"] for it in items] == ["H01", "H02", "H03", "H04", "H05", "H06"]

    assert items[0]["expected_para"] == "42(3)(v)"
    assert items[1]["expected_para"] == "42(1)"
    assert items[2]["expected_para"] == "42(1)"
    assert items[3]["expected_para"] == "42(1)"
    assert items[4]["expected_para"] == "38"
    assert items[4]["expect_missing_data"] is True
    assert items[5]["expect_missing_data"] is True

    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        for item in items[:4]:
            sql = item["gold_sql"]
            assert isinstance(sql, str) and sql.strip()
            ok, err = validate_sql(sql, allowed_tables={"customer"})
            assert ok, f"{item['id']} failed validator: {err}"
            df = pd.read_sql_query(sql, con)
            assert not df.empty, f"{item['id']} gold_sql returned 0 rows"
            for col in item["answer_columns"]:
                assert col in df.columns
        for item in items[4:]:
            assert item["gold_sql"] is None
    finally:
        con.close()


def _install_mock_hybrid_env(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Patch config, excerpt retrieval, and llm.client.generate for zero-real-LLM eval runs."""
    cfg = _test_config()
    items = run_hybrid_eval.load_hybrid_questions()
    by_question = {it["question"]: it for it in items}
    monkeypatch.setattr("eval.run_hybrid_eval.load_config", lambda: cfg)

    fake_chunks = [
        {
            "para_path": "42(3)(v)",
            "pages": "43",
            "text": "Accounts of customers who were minor at the time of opening shall obtain fresh photograph on becoming major.",
            "dense_score": 0.90,
            "refs": [],
        },
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "Periodic updation of KYC: 2 years high risk, 8 years medium risk, 10 years low risk.",
            "dense_score": 0.91,
            "refs": [],
        },
        {
            "para_path": "38",
            "pages": "40",
            "text": "For opening an account of a Legal Person, the bank shall identify the beneficial owner(s).",
            "dense_score": 0.89,
            "refs": [],
        },
    ]

    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": fake_chunks,
            "retrieved": fake_chunks,
            "best_dense_score": 0.91,
            "concept_term": None,
            "coverage": "ok",
            "related_sections": [],
            "no_coverage_answer": "",
        },
    )

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        # 1. Rule extraction call from chat/hybrid.py
        if "performing rule extraction" in system_prompt:
            if "minors when their account was created" in user_prompt:
                return json.dumps(
                    {
                        "coverage": "full",
                        "rules": [
                            {
                                "para_path": "42(3)(v)",
                                "statement": "Customers who were minors at account opening must provide fresh KYC upon turning 18.",
                                "parameters": {"age_threshold": 18},
                            }
                        ],
                        "data_question": "List individual customers who were under 18 at CUSTOMER_CREATION_DATE and are 18 or older now.",
                        "assumptions": ["CUSTOMER_CREATION_DATE is used as the account opening date."],
                        "missing_data": [],
                    }
                )
            if "overdue for KYC updation in each risk category" in user_prompt:
                return json.dumps(
                    {
                        "coverage": "full",
                        "rules": [
                            {
                                "para_path": "42(1)",
                                "statement": "Periodic KYC updation is required every 2 years (H), 8 years (M), and 10 years (L).",
                                "parameters": {"H": 2, "M": 8, "L": 10},
                            }
                        ],
                        "data_question": "Count overdue customers by RISK_CATEGORY using 2y/8y/10y thresholds on LAST_KYC_UPDATE_DATE.",
                        "assumptions": ["LAST_KYC_UPDATE_DATE tracks the most recent KYC updation."],
                        "missing_data": [],
                    }
                )
            if "5 pincodes" in user_prompt:
                return json.dumps(
                    {
                        "coverage": "full",
                        "rules": [
                            {
                                "para_path": "42(1)",
                                "statement": "High-risk customers require periodic KYC updation every 2 years.",
                                "parameters": {"H": 2},
                            }
                        ],
                        "data_question": "Top 5 COM_AREA_PINCODE values with the most overdue RISK_CATEGORY H customers.",
                        "assumptions": ["COM_AREA_PINCODE represents customer postal area."],
                        "missing_data": [],
                    }
                )
            if "low-risk senior citizen" in user_prompt:
                return json.dumps(
                    {
                        "coverage": "full",
                        "rules": [
                            {
                                "para_path": "42(1)",
                                "statement": "Low-risk customers require periodic KYC updation every 10 years.",
                                "parameters": {"L": 10},
                            }
                        ],
                        "data_question": "Count overdue low-risk senior citizens (SENIOR_CITIZEN_FLAG IN ('S', 'SS')).",
                        "assumptions": ["SENIOR_CITIZEN_FLAG IN ('S', 'SS') identifies senior citizens."],
                        "missing_data": [],
                    }
                )
            if "beneficial ownership" in user_prompt.lower():
                return json.dumps(
                    {
                        "coverage": "partial",
                        "rules": [
                            {
                                "para_path": "38",
                                "statement": "Banks must identify beneficial owners for non-individual legal person accounts.",
                                "parameters": {"applies_to": "non-individual"},
                            }
                        ],
                        "data_question": None,
                        "assumptions": ["CUST_GENDER = 'O' identifies non-individual accounts."],
                        "missing_data": [
                            "Beneficial ownership records and verification status are not present in the customer table."
                        ],
                    }
                )
            # H06: credit score below 600
            return json.dumps(
                {
                    "coverage": "partial",
                    "rules": [
                        {
                            "para_path": "42(1)",
                            "statement": "RBI KYC Directions use risk categorisation rather than credit scores.",
                            "parameters": {},
                        }
                    ],
                    "data_question": None,
                    "assumptions": [],
                    "missing_data": [
                        "No credit score column exists in the customer table to check credit score below 600."
                    ],
                }
            )

        # 2. SQL generator call from pipeline/sql_generator.py
        if "SQLite" in system_prompt and "SELECT" in system_prompt:
            if "under 18 at CUSTOMER_CREATION_DATE" in user_prompt:
                return items[0]["gold_sql"]
            if "2y/8y/10y" in user_prompt:
                return items[1]["gold_sql"]
            if "Top 5 COM_AREA_PINCODE" in user_prompt:
                return items[2]["gold_sql"]
            if "SENIOR_CITIZEN_FLAG" in user_prompt:
                return items[3]["gold_sql"]
            return "CANNOT_ANSWER"

        # 3. Chart generator call
        if "chart" in system_prompt.lower() and "json" in system_prompt.lower():
            return '{"chart": "none"}'

        # 4. Explainer call
        return "Query executed against customer table."

    # Patch llm.client.generate so patch_llm_generate wraps our mock function.
    monkeypatch.setattr("llm.client.generate", fake_generate)
    return list(by_question.values())


def test_run_hybrid_eval_all_six_pass_and_prints_estimate(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """run_hybrid_eval prints call estimate, PASS for all 6 questions, and writes report."""
    _install_mock_hybrid_env(monkeypatch)
    report_path = tmp_path / "hybrid_report.md"
    rc = run_hybrid_eval.main(["--report", str(report_path)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "Estimated LLM calls before running 6 hybrid question(s):" in out
    for qid in ("H01", "H02", "H03", "H04", "H05", "H06"):
        assert f"[PASS] {qid}" in out
    assert "Summary: 6/6 passed" in out

    report_text = report_path.read_text(encoding="utf-8")
    for qid in ("H01", "H02", "H03", "H04", "H05", "H06"):
        assert f"## {qid} — PASS" in report_text
    assert "**Question:**" in report_text
    assert "**Generated `data_question`:**" in report_text
    assert "**Gold SQL:**" in report_text
    assert "**System SQL:**" in report_text
    assert "**Row counts:** gold=131 | system=131" in report_text
    assert "**Gold first 3 rows:**" in report_text
    assert "**System first 3 rows:**" in report_text
    assert "**Failure reason:** None" in report_text


def test_run_hybrid_eval_ids_filter_and_failure_report(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """--ids selects specific questions and write_hybrid_report records failure reasons."""
    _install_mock_hybrid_env(monkeypatch)
    report_path = tmp_path / "ids_report.md"

    rc = run_hybrid_eval.main(["--ids", "h01,H05", "--report", str(report_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "[PASS] H01" in out
    assert "[PASS] H05" in out
    assert "H02" not in out
    assert "H06" not in out

    report_text = report_path.read_text(encoding="utf-8")
    assert "## H01 — PASS" in report_text
    assert "## H05 — PASS" in report_text
    assert "## H02" not in report_text

    with pytest.raises(ValueError, match="Unknown --ids"):
        run_hybrid_eval.main(["--ids", "H99", "--report", str(report_path)])


def test_run_hybrid_eval_limit_and_llm_cache(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """--limit restricts question count and --llm-cache serves repeat runs with 0 live calls."""
    _install_mock_hybrid_env(monkeypatch)
    cache_path = tmp_path / "hybrid_cache.sqlite"
    report_path = tmp_path / "limit_report.md"

    rc1 = run_hybrid_eval.main(
        ["--limit", "2", "--llm-cache", str(cache_path), "--report", str(report_path)]
    )
    out1 = capsys.readouterr().out
    assert rc1 == 0
    assert "Estimated LLM calls before running 2 hybrid question(s):" in out1
    assert "[PASS] H01" in out1
    assert "[PASS] H02" in out1
    assert "H03" not in out1
    assert "Summary: 2/2 passed" in out1
    assert "0 cache hits" in out1

    rc2 = run_hybrid_eval.main(
        ["--limit", "2", "--llm-cache", str(cache_path), "--report", str(report_path)]
    )
    out2 = capsys.readouterr().out
    assert rc2 == 0
    assert "0 live," in out2


def test_evaluate_hybrid_question_detects_failures() -> None:
    """Scoring catches data mismatch, missing citation, empty assumptions, missing_data, and invented numbers."""
    items = run_hybrid_eval.load_hybrid_questions()
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        # H04 with wrong count, wrong citation, empty assumptions.
        bad_h04 = HybridResult(
            standalone_question=items[3]["question"],
            answer="**Customer Data Result:**\n999 customers.",
            coverage="full",
            reason="ok",
            rules=[{"para_path": "16", "pages": "20", "statement": "Wrong para", "parameters": {}}],
            citations=[{"para_path": "16", "pages": "20", "excerpt": "..."}],
            data_question="Count overdue low-risk seniors",
            assumptions=[],
            missing_data=[],
            sql="SELECT 999 AS overdue_low_risk_seniors",
            dataframe=pd.DataFrame({"overdue_low_risk_seniors": [999]}),
        )
        scored_h04 = run_hybrid_eval.evaluate_hybrid_question(items[3], bad_h04, con)
        assert scored_h04["passed"] is False
        assert scored_h04["data_ok"] is False
        assert scored_h04["citation_ok"] is False
        assert scored_h04["assumptions_ok"] is False

        # H05 with missing_data empty AND invented number in Customer Data Result.
        bad_h05 = HybridResult(
            standalone_question=items[4]["question"],
            answer=(
                "**Applicable RBI KYC Rules:**\n- Identify BO [Para 38, p. 40]\n\n"
                "**Customer Data Result:**\n82% of non-individual accounts are compliant.\n\n"
                "**Assumptions:**\n- CUST_GENDER = 'O' marks non-individuals.\n\n"
                "**Missing Data:**\n- None."
            ),
            coverage="partial",
            reason="ok",
            rules=[{"para_path": "38", "pages": "40", "statement": "Identify BO", "parameters": {}}],
            citations=[{"para_path": "38", "pages": "40", "excerpt": "..."}],
            data_question=None,
            assumptions=["CUST_GENDER = 'O' marks non-individuals."],
            missing_data=[],
            sql=None,
            dataframe=pd.DataFrame(),
        )
        scored_h05 = run_hybrid_eval.evaluate_hybrid_question(items[4], bad_h05, con)
        assert scored_h05["passed"] is False
        assert scored_h05["data_ok"] is False
        assert "invented numbers" in scored_h05["data_detail"]
        assert scored_h05["missing_data_ok"] is False
    finally:
        con.close()

