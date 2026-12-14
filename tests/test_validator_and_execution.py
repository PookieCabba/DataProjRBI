"""Pytest suite for SQL validation, read-only execution, and retry orchestration."""

from pathlib import Path
from llm.prompts import SQL_GENERATOR_SYSTEM_PROMPT

import pytest

from config import Config
from pipeline.executor import SQLExecutionError, execute_sql
from pipeline.run import generate_and_execute
from pipeline.validator import validate_sql

ALLOWED_TABLES = {"customer"}


def _test_config(max_rows: int = 500) -> Config:
    """Build a test Config pointing at the local seeded database."""
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=max_rows,
        query_timeout_seconds=10,
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) AS total FROM customer",
        "SELECT UCIC, CUSTOMER_NAME FROM customer WHERE CUST_GENDER = 'F' LIMIT 5",
        (
            "WITH seniors AS ("
            "SELECT COM_AREA_PINCODE FROM customer WHERE SENIOR_CITIZEN_FLAG IN ('S', 'SS')"
            ") SELECT COM_AREA_PINCODE, COUNT(*) AS cnt FROM seniors GROUP BY COM_AREA_PINCODE"
        ),
    ],
)
def test_valid_selects_pass(sql: str) -> None:
    """Valid SELECT and WITH...SELECT queries over allowed tables pass validation."""
    ok, reason = validate_sql(sql, ALLOWED_TABLES)
    assert ok is True
    assert reason == ""


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE customer",
        "DELETE FROM customer",
        "SELECT 1; DROP TABLE customer",
        "PRAGMA table_info(customer)",
        "INSERT INTO customer (UCIC) VALUES ('UC999999')",
        "UPDATE customer SET MINOR_FLAG = 'N'",
        "SELECT * FROM customer -- hidden comment",
        "SELECT /* inline */ * FROM customer",
        "SELECT * FROM secret_accounts",
    ],
)
def test_dangerous_and_disallowed_queries_rejected(sql: str) -> None:
    """Dangerous statements, multi-statements, comments, and unknown tables are rejected."""
    ok, reason = validate_sql(sql, ALLOWED_TABLES)
    assert ok is False
    assert reason != ""


def test_execute_sql_caps_rows_and_errors_clearly() -> None:
    """Executor caps rows at MAX_ROWS and raises SQLExecutionError on bad SQL."""
    cfg = _test_config(max_rows=5)
    df = execute_sql("SELECT UCIC, CUSTOMER_NAME FROM customer", config=cfg)
    assert len(df) == 5

    with pytest.raises(SQLExecutionError):
        execute_sql("SELECT nonexistent_column FROM customer", config=cfg)


def test_broken_query_triggers_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    """A broken SQL attempt triggers retry with error feedback and succeeds on retry."""
    calls: list[dict[str, str]] = []
    responses = iter(
        [
            "SELECT nonexistent_column FROM customer",
            "SELECT COUNT(*) AS total_customers FROM customer",
        ]
    )

    def fake_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})
        return next(responses)

    monkeypatch.setattr("pipeline.sql_generator.generate", fake_generate)

    cfg = _test_config()
    final_sql, df, attempts = generate_and_execute(
        "How many customers are there?",
        config=cfg,
    )

    assert final_sql == "SELECT COUNT(*) AS total_customers FROM customer"
    assert int(df.iloc[0]["total_customers"]) == 1000
    assert len(attempts) == 2
    assert attempts[0]["error"] is not None
    assert attempts[1]["error"] is None
    assert "nonexistent_column" in calls[1]["user_prompt"]


def test_sql_prompt_contains_pincode_prefix_rule() -> None:
    """SQL generator prompt defines pincode prefix as SUBSTR(COM_AREA_PINCODE, 1, 3)."""
    assert "SUBSTR(COM_AREA_PINCODE, 1, 3)" in SQL_GENERATOR_SYSTEM_PROMPT
    assert "pincode prefix" in SQL_GENERATOR_SYSTEM_PROMPT.lower()

