"""Unit tests for execution-accuracy comparison logic in eval/run_bank_eval.py."""

from dataclasses import replace
import math
from pathlib import Path
import sqlite3
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import chat.router as router_mod
from config import load_config
from db.schema import get_schema_text
from eval import run_bank_eval
from eval.run_bank_eval import (
    CacheMissInRescoreError,
    DiskLLMCache,
    LLMTracker,
    _has_order_by_with_limit,
    compare_dataframes,
    compare_sql_results,
    compare_with_limit_ties,
    compute_numeric_tolerance,
    evaluate_single_turn,
    format_call_estimate,
    patch_llm_generate,
)
import llm.client as llm_client_mod
from llm.prompts import SQL_GENERATOR_SYSTEM_PROMPT, build_sql_generator_user_prompt, load_glossary
import pipeline.charts as charts_mod
import pipeline.explainer as explainer_mod
import pipeline.run as pipeline_run_mod


def test_ignores_column_aliases() -> None:
    gold = pd.DataFrame({"CUST_GENDER": ["F", "M"], "customer_count": [437, 431]})
    sys_df = pd.DataFrame({"gender": ["F", "M"], "cnt": [437, 431]})
    ok, reason = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok, reason


def test_unordered_row_match_when_not_order_sensitive() -> None:
    gold = pd.DataFrame({"a": ["F", "M", "O"], "b": [437, 431, 107]})
    sys_df = pd.DataFrame({"x": ["O", "F", "M"], "y": [107, 437, 431]})
    ok, reason = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok, reason


def test_order_sensitive_requires_same_row_order() -> None:
    gold = pd.DataFrame({"pincode": ["380001", "110001"], "cnt": [50, 44]})
    sys_same = pd.DataFrame({"COM_AREA_PINCODE": ["380001", "110001"], "n": [50, 44]})
    sys_rev = pd.DataFrame({"COM_AREA_PINCODE": ["110001", "380001"], "n": [44, 50]})

    ok_same, _ = compare_dataframes(gold, sys_same, order_sensitive=True)
    ok_rev, _ = compare_dataframes(gold, sys_rev, order_sensitive=True)
    assert ok_same is True
    assert ok_rev is False


def test_numeric_tolerance_and_int_float_equivalence() -> None:
    gold = pd.DataFrame({"grp": ["A", "B"], "val": [43.7, 10]})
    sys_within = pd.DataFrame({"g": ["B", "A"], "v": [10.0, 43.7000005]})
    sys_outside = pd.DataFrame({"g": ["B", "A"], "v": [10.0, 43.70001]})

    ok_in, reason = compare_dataframes(gold, sys_within, order_sensitive=False)
    ok_out, _ = compare_dataframes(gold, sys_outside, order_sensitive=False)
    assert ok_in, reason
    assert ok_out is False


def test_numeric_tolerance_across_rounding_boundary() -> None:
    # 1.0000049 and 1.0000051 differ by 2e-7 (< 1e-6) but round differently at 5 decimals.
    gold = pd.DataFrame({"k": ["x", "y"], "v": [1.0000049, 2.0]})
    sys_df = pd.DataFrame({"k": ["y", "x"], "v": [2.0, 1.0000051]})
    ok, reason = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok, reason


def test_lenient_extra_system_columns_unordered() -> None:
    gold = pd.DataFrame({"pincode": ["380001", "110001"], "cnt": [50, 44]})
    sys_df = pd.DataFrame(
        {
            "rank": [2, 1],
            "COM_AREA_PINCODE": ["110001", "380001"],
            "pct": [4.4, 5.0],
            "total": [44, 50],
        }
    )
    ok, reason = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok, reason


def test_lenient_extra_system_columns_order_sensitive() -> None:
    gold = pd.DataFrame({"pincode": ["380001", "110001"], "cnt": [50, 44]})
    sys_ok = pd.DataFrame(
        {
            "pct": [5.0, 4.4],
            "total": [50, 44],
            "COM_AREA_PINCODE": ["380001", "110001"],
        }
    )
    sys_wrong_order = pd.DataFrame(
        {
            "pct": [4.4, 5.0],
            "total": [44, 50],
            "COM_AREA_PINCODE": ["110001", "380001"],
        }
    )
    ok1, reason = compare_dataframes(gold, sys_ok, order_sensitive=True)
    ok2, _ = compare_dataframes(gold, sys_wrong_order, order_sensitive=True)
    assert ok1, reason
    assert ok2 is False


def test_lenient_rejects_swapped_row_pairings() -> None:
    # Each column's 1D multiset matches, but the row pairings do NOT match!
    gold = pd.DataFrame({"gender": ["F", "M"], "cnt": [437, 431]})
    sys_swapped = pd.DataFrame(
        {"gender": ["F", "M"], "cnt": [431, 437], "extra": [1, 2]}
    )
    ok, _ = compare_dataframes(gold, sys_swapped, order_sensitive=False)
    assert ok is False


def test_lenient_rejects_fewer_system_columns() -> None:
    gold = pd.DataFrame({"a": [1, 2], "b": [1, 2]})
    sys_df = pd.DataFrame({"only_one": [1, 2]})
    ok, _ = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok is False


def test_row_count_mismatch_fails() -> None:
    gold = pd.DataFrame({"a": [1, 2]})
    sys_df = pd.DataFrame({"a": [1, 2, 3]})
    ok, _ = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok is False


def test_null_and_nan_handling() -> None:
    gold = pd.DataFrame({"a": ["x", None], "b": [1.0, math.nan]})
    sys_df = pd.DataFrame({"c1": [None, "x"], "c2": [None, 1], "extra": [0, 0]})
    ok, reason = compare_dataframes(gold, sys_df, order_sensitive=False)
    assert ok, reason

    sys_mismatch = pd.DataFrame({"c1": ["x", "y"], "c2": [1.0, None]})
    ok2, _ = compare_dataframes(gold, sys_mismatch, order_sensitive=False)
    assert ok2 is False


def test_empty_dataframes() -> None:
    gold = pd.DataFrame(columns=["a", "b"])
    sys_ok = pd.DataFrame(columns=["x", "y", "z"])
    sys_nonempty = pd.DataFrame({"x": [1], "y": [2]})

    assert compare_dataframes(gold, sys_ok, order_sensitive=False)[0] is True
    assert compare_dataframes(gold, sys_nonempty, order_sensitive=False)[0] is False


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT * FROM customer ORDER BY UCIC LIMIT 5", True),
        ("SELECT COM_AREA_PINCODE, COUNT(*) FROM customer GROUP BY COM_AREA_PINCODE ORDER BY 2 DESC LIMIT 1", True),
        ("SELECT * FROM customer ORDER BY UCIC", False),
        ("SELECT * FROM customer LIMIT 5", False),
        ("SELECT COUNT(*) FROM customer", False),
        (None, False),
    ],
)
def test_has_order_by_with_limit(sql: str | None, expected: bool) -> None:
    assert _has_order_by_with_limit(sql) is expected


def test_disk_llm_cache_key_and_roundtrip(tmp_path) -> None:
    cache = DiskLLMCache(tmp_path / "cache.sqlite")
    try:
        k1 = DiskLLMCache.make_key("groq", "llama-3.3", "sys", "user1")
        k2 = DiskLLMCache.make_key("groq", "llama-3.3", "sys", "user2")
        k3 = DiskLLMCache.make_key("gemini", "llama-3.3", "sys", "user1")
        assert k1 != k2
        assert k1 != k3
        assert cache.get(k1) is None

        cache.set(k1, "groq", "llama-3.3", "SELECT COUNT(*) FROM customer")
        assert cache.get(k1) == "SELECT COUNT(*) FROM customer"
    finally:
        cache.close()


def test_format_call_estimate_40_questions() -> None:
    dummy = [{"id": f"Q{i:03d}"} for i in range(40)]
    assert (
        format_call_estimate(dummy, is_conversations=False)
        == "40 questions, about 40 to 80 LLM calls (1 per question plus retries)"
    )


def test_eval_mode_skips_router_explainer_and_chart_and_logs_calls(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """In SQL-only eval mode, router, explainer, and chart must never be called."""

    def _forbid(name: str):
        def _fail(*args, **kwargs):
            pytest.fail(f"{name} must not be called in SQL-only eval mode")

        return _fail

    monkeypatch.setattr(explainer_mod, "explain", _forbid("pipeline.explainer.explain"))
    monkeypatch.setattr(pipeline_run_mod, "explain", _forbid("pipeline.run.explain"))
    monkeypatch.setattr(charts_mod, "suggest_chart", _forbid("pipeline.charts.suggest_chart"))
    monkeypatch.setattr(pipeline_run_mod, "suggest_chart", _forbid("pipeline.run.suggest_chart"))
    monkeypatch.setattr(charts_mod, "build_figure", _forbid("pipeline.charts.build_figure"))
    monkeypatch.setattr(pipeline_run_mod, "build_figure", _forbid("pipeline.run.build_figure"))
    monkeypatch.setattr(router_mod, "route_question", _forbid("chat.router.route_question"))

    # Fake LLM replies: Q1 succeeds in 1 call; Q2 fails attempt 1 (bad column) and succeeds on attempt 2.
    replies = iter(
        [
            "SELECT COUNT(*) AS total_customers FROM customer",
            "SELECT COUNT(*) FROM customer WHERE NON_EXISTENT_COL = 1",
            "SELECT COUNT(*) AS female_customers FROM customer WHERE CUST_GENDER = 'F'",
        ]
    )

    def fake_generate(*args, **kwargs) -> str:
        return next(replies)

    monkeypatch.setattr(llm_client_mod, "generate", fake_generate)

    cfg = replace(load_config(), cache_enabled=False)
    db_path = Path(cfg.db_path)
    if not db_path.is_absolute():
        db_path = ROOT / db_path

    questions = [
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

    tracker = LLMTracker()
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        with patch_llm_generate(tracker):
            results, failures = evaluate_single_turn(
                questions, cfg, con, tracker, delay=0.0
            )
    finally:
        con.close()

    assert failures == []
    assert len(results) == 2
    assert results[0]["passed"] is True
    assert results[0]["llm_calls"] == 1
    assert results[1]["passed"] is True
    assert results[1]["llm_calls"] == 2
    assert tracker.live_calls == 3

    out = capsys.readouterr().out
    assert "llm_calls=1" in out
    assert "llm_calls=2" in out


def test_answer_columns_allows_missing_non_answer_and_extra_system_columns() -> None:
    """(1) Pass when answer_columns match some system columns; ignore missing non-answer gold cols."""
    gold = pd.DataFrame(
        {
            "UCIC": ["UC000001", "UC000002"],
            "CUSTOMER_NAME": ["Asha Rao", "Dev Mehta"],
            "DOB_DOI": ["2012-05-01", "2014-08-10"],
        }
    )
    # System omits UCIC (non-answer column) and adds an extra CUST_GENDER column.
    sys_ok = pd.DataFrame(
        {
            "birth_date": ["2014-08-10", "2012-05-01"],
            "full_name": ["Dev Mehta", "Asha Rao"],
            "gender": ["M", "F"],
        }
    )
    # System omits DOB_DOI which IS an answer column -> must fail.
    sys_missing_ans = pd.DataFrame({"full_name": ["Asha Rao", "Dev Mehta"]})

    ok, reason = compare_dataframes(
        gold, sys_ok, order_sensitive=False, answer_columns=["CUSTOMER_NAME", "DOB_DOI"]
    )
    assert ok, reason

    ok_fail, _ = compare_dataframes(
        gold, sys_missing_ans, order_sensitive=False, answer_columns=["CUSTOMER_NAME", "DOB_DOI"]
    )
    assert ok_fail is False


@pytest.mark.parametrize(
    ("gold_sql", "sys_sql", "expected"),
    [
        ("SELECT ROUND(AVG(age), 1) FROM customer", "SELECT AVG(age) FROM customer", 0.05),
        ("SELECT ROUND(1.0 * a / b, 3) FROM customer", "SELECT 1.0 * a / b FROM customer", 0.0005),
        ("SELECT ROUND(AVG(age), 2) FROM customer", "SELECT ROUND(AVG(age), 1) FROM customer", 0.05),
        ("SELECT ROUND(AVG(age)) FROM customer", "SELECT AVG(age) FROM customer", 0.5),
        ("SELECT COUNT(*) FROM customer", "SELECT COUNT(*) FROM customer", 1e-6),
    ],
)
def test_compute_numeric_tolerance_from_round(
    gold_sql: str, sys_sql: str, expected: float
) -> None:
    """(2) Tolerance is half the coarser ROUND unit used by gold or system SQL, else 1e-6."""
    assert math.isclose(compute_numeric_tolerance(gold_sql, sys_sql), expected, rel_tol=0.0, abs_tol=1e-12)


def test_rounding_tolerance_allows_coarser_rounding_diff() -> None:
    gold_sql = "SELECT CUST_GENDER, ROUND(AVG(age), 1) AS avg_age FROM customer GROUP BY CUST_GENDER"
    sys_sql = "SELECT CUST_GENDER, AVG(age) AS avg_age FROM customer GROUP BY CUST_GENDER"
    tol = compute_numeric_tolerance(gold_sql, sys_sql)
    assert math.isclose(tol, 0.05, abs_tol=1e-12)

    gold_df = pd.DataFrame({"CUST_GENDER": ["F", "M"], "avg_age": [45.2, 46.8]})
    sys_within = pd.DataFrame({"g": ["M", "F"], "a": [46.84, 45.16]})
    sys_outside = pd.DataFrame({"g": ["M", "F"], "a": [46.9, 45.2]})

    assert compare_dataframes(gold_df, sys_within, order_sensitive=False, tol=tol)[0] is True
    assert compare_dataframes(gold_df, sys_outside, order_sensitive=False, tol=tol)[0] is False


def test_rescore_uses_cache_only_and_refuses_live_calls(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """(4) --rescore re-scores from LLM cache only and never invokes a live LLM call."""
    import json

    cfg = load_config()
    db_path = Path(cfg.db_path)
    if not db_path.is_absolute():
        db_path = ROOT / db_path

    questions_path = tmp_path / "questions.jsonl"
    cache_path = tmp_path / "llm_cache.sqlite"
    report_path = tmp_path / "report.md"
    failures_path = tmp_path / "failures.jsonl"

    q1 = {
        "id": "Q001",
        "question": "How many total customer profiles do we have on file?",
        "category": "count",
        "difficulty": "easy",
        "gold_sql": "SELECT COUNT(*) AS total_customers FROM customer",
        "answerable": True,
        "answer_columns": ["total_customers"],
        "notes": "",
        "split": "dev",
    }
    q2 = {
        "id": "Q002",
        "question": "Uncached question that must not trigger a live call.",
        "category": "count",
        "difficulty": "easy",
        "gold_sql": "SELECT COUNT(*) AS cnt FROM customer",
        "answerable": True,
        "answer_columns": ["cnt"],
        "notes": "",
        "split": "dev",
    }
    questions_path.write_text(json.dumps(q1) + "\n" + json.dumps(q2) + "\n", encoding="utf-8")

    # Pre-populate cache with Q1 only.
    schema_text = get_schema_text(db_path)
    glossary_text = load_glossary() if cfg.glossary_enabled else None
    user_prompt = build_sql_generator_user_prompt(
        question=q1["question"],
        schema_text=schema_text,
        glossary_text=glossary_text,
    )
    cache = DiskLLMCache(cache_path)
    try:
        key = DiskLLMCache.make_key(
            cfg.llm_provider, cfg.llm_model, SQL_GENERATOR_SYSTEM_PROMPT, user_prompt
        )
        cache.set(key, cfg.llm_provider, cfg.llm_model, "SELECT COUNT(*) AS n FROM customer")
    finally:
        cache.close()

    def forbid_live_llm(*args, **kwargs):
        pytest.fail("Live LLM must never be called in --rescore mode")

    monkeypatch.setattr(llm_client_mod, "generate", forbid_live_llm)

    rc = run_bank_eval.main(
        [
            "--rescore",
            "--questions-path",
            str(questions_path),
            "--llm-cache-path",
            str(cache_path),
            "--report-path",
            str(report_path),
            "--failures-path",
            str(failures_path),
        ]
    )
    assert rc == 0
    report_text = report_path.read_text(encoding="utf-8")
    assert "**1/1 (100.00%)**" in report_text
    assert "live=`0`" in report_text
    assert "cache_hits=`1`" in report_text

    # Also verify direct patch raises CacheMissInRescoreError on miss.
    cache2 = DiskLLMCache(cache_path)
    try:
        tracker = LLMTracker(cache=cache2, cache_only=True)
        with patch_llm_generate(tracker):
            with pytest.raises(CacheMissInRescoreError):
                llm_client_mod.generate("sys", "not_in_cache", config=cfg)
        assert tracker.live_calls == 0
    finally:
        cache2.close()


def test_safety_right_answer_columns_one_wrong_value_fails() -> None:
    """(1) Right answer columns (even with extra system columns) but one wrong value -> FAIL."""
    gold = pd.DataFrame(
        {
            "UCIC": ["UC000001", "UC000002"],
            "CUSTOMER_NAME": ["Asha Rao", "Dev Mehta"],
            "DOB_DOI": ["2012-05-01", "2014-08-10"],
        }
    )
    sys_wrong_val = pd.DataFrame(
        {
            "full_name": ["Asha Rao", "Dev Mehta"],
            "birth_date": ["2012-05-01", "2014-08-11"],  # wrong by 1 day
            "extra_col": ["F", "M"],
        }
    )
    ok, _ = compare_dataframes(
        gold, sys_wrong_val, order_sensitive=False, answer_columns=["CUSTOMER_NAME", "DOB_DOI"]
    )
    assert ok is False


def test_safety_missing_answer_column_fails() -> None:
    """(2) Missing an answer column (even with extra unrelated system columns) -> FAIL."""
    gold = pd.DataFrame(
        {
            "UCIC": ["UC000001", "UC000002"],
            "CUSTOMER_NAME": ["Asha Rao", "Dev Mehta"],
            "DOB_DOI": ["2012-05-01", "2014-08-10"],
        }
    )
    # Has 3 columns (more than 2 answer columns), but DOB_DOI is missing.
    sys_missing = pd.DataFrame(
        {
            "full_name": ["Asha Rao", "Dev Mehta"],
            "ucic": ["UC000001", "UC000002"],
            "gender": ["F", "M"],
        }
    )
    ok, _ = compare_dataframes(
        gold, sys_missing, order_sensitive=False, answer_columns=["CUSTOMER_NAME", "DOB_DOI"]
    )
    assert ok is False


def test_safety_extra_or_missing_row_fails() -> None:
    """(3) Right values but one extra row or one missing row -> FAIL."""
    gold = pd.DataFrame(
        {
            "UCIC": ["UC000001", "UC000002"],
            "CUSTOMER_NAME": ["Asha Rao", "Dev Mehta"],
        }
    )
    sys_extra_row = pd.DataFrame(
        {
            "name": ["Asha Rao", "Dev Mehta", "Kiran Sen"],
            "extra_col": [1, 2, 3],
        }
    )
    sys_missing_row = pd.DataFrame(
        {
            "name": ["Asha Rao"],
            "extra_col": [1],
        }
    )
    assert (
        compare_dataframes(
            gold, sys_extra_row, order_sensitive=False, answer_columns=["CUSTOMER_NAME"]
        )[0]
        is False
    )
    assert (
        compare_dataframes(
            gold, sys_missing_row, order_sensitive=False, answer_columns=["CUSTOMER_NAME"]
        )[0]
        is False
    )


def test_safety_numeric_diff_larger_than_rounding_tolerance_fails() -> None:
    """(4) Numeric difference larger than ROUND(x,1) tolerance (45.5 vs 45.7) -> FAIL."""
    gold_sql = "SELECT ROUND(AVG(age), 1) AS avg_age FROM customer"
    sys_sql = "SELECT AVG(age) AS avg_age FROM customer"
    tol = compute_numeric_tolerance(gold_sql, sys_sql)
    assert math.isclose(tol, 0.05, abs_tol=1e-12)

    gold_df = pd.DataFrame({"avg_age": [45.5]})
    sys_df = pd.DataFrame({"avg_age": [45.7]})
    ok, _ = compare_dataframes(
        gold_df, sys_df, order_sensitive=False, tol=tol, answer_columns=["avg_age"]
    )
    assert ok is False


def test_safety_correct_values_with_different_rounding_passes() -> None:
    """(5) Correct values with different rounding (45.5 vs 45.47 under ROUND(x,1)) -> PASS."""
    gold_sql = "SELECT ROUND(AVG(age), 1) AS avg_age FROM customer"
    sys_sql = "SELECT ROUND(AVG(age), 2) AS avg_age FROM customer"
    tol = compute_numeric_tolerance(gold_sql, sys_sql)
    assert math.isclose(tol, 0.05, abs_tol=1e-12)

    gold_df = pd.DataFrame({"avg_age": [45.5]})
    sys_df = pd.DataFrame({"avg_age": [45.47]})
    ok, reason = compare_dataframes(
        gold_df, sys_df, order_sensitive=False, tol=tol, answer_columns=["avg_age"]
    )
    assert ok, reason


def test_limit_tie_accepts_valid_tied_choice_and_rejects_wrong_row() -> None:
    """(1) Ties at ORDER BY LIMIT boundary: valid tie choice -> PASS; wrong row -> FAIL."""
    # In-memory SQLite table with a 3-way tie at score=10 at the LIMIT 3 boundary.
    con = sqlite3.connect(":memory:")
    try:
        con.execute("CREATE TABLE items (name TEXT, score INT)")
        con.executemany(
            "INSERT INTO items VALUES (?, ?)",
            [
                ("A", 30),
                ("B", 20),
                ("C", 10),
                ("D", 10),
                ("E", 10),
                ("F", 5),
            ],
        )
        gold_sql = "SELECT name, score FROM items ORDER BY score DESC, name ASC LIMIT 3"

        # System picks D instead of C at rank 3 (both tied at score=10) -> PASS.
        sys_tie_sql = "SELECT name, score FROM items ORDER BY score DESC, name DESC LIMIT 3"
        sys_tie_df = pd.read_sql_query(sys_tie_sql, con)
        ok_tie, reason = compare_sql_results(
            con, gold_sql, sys_tie_sql, sys_tie_df, answer_columns=["name"]
        )
        assert ok_tie, reason

        # System picks F (score=5, NOT tied at boundary) -> FAIL.
        sys_wrong_df = pd.DataFrame({"name": ["A", "B", "F"], "score": [30, 20, 5]})
        ok_wrong, _ = compare_sql_results(
            con, gold_sql, "SELECT name, score FROM items LIMIT 3", sys_wrong_df, answer_columns=["name"]
        )
        assert ok_wrong is False

        # System swaps mandatory rank 1 and rank 2 -> FAIL.
        sys_bad_order = pd.DataFrame({"name": ["B", "A", "C"], "score": [20, 30, 10]})
        ok_bad_order, _ = compare_sql_results(
            con, gold_sql, "SELECT name, score FROM items LIMIT 3", sys_bad_order, answer_columns=["name"]
        )
        assert ok_bad_order is False
    finally:
        con.close()


def test_gold_sql_alternatives_passes_long_or_wide_and_rejects_wrong() -> None:
    """(2) Pass if system matches gold_sql or any gold_sql_alternative; wrong answer still FAILS."""
    cfg = load_config()
    db_path = Path(cfg.db_path)
    if not db_path.is_absolute():
        db_path = ROOT / db_path

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        # Q210: wide gold (na_count, null_count) with long alternative.
        wide_gold = (
            "SELECT SUM(CASE WHEN MINOR_FLAG = 'NA' THEN 1 ELSE 0 END) AS na_count, "
            "SUM(CASE WHEN MINOR_FLAG IS NULL THEN 1 ELSE 0 END) AS null_count FROM customer"
        )
        long_alt = (
            "SELECT 'NA' AS minor_status, COUNT(*) AS customer_count FROM customer WHERE MINOR_FLAG = 'NA' "
            "UNION ALL "
            "SELECT 'NULL' AS minor_status, COUNT(*) AS customer_count FROM customer WHERE MINOR_FLAG IS NULL"
        )
        sys_long_df = pd.read_sql_query(long_alt, con)
        ok_alt, reason = compare_sql_results(
            con,
            gold_sql=wide_gold,
            sys_sql=long_alt,
            sys_df=sys_long_df,
            answer_columns=["na_count", "null_count"],
            gold_sql_alternatives=[long_alt],
        )
        assert ok_alt, reason

        # Wrong counts in long format must still FAIL.
        sys_wrong_long = pd.DataFrame({"minor_status": ["NA", "NULL"], "customer_count": [999, 0]})
        ok_wrong, _ = compare_sql_results(
            con,
            gold_sql=wide_gold,
            sys_sql=long_alt,
            sys_df=sys_wrong_long,
            answer_columns=["na_count", "null_count"],
            gold_sql_alternatives=[long_alt],
        )
        assert ok_wrong is False
    finally:
        con.close()


def test_bucket_label_scoring_same_counts_different_labels_passes_and_different_counts_fails() -> None:
    """CASE-label bucket queries compare numeric columns as a multiset; labels do not decide pass/fail."""
    gold_df = pd.DataFrame(
        {
            "tenure_bucket": ["<2 years", "2-5 years", "5-10 years", "10+ years"],
            "customer_count": [150, 200, 300, 350],
        }
    )
    # Same counts, completely different bucket labels and row order -> PASS.
    sys_diff_labels = pd.DataFrame(
        {
            "bucket": ["Over 10 yrs", "Under 2 yrs", "5 to 10 yrs", "2 to 5 yrs"],
            "cnt": [350, 150, 300, 200],
        }
    )
    ok_pass, reason = compare_dataframes(
        gold_df,
        sys_diff_labels,
        order_sensitive=False,
        answer_columns=["customer_count"],
    )
    assert ok_pass, reason

    # Different counts (even with identical labels) -> FAIL.
    sys_diff_counts = pd.DataFrame(
        {
            "tenure_bucket": ["<2 years", "2-5 years", "5-10 years", "10+ years"],
            "customer_count": [151, 199, 300, 350],
        }
    )
    ok_fail, _ = compare_dataframes(
        gold_df,
        sys_diff_counts,
        order_sensitive=False,
        answer_columns=["customer_count"],
    )
    assert ok_fail is False
