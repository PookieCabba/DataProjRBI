"""Guardrail tests: system tables in subqueries are rejected and the row cap cannot be bypassed."""

import sqlite3
from pathlib import Path

import pytest

from config import Config
from pipeline.executor import _apply_row_cap, execute_sql
from pipeline.validator import validate_sql

ALLOWED = {"customer"}


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM customer WHERE UCIC IN (SELECT name FROM sqlite_master)",
        "SELECT (SELECT sql FROM sqlite_master LIMIT 1) AS s FROM customer",
        "SELECT * FROM customer WHERE UCIC IN (SELECT UCIC FROM other_t)",
        "SELECT (SELECT COUNT(*) FROM other_t) AS n FROM customer",
        "SELECT * FROM (SELECT * FROM other_t) t",
        "SELECT CASE WHEN EXISTS (SELECT 1 FROM other_t) THEN 1 END FROM customer",
        "SELECT name FROM sqlite_schema",
    ],
)
def test_nested_disallowed_tables_rejected(sql: str) -> None:
    ok, reason = validate_sql(sql, ALLOWED)
    assert ok is False
    assert "disallowed" in reason.lower()


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM customer WHERE UCIC IN (SELECT UCIC FROM customer WHERE MINOR_FLAG = 'Y')",
        "SELECT (SELECT COUNT(*) FROM customer) AS n FROM customer LIMIT 1",
        "SELECT * FROM (SELECT * FROM customer) t",
        "WITH t AS (SELECT * FROM customer) SELECT COUNT(*) FROM t",
        "SELECT a.UCIC FROM customer a JOIN customer b ON a.MOBILE_NUMBER = b.MOBILE_NUMBER AND a.UCIC <> b.UCIC",
        "SELECT ROUND(100.0 * SUM(CASE WHEN MINOR_FLAG = 'Y' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct FROM customer",
    ],
)
def test_normal_nested_queries_still_allowed(sql: str) -> None:
    ok, reason = validate_sql(sql, ALLOWED)
    assert ok is True, reason


def test_row_cap_always_wraps_even_with_own_limit() -> None:
    assert _apply_row_cap("SELECT * FROM customer LIMIT 100000;", 500) == (
        "SELECT * FROM (SELECT * FROM customer LIMIT 100000) LIMIT 500"
    )


def test_big_limit_cannot_bypass_cap_and_order_is_kept(tmp_path: Path) -> None:
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE customer (UCIC TEXT, N INTEGER)")
    con.executemany("INSERT INTO customer VALUES (?, ?)", [(f"U{i:03d}", i) for i in range(50)])
    con.commit()
    con.close()
    cfg = Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=db,
        max_rows=5,
        query_timeout_seconds=10,
        cache_enabled=False,
    )
    df = execute_sql("SELECT UCIC, N FROM customer ORDER BY N DESC LIMIT 100000", config=cfg)
    assert len(df) == 5
    assert list(df["N"]) == [49, 48, 47, 46, 45]
