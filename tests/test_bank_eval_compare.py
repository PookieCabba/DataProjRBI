"""Unit tests for execution-accuracy comparison logic in eval/run_bank_eval.py."""

import math
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.run_bank_eval import (
    DiskLLMCache,
    _has_order_by_with_limit,
    compare_dataframes,
)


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
