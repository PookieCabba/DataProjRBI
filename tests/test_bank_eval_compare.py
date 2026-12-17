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
from eval.run_bank_eval import (
    DiskLLMCache,
    LLMTracker,
    _has_order_by_with_limit,
    compare_dataframes,
    evaluate_single_turn,
    format_call_estimate,
    patch_llm_generate,
)
import llm.client as llm_client_mod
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
