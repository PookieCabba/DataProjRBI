"""Unit tests for Step 3B-3a: glossary injection, GLOSSARY_ENABLED toggle, cache key, and partial report on daily limit."""

from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cache.sql_cache import get_cached_sql, make_sql_key, set_cached_sql
from config import load_config
from eval import run_bank_eval
import llm.client as llm_client_mod
from llm.prompts import get_glossary_hash, load_glossary
import pipeline.sql_generator as sql_gen_mod


def test_sql_generator_prompt_contains_glossary_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str] = {}

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs) -> str:
        captured["system_prompt"] = system_prompt
        captured["user_prompt"] = user_prompt
        return "SELECT COUNT(*) FROM customer WHERE SENIOR_CITIZEN_FLAG IN ('S', 'SS')"

    monkeypatch.setattr(sql_gen_mod, "generate", fake_generate)

    cfg = replace(load_config(), glossary_enabled=True)
    sql = sql_gen_mod.generate_sql(
        question="How many senior citizens do we have?",
        schema_text="Table: customer\nColumns:\n  - SENIOR_CITIZEN_FLAG (TEXT)",
        config=cfg,
    )
    assert "SENIOR_CITIZEN_FLAG" in sql
    prompt = captured["user_prompt"]
    assert "Business Glossary:" in prompt
    assert "SENIOR_CITIZEN_FLAG IN ('S', 'SS')" in prompt
    assert "MINOR_FLAG = 'Y'" in prompt
    assert "CUST_GENDER = 'O'" in prompt
    assert "CUST_GENDER <> 'O'" in prompt
    assert "(strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))" in prompt
    assert "SUBSTR(COM_AREA_PINCODE, 1, 3)" in prompt


def test_sql_generator_prompt_contains_tenure_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str] = {}

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs) -> str:
        captured["user_prompt"] = user_prompt
        return "SELECT AVG((strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))) FROM customer"

    monkeypatch.setattr(sql_gen_mod, "generate", fake_generate)

    cfg = replace(load_config(), glossary_enabled=True)
    sql_gen_mod.generate_sql(
        question="What is the average customer tenure in years?",
        schema_text="Table: customer\nColumns:\n  - CUSTOMER_CREATION_DATE (TEXT)",
        config=cfg,
    )
    prompt = captured["user_prompt"]
    assert "(strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))" in prompt
    assert "with the bank for" in prompt
    assert "customer since" in prompt
    assert "how long ago joined" in prompt
    assert "only when the question says at opening or at onboarding" in prompt


def test_glossary_toggle_omits_glossary_and_changes_cache_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str] = {}

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs) -> str:
        captured["user_prompt"] = user_prompt
        return "SELECT COUNT(*) FROM customer"

    monkeypatch.setattr(sql_gen_mod, "generate", fake_generate)

    cfg_off = replace(load_config(), glossary_enabled=False)
    cfg_on = replace(load_config(), glossary_enabled=True)

    sql_gen_mod.generate_sql(
        question="How many customers do we have?",
        schema_text="Table: customer",
        config=cfg_off,
    )
    assert "Business Glossary:" not in captured["user_prompt"]

    # Env var toggle check
    monkeypatch.setenv("GLOSSARY_ENABLED", "false")
    assert load_config().glossary_enabled is False
    monkeypatch.setenv("GLOSSARY_ENABLED", "true")
    assert load_config().glossary_enabled is True

    # Cache key must differ when glossary is enabled vs disabled or content changes
    h_on = get_glossary_hash(True)
    h_off = get_glossary_hash(False)
    assert h_on != h_off
    assert h_off == "disabled"
    assert len(load_glossary()) > 0

    k_on = make_sql_key("How many seniors?", "Table: customer", glossary_hash=h_on)
    k_off = make_sql_key("How many seniors?", "Table: customer", glossary_hash=h_off)
    k_edited = make_sql_key("How many seniors?", "Table: customer", glossary_hash="differenthash1234")
    assert k_on != k_off
    assert k_on != k_edited

    # End-to-end cache isolation between glossary_enabled=True and False
    set_cached_sql(
        "How many seniors cache test?",
        "Table: customer",
        "SELECT COUNT(*) FROM customer WHERE SENIOR_CITIZEN_FLAG IN ('S','SS')",
        config=cfg_on,
    )
    assert get_cached_sql("How many seniors cache test?", "Table: customer", config=cfg_on) is not None
    assert get_cached_sql("How many seniors cache test?", "Table: customer", config=cfg_off) is None


def test_run_bank_eval_writes_partial_report_on_daily_limit(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """When hitting a daily rate limit mid-run, run_bank_eval writes a partial report and exits 0."""
    questions_path = tmp_path / "questions.jsonl"
    report_path = tmp_path / "bank_report.md"
    failures_path = tmp_path / "failures.jsonl"

    sample_questions = [
        {
            "id": "Q001",
            "question": "How many total customer profiles do we have on file?",
            "category": "count",
            "difficulty": "easy",
            "gold_sql": "SELECT COUNT(*) AS total_customers FROM customer",
            "answerable": True,
            "notes": "",
            "split": "dev",
        },
        {
            "id": "Q002",
            "question": "Give me a quick headcount of female account holders.",
            "category": "count",
            "difficulty": "easy",
            "gold_sql": "SELECT COUNT(*) AS female_customers FROM customer WHERE CUST_GENDER = 'F'",
            "answerable": True,
            "notes": "",
            "split": "dev",
        },
    ]
    questions_path.write_text(
        "\n".join(json.dumps(q) for q in sample_questions) + "\n",
        encoding="utf-8",
    )

    call_count = {"n": 0}

    def fake_generate(*args, **kwargs) -> str:
        call_count["n"] += 1
        if call_count["n"] == 1:
            return "SELECT COUNT(*) AS total_customers FROM customer"
        raise llm_client_mod.LLMRateLimitError(
            "Daily token limit reached",
            retry_after=120.0,
            exhausted_retries=True,
            daily_limit_reached=True,
        )

    monkeypatch.setattr(llm_client_mod, "generate", fake_generate)

    exit_code = run_bank_eval.main(
        [
            "--split",
            "dev",
            "--questions-path",
            str(questions_path),
            "--report-path",
            str(report_path),
            "--failures-path",
            str(failures_path),
        ]
    )

    assert exit_code == 0
    assert report_path.exists()
    assert failures_path.exists()

    report_text = report_path.read_text(encoding="utf-8")
    assert "partial (stopped: `daily_limit`)" in report_text
    assert "**1/1 (100.00%)**" in report_text
    assert failures_path.read_text(encoding="utf-8").strip() == ""

