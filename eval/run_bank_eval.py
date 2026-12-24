"""Evaluate the NL2SQL data pipeline against eval/bank/questions.jsonl or conversations.jsonl.

Usage:
    venv/bin/python eval/run_bank_eval.py --split dev --llm-cache
    venv/bin/python eval/run_bank_eval.py --category count,top_n --limit 10 --budget 30
    venv/bin/python eval/run_bank_eval.py --conversations --split dev --llm-cache
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
import functools
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Any, Iterator

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import chat.agent as agent_mod
import chat.hybrid as hybrid_mod
import chat.notebook_answerer as notebook_answerer_mod
import chat.orchestrator as orchestrator_mod
import chat.router as router_mod
from config import Config, load_config
import llm.client as llm_client_mod
import pipeline.charts as charts_mod
import pipeline.explainer as explainer_mod
from pipeline.run import _run_sql_with_retries
import pipeline.sql_generator as sql_gen_mod
import rag.answerer as rag_answerer_mod

DEFAULT_QUESTIONS_PATH = ROOT / "eval" / "bank" / "questions.jsonl"
DEFAULT_CONVERSATIONS_PATH = ROOT / "eval" / "bank" / "conversations.jsonl"
DEFAULT_REPORT_PATH = ROOT / "eval" / "bank_report.md"
DEFAULT_FAILURES_PATH = ROOT / "eval" / "failures.jsonl"
DEFAULT_LLM_CACHE_PATH = ROOT / "eval" / "bank" / "llm_cache.sqlite"

NUMERIC_TOL = 1e-6

SCHEMA_COLUMNS = {
    "UCIC",
    "CUSTOMER_NAME",
    "CUST_GENDER",
    "DOB_DOI",
    "MINOR_FLAG",
    "SENIOR_CITIZEN_FLAG",
    "MOBILE_NUMBER",
    "COM_AREA_PINCODE",
    "CUSTOMER_CREATION_DATE",
    "RISK_CATEGORY",
    "LAST_KYC_UPDATE_DATE",
}

FAILURE_TYPES = (
    "wrong_filter",
    "wrong_aggregation",
    "wrong_date_logic",
    "wrong_column",
    "syntax_error",
    "cannot_answer_wrongly",
    "answered_unanswerable",
    "other",
)

_LLM_PATCH_MODULES = (
    llm_client_mod,
    sql_gen_mod,
    explainer_mod,
    charts_mod,
    orchestrator_mod,
    hybrid_mod,
    agent_mod,
    router_mod,
    rag_answerer_mod,
)

_ORDER_BY_RE = re.compile(r"\bORDER\s+BY\b", re.IGNORECASE)
_LIMIT_RE = re.compile(r"\bLIMIT\b", re.IGNORECASE)
_TRAILING_LIMIT_RE = re.compile(r"\s+LIMIT\s+(\d+)\s*$", re.IGNORECASE)
_OFFSET_RE = re.compile(r"\bOFFSET\b", re.IGNORECASE)
_AGG_RE = re.compile(
    r"\b(COUNT|SUM|AVG|MIN|MAX|GROUP\s+BY|HAVING|DISTINCT|ROUND)\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(STRFTIME|JULIANDAY|DATE|DOB_DOI|CUSTOMER_CREATION_DATE|LAST_KYC_UPDATE_DATE)\b",
    re.IGNORECASE,
)
_FILTER_RE = re.compile(
    r"\b(WHERE|AND|OR|LIKE|IN|BETWEEN|IS\s+NULL|IS\s+NOT\s+NULL|GLOB)\b",
    re.IGNORECASE,
)


class BudgetExhaustedError(RuntimeError):
    """Raised when the --budget N limit of live LLM calls is reached."""


class CacheMissInRescoreError(RuntimeError):
    """Raised when --rescore encounters a prompt not present in the LLM cache."""


class DiskLLMCache:
    """SQLite-backed on-disk cache for LLM replies keyed by provider/model/prompts."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(str(self.path))
        self._con.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_cache (
                cache_key TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                response TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._con.commit()

    @staticmethod
    def make_key(provider: str, model: str, system_prompt: str, user_prompt: str) -> str:
        payload = json.dumps(
            {
                "provider": provider,
                "model": model,
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        row = self._con.execute(
            "SELECT response FROM llm_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        if row is None or not str(row[0]).strip():
            return None
        return str(row[0])

    def set(self, key: str, provider: str, model: str, response: str) -> None:
        if not str(response).strip():
            return
        now = datetime.now(timezone.utc).isoformat()
        self._con.execute(
            """
            INSERT OR REPLACE INTO llm_cache (cache_key, provider, model, response, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (key, provider, model, response, now),
        )
        self._con.commit()

    def close(self) -> None:
        self._con.close()


class LLMTracker:
    """Tracks live LLM calls, cache hits, stop reason, and enforces --budget / --rescore."""

    def __init__(
        self,
        budget: int | None = None,
        cache: DiskLLMCache | None = None,
        cache_only: bool = False,
    ) -> None:
        self.budget = budget
        self.cache = cache
        self.cache_only = cache_only
        self.live_calls = 0
        self.cache_hits = 0
        self.rescore_misses = 0
        self.stopped_reason: str | None = None

    @property
    def total_calls(self) -> int:
        return self.live_calls + self.cache_hits

    def remaining_budget(self) -> int | None:
        if self.budget is None:
            return None
        return max(0, self.budget - self.live_calls)


@contextmanager
def patch_llm_generate(tracker: LLMTracker) -> Iterator[None]:
    """Intercept llm.client.generate across all modules for caching & budget tracking."""
    orig_generate = llm_client_mod.generate
    saved: list[tuple[Any, str, Any]] = []

    def wrapped_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
        log_path: Path = llm_client_mod.DEFAULT_LOG_PATH,
        max_output_tokens: int | None = None,
    ) -> str:
        cfg = config or load_config()
        cache_key: str | None = None
        if tracker.cache is not None:
            cache_key = DiskLLMCache.make_key(
                cfg.llm_provider, cfg.llm_model, system_prompt, user_prompt
            )
            cached = tracker.cache.get(cache_key)
            if cached is not None:
                tracker.cache_hits += 1
                return cached

        if tracker.cache_only:
            tracker.rescore_misses += 1
            raise CacheMissInRescoreError(
                "Prompt not found in LLM cache; live LLM calls are refused in --rescore mode."
            )

        if tracker.budget is not None and tracker.live_calls >= tracker.budget:
            raise BudgetExhaustedError(
                f"Reached LLM call budget of {tracker.budget} live calls."
            )

        tracker.live_calls += 1
        reply = orig_generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            config=cfg,
            log_path=log_path,
            max_output_tokens=max_output_tokens,
        )
        if tracker.cache is not None and cache_key is not None:
            tracker.cache.set(cache_key, cfg.llm_provider, cfg.llm_model, reply)
        return reply

    for mod in _LLM_PATCH_MODULES:
        if hasattr(mod, "generate"):
            saved.append((mod, "generate", getattr(mod, "generate")))
            setattr(mod, "generate", wrapped_generate)

    # Saved NotebookLM replies are reused too, because it allows only about 50 questions a day.
    def ask_with_cache(orig_ask: Any, prompt: str, config: Config) -> str:
        if tracker.cache is None:
            return orig_ask(prompt, config)
        key = DiskLLMCache.make_key("notebooklm", config.notebook_id, "", prompt)
        reply = tracker.cache.get(key)
        if reply is None:
            reply = orig_ask(prompt, config)
            tracker.cache.set(key, "notebooklm", config.notebook_id, reply)
        return reply

    for name in ("ask_notebook", "ask_notebook_mcp"):
        orig_ask = getattr(notebook_answerer_mod, name)
        saved.append((notebook_answerer_mod, name, orig_ask))
        setattr(notebook_answerer_mod, name, functools.partial(ask_with_cache, orig_ask))

    try:
        yield
    finally:
        for mod, name, orig_fn in saved:
            setattr(mod, name, orig_fn)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _has_order_by_with_limit(sql: str | None) -> bool:
    """Return True if gold SQL specifies both ORDER BY and LIMIT."""
    if not sql:
        return False
    return bool(_ORDER_BY_RE.search(sql) and _LIMIT_RE.search(sql))


def _normalize_cell(val: Any) -> Any:
    """Normalize a single cell value for tolerance-aware comparison."""
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(val, bool):
        return bool(val)
    if isinstance(val, (int, float)):
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return None
        return fval
    if hasattr(val, "item"):
        return _normalize_cell(val.item())
    if isinstance(val, str):
        s = val.strip()
        try:
            fval = float(s)
            if not (math.isnan(fval) or math.isinf(fval)):
                return fval
        except ValueError:
            pass
        return s
    return str(val).strip()


def _extract_round_decimals(sql: str | None) -> list[int]:
    """Extract decimal-place arguments from all ``ROUND(expr[, d])`` calls in SQL."""
    if not sql:
        return []
    decimals: list[int] = []
    upper = sql.upper()
    pos = 0
    while True:
        idx = upper.find("ROUND(", pos)
        if idx == -1:
            break
        if idx > 0 and (upper[idx - 1].isalnum() or upper[idx - 1] == "_"):
            pos = idx + 6
            continue
        # Scan balanced parentheses to find top-level comma inside ROUND(...)
        depth = 0
        in_single = False
        in_double = False
        top_comma_idx: int | None = None
        end_idx: int | None = None
        i = idx + 5  # points at '('
        while i < len(sql):
            ch = sql[i]
            if in_single:
                if ch == "'":
                    in_single = False
            elif in_double:
                if ch == '"':
                    in_double = False
            else:
                if ch == "'":
                    in_single = True
                elif ch == '"':
                    in_double = True
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        end_idx = i
                        break
                elif ch == "," and depth == 1:
                    top_comma_idx = i
            i += 1
        if end_idx is None:
            break
        if top_comma_idx is None:
            decimals.append(0)
        else:
            arg_str = sql[top_comma_idx + 1 : end_idx].strip()
            try:
                decimals.append(int(arg_str))
            except ValueError:
                pass
        pos = idx + 6
    return decimals


def compute_numeric_tolerance(gold_sql: str | None, system_sql: str | None) -> float:
    """Return half of the coarser ROUND unit used by gold or system SQL, else 1e-6."""
    decimals = _extract_round_decimals(gold_sql) + _extract_round_decimals(system_sql)
    if not decimals:
        return NUMERIC_TOL
    coarsest_d = min(decimals)
    return 0.5 * (10.0 ** (-coarsest_d))


def _cells_equal(a: Any, b: Any, tol: float = NUMERIC_TOL) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= tol + 1e-12
    return a == b


def _rows_equal(row_a: tuple[Any, ...], row_b: tuple[Any, ...], tol: float = NUMERIC_TOL) -> bool:
    if len(row_a) != len(row_b):
        return False
    return all(_cells_equal(x, y, tol=tol) for x, y in zip(row_a, row_b))


def _sort_key_cell(val: Any) -> tuple[int, Any]:
    if val is None:
        return (0, "")
    if isinstance(val, bool):
        return (1, int(val))
    if isinstance(val, float):
        return (2, round(val, 5))
    return (3, str(val))


def _df_to_rows(df: pd.DataFrame) -> list[tuple[Any, ...]]:
    return [
        tuple(_normalize_cell(cell) for cell in row)
        for row in df.itertuples(index=False, name=None)
    ]


def _multiset_1d_equal(
    col_a: list[Any], col_b: list[Any], tol: float = NUMERIC_TOL
) -> bool:
    """Return True if two 1D value lists are equal as multisets within tolerance."""
    if len(col_a) != len(col_b):
        return False
    a_sorted = sorted(col_a, key=_sort_key_cell)
    b_sorted = sorted(col_b, key=_sort_key_cell)
    if all(_cells_equal(x, y, tol=tol) for x, y in zip(a_sorted, b_sorted)):
        return True

    unmatched = list(b_sorted)
    for x in a_sorted:
        match_idx: int | None = None
        for idx, y in enumerate(unmatched):
            if _cells_equal(x, y, tol=tol):
                match_idx = idx
                break
        if match_idx is None:
            return False
        unmatched.pop(match_idx)
    return True


def _multiset_rows_equal(
    gold_rows: list[tuple[Any, ...]],
    sys_rows: list[tuple[Any, ...]],
    tol: float = NUMERIC_TOL,
) -> bool:
    """Return True if two lists of row tuples match as multisets within tolerance."""
    if len(gold_rows) != len(sys_rows):
        return False
    gold_sorted = sorted(gold_rows, key=lambda r: tuple(_sort_key_cell(c) for c in r))
    sys_sorted = sorted(sys_rows, key=lambda r: tuple(_sort_key_cell(c) for c in r))

    if all(_rows_equal(g, s, tol=tol) for g, s in zip(gold_sorted, sys_sorted)):
        return True

    unmatched = list(sys_sorted)
    for g_row in gold_sorted:
        match_idx: int | None = None
        for idx, s_row in enumerate(unmatched):
            if _rows_equal(g_row, s_row, tol=tol):
                match_idx = idx
                break
        if match_idx is None:
            return False
        unmatched.pop(match_idx)
    return True


def _find_bipartite_match(candidates: list[list[int]]) -> list[int] | None:
    """Find an injective assignment g -> s from candidate lists, or None."""
    n_gold = len(candidates)
    matched_sys: dict[int, int] = {}

    def dfs(g: int, seen: set[int]) -> bool:
        for s in candidates[g]:
            if s in seen:
                continue
            seen.add(s)
            if s not in matched_sys or dfs(matched_sys[s], seen):
                matched_sys[s] = g
                return True
        return False

    for g in range(n_gold):
        if not dfs(g, set()):
            return None

    assignment = [-1] * n_gold
    for s, g in matched_sys.items():
        assignment[g] = s
    return assignment


def compare_dataframes(
    gold_df: pd.DataFrame,
    sys_df: pd.DataFrame,
    order_sensitive: bool,
    tol: float = NUMERIC_TOL,
    answer_columns: list[str] | None = None,
) -> tuple[bool, str]:
    """Compare two DataFrames ignoring column aliases, with numeric tolerance.

    When ``answer_columns`` is provided, only those gold columns are required to
    appear as distinct columns of the system result with the same rows (extra
    system columns are allowed; missing non-answer gold columns are allowed).
    """
    if answer_columns:
        missing_ans = [c for c in answer_columns if c not in gold_df.columns]
        if missing_ans:
            return False, f"Gold DataFrame missing declared answer_columns: {missing_ans}"
        gold_df = gold_df[answer_columns]

    n_rows_gold, n_cols_gold = gold_df.shape
    n_rows_sys, n_cols_sys = sys_df.shape

    if n_rows_gold != n_rows_sys:
        return (
            False,
            f"Row count mismatch: gold={n_rows_gold}, system={n_rows_sys}",
        )
    if n_cols_sys < n_cols_gold:
        return (
            False,
            f"Column count mismatch: gold={n_cols_gold}, system={n_cols_sys}",
        )
    if n_rows_gold == 0:
        return True, "ok"

    gold_rows = _df_to_rows(gold_df)
    sys_rows = _df_to_rows(sys_df)

    # Fast path when column counts match and positional order already matches.
    if n_cols_gold == n_cols_sys:
        if order_sensitive:
            if all(_rows_equal(g, s, tol=tol) for g, s in zip(gold_rows, sys_rows)):
                return True, "ok"
        else:
            if _multiset_rows_equal(gold_rows, sys_rows, tol=tol):
                return True, "ok"

    gold_cols = [[row[c] for row in gold_rows] for c in range(n_cols_gold)]
    sys_cols = [[row[c] for row in sys_rows] for c in range(n_cols_sys)]

    if order_sensitive:
        candidates: list[list[int]] = []
        for g in range(n_cols_gold):
            cands = [
                s
                for s in range(n_cols_sys)
                if all(
                    _cells_equal(gold_cols[g][i], sys_cols[s][i], tol=tol)
                    for i in range(n_rows_gold)
                )
            ]
            if not cands:
                return (
                    False,
                    f"Order-sensitive mismatch: gold column {g} has no matching system column",
                )
            candidates.append(cands)
        if _find_bipartite_match(candidates) is not None:
            return True, "ok"
        return False, "Order-sensitive column assignment mismatch"

    # Unordered lenient column matching: prune by 1D column multiset first,
    # then verify full row-wise multiset equality on injective column assignments.
    candidates = []
    for g in range(n_cols_gold):
        cands = [
            s
            for s in range(n_cols_sys)
            if _multiset_1d_equal(gold_cols[g], sys_cols[s], tol=tol)
        ]
        if not cands:
            return (
                False,
                f"Unmatched gold column {g} (no system column with matching values)",
            )
        candidates.append(cands)

    # Order gold columns with fewest candidates first for fast backtracking.
    order = sorted(range(n_cols_gold), key=lambda g: len(candidates[g]))
    mapping = [-1] * n_cols_gold
    used_sys: set[int] = set()

    def search(pos: int) -> bool:
        if pos == n_cols_gold:
            projected = [
                tuple(row[mapping[g]] for g in range(n_cols_gold)) for row in sys_rows
            ]
            return _multiset_rows_equal(gold_rows, projected, tol=tol)
        g = order[pos]
        for s in candidates[g]:
            if s in used_sys:
                continue
            used_sys.add(s)
            mapping[g] = s
            if search(pos + 1):
                return True
            used_sys.remove(s)
            mapping[g] = -1
        return False

    if search(0):
        return True, "ok"
    return False, "Row/column multiset mismatch across all candidate column mappings"


def _strip_trailing_limit(sql: str | None) -> tuple[str | None, int | None]:
    """Strip a trailing ``LIMIT K`` (when no OFFSET is present) and return ``(sql_no_limit, K)``."""
    if not sql or _OFFSET_RE.search(sql):
        return None, None
    cleaned = sql.strip().rstrip(";").strip()
    m = _TRAILING_LIMIT_RE.search(cleaned)
    if not m:
        return None, None
    return cleaned[: m.start()].strip(), int(m.group(1))


def _extract_primary_order_by_col(sql: str, columns: list[str]) -> str | None:
    """Return the column name in ``columns`` matching the first ORDER BY item, if any."""
    matches = list(_ORDER_BY_RE.finditer(sql))
    if not matches:
        return None
    tail = sql[matches[-1].end() :].strip()
    tail = _TRAILING_LIMIT_RE.sub("", tail).strip()
    # First comma-separated ORDER BY item (at paren depth 0)
    depth = 0
    first_item = tail
    for i, ch in enumerate(tail):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            first_item = tail[:i]
            break
    expr = re.sub(r"\s+(ASC|DESC)\s*$", "", first_item.strip(), flags=re.IGNORECASE).strip()
    expr = expr.strip('"').strip("'").strip("`")
    col_map = {c.lower(): c for c in columns}
    return col_map.get(expr.lower())


def _is_multiset_subset(
    sub_rows: list[tuple[Any, ...]],
    pool_rows: list[tuple[Any, ...]],
    tol: float = NUMERIC_TOL,
) -> bool:
    """Return True if every row in ``sub_rows`` matches a distinct row in ``pool_rows``."""
    if len(sub_rows) > len(pool_rows):
        return False
    remaining = list(pool_rows)
    for row in sub_rows:
        match_idx: int | None = None
        for idx, cand in enumerate(remaining):
            if _rows_equal(row, cand, tol=tol):
                match_idx = idx
                break
        if match_idx is None:
            return False
        remaining.pop(match_idx)
    return True


def compare_with_limit_ties(
    full_gold_df: pd.DataFrame,
    sys_df: pd.DataFrame,
    limit_k: int,
    primary_order_col: str,
    tol: float = NUMERIC_TOL,
    answer_columns: list[str] | None = None,
) -> tuple[bool, str]:
    """Accept ``sys_df`` if its ``limit_k`` rows respect rank buckets and pick validly from ties."""
    if len(sys_df) != limit_k:
        return False, f"Row count mismatch for LIMIT {limit_k}: system={len(sys_df)}"
    if len(full_gold_df) < limit_k:
        return False, f"Full gold result has fewer than LIMIT {limit_k} rows"
    if primary_order_col not in full_gold_df.columns:
        return False, f"Primary ORDER BY column {primary_order_col!r} not in gold DataFrame"

    # Build ordered rank buckets by primary ORDER BY value.
    order_vals = [_normalize_cell(v) for v in full_gold_df[primary_order_col].tolist()]
    buckets: list[tuple[int, int]] = []
    start = 0
    while start < len(order_vals):
        end = start + 1
        while end < len(order_vals) and _cells_equal(order_vals[start], order_vals[end], tol=tol):
            end += 1
        buckets.append((start, end))
        if end >= limit_k:
            break
        start = end

    # Determine the end of the boundary bucket (the last bucket in `buckets`).
    boundary_end = buckets[-1][1]
    eligible_gold_df = full_gold_df.iloc[:boundary_end]
    if answer_columns:
        missing_ans = [c for c in answer_columns if c not in eligible_gold_df.columns]
        if missing_ans:
            return False, f"Gold DataFrame missing declared answer_columns: {missing_ans}"
        eligible_gold_df = eligible_gold_df[answer_columns]

    n_cols_gold = eligible_gold_df.shape[1]
    n_cols_sys = sys_df.shape[1]
    if n_cols_sys < n_cols_gold:
        return False, f"Column count mismatch: gold={n_cols_gold}, system={n_cols_sys}"

    gold_rows = _df_to_rows(eligible_gold_df)
    sys_rows = _df_to_rows(sys_df)

    # Candidate system columns for each gold column: every value in sys_col must appear in gold_col.
    gold_cols = [[row[c] for row in gold_rows] for c in range(n_cols_gold)]
    sys_cols = [[row[c] for row in sys_rows] for c in range(n_cols_sys)]

    candidates: list[list[int]] = []
    for g in range(n_cols_gold):
        cands: list[int] = []
        for s in range(n_cols_sys):
            if all(any(_cells_equal(sv, gv, tol=tol) for gv in gold_cols[g]) for sv in sys_cols[s]):
                cands.append(s)
        if not cands:
            return False, f"Tie-aware mismatch: gold column {g} has no compatible system column"
        candidates.append(cands)

    order = sorted(range(n_cols_gold), key=lambda g: len(candidates[g]))
    mapping = [-1] * n_cols_gold
    used_sys: set[int] = set()

    def matches_buckets(projected: list[tuple[Any, ...]]) -> bool:
        for b_start, b_end in buckets:
            if b_end <= limit_k:
                if not _multiset_rows_equal(
                    gold_rows[b_start:b_end], projected[b_start:b_end], tol=tol
                ):
                    return False
            else:
                if not _is_multiset_subset(
                    projected[b_start:limit_k], gold_rows[b_start:b_end], tol=tol
                ):
                    return False
        return True

    def search(pos: int) -> bool:
        if pos == n_cols_gold:
            projected = [
                tuple(row[mapping[g]] for g in range(n_cols_gold)) for row in sys_rows
            ]
            return matches_buckets(projected)
        g = order[pos]
        for s in candidates[g]:
            if s in used_sys:
                continue
            used_sys.add(s)
            mapping[g] = s
            if search(pos + 1):
                return True
            used_sys.remove(s)
            mapping[g] = -1
        return False

    if search(0):
        return True, "ok (matched within ORDER BY LIMIT ties)"
    return False, "Order-sensitive mismatch (including LIMIT boundary ties)"


def compare_sql_results(
    con: sqlite3.Connection,
    gold_sql: str,
    sys_sql: str,
    sys_df: pd.DataFrame,
    answer_columns: list[str] | None = None,
    gold_sql_alternatives: list[str] | None = None,
) -> tuple[bool, str]:
    """Compare system SQL output against gold SQL (with LIMIT-tie support) and any alternatives."""

    def _check_one(
        candidate_gold_sql: str,
        ans_cols: list[str] | None,
    ) -> tuple[bool, str]:
        tol = compute_numeric_tolerance(candidate_gold_sql, sys_sql)
        order_sensitive = _has_order_by_with_limit(candidate_gold_sql)
        gold_df = _exec_readonly_sql(con, candidate_gold_sql)
        ok, reason = compare_dataframes(
            gold_df,
            sys_df,
            order_sensitive=order_sensitive,
            tol=tol,
            answer_columns=ans_cols,
        )
        if ok:
            return True, "ok"
        if order_sensitive:
            unlimited_sql, limit_k = _strip_trailing_limit(candidate_gold_sql)
            if unlimited_sql and limit_k:
                full_gold_df = _exec_readonly_sql(con, unlimited_sql)
                primary_col = _extract_primary_order_by_col(
                    unlimited_sql, list(full_gold_df.columns)
                )
                if primary_col and len(full_gold_df) > limit_k:
                    tie_ok, tie_reason = compare_with_limit_ties(
                        full_gold_df,
                        sys_df,
                        limit_k=limit_k,
                        primary_order_col=primary_col,
                        tol=tol,
                        answer_columns=ans_cols,
                    )
                    if tie_ok:
                        return True, tie_reason
        return False, reason

    passed, primary_reason = _check_one(gold_sql, answer_columns)
    if passed:
        return True, primary_reason

    for alt_sql in gold_sql_alternatives or []:
        alt_ok, _ = _check_one(alt_sql, None)
        if alt_ok:
            return True, "ok (matched gold_sql_alternative)"

    return False, primary_reason


def _extract_columns(sql: str) -> set[str]:
    upper = sql.upper()
    return {col for col in SCHEMA_COLUMNS if re.search(rf"\b{col}\b", upper)}


def classify_failure(
    *,
    answerable: bool,
    category: str,
    gold_sql: str | None,
    system_sql: str | None,
    coverage: str,
    error: str | None,
    diff_reason: str,
) -> str:
    """Guess a failure type from gold SQL, system SQL, coverage, and error message."""
    if not answerable:
        return "answered_unanswerable"

    err_lower = (error or "").lower()
    sys_sql_clean = (system_sql or "").strip()

    if sys_sql_clean.upper() == "CANNOT_ANSWER" or (
        coverage == "none" and not err_lower.startswith("query failed") and "syntax" not in err_lower
    ):
        return "cannot_answer_wrongly"

    if error:
        if "no such column" in err_lower:
            return "wrong_column"
        if any(
            tok in err_lower
            for tok in ("syntax", "parse", "validator", "no such table", "execution", "query failed")
        ):
            return "syntax_error"

    if not sys_sql_clean:
        return "syntax_error"

    gold_clean = (gold_sql or "").strip()
    gold_cols = _extract_columns(gold_clean)
    sys_cols = _extract_columns(sys_sql_clean)

    gold_dates = {m.group(1).upper() for m in _DATE_RE.finditer(gold_clean)}
    sys_dates = {m.group(1).upper() for m in _DATE_RE.finditer(sys_sql_clean)}
    if (
        category in {"age_from_dob", "date_year_month_buckets", "creation_date_ranges", "time_since_creation"}
        or gold_dates != sys_dates
    ):
        if gold_dates or sys_dates:
            return "wrong_date_logic"

    if gold_cols != sys_cols:
        return "wrong_column"

    gold_aggs = sorted(m.group(1).upper() for m in _AGG_RE.finditer(gold_clean))
    sys_aggs = sorted(m.group(1).upper() for m in _AGG_RE.finditer(sys_sql_clean))
    if gold_aggs != sys_aggs:
        return "wrong_aggregation"

    gold_filters = sorted(m.group(1).upper() for m in _FILTER_RE.finditer(gold_clean))
    sys_filters = sorted(m.group(1).upper() for m in _FILTER_RE.finditer(sys_sql_clean))
    if gold_filters != sys_filters or any(
        k in diff_reason for k in ("Row count mismatch", "Shape mismatch", "Unmatched", "multiset mismatch")
    ):
        return "wrong_filter"

    return "other"


def _exec_readonly_sql(con: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, con)


def _filter_records(
    records: list[dict[str, Any]],
    split: str | None,
    categories: set[str] | None,
    ids: set[str] | None,
    limit: int | None,
    is_conversations: bool,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for rec in records:
        if split and rec.get("split") != split:
            continue
        if ids and rec.get("id") not in ids:
            continue
        if categories and not is_conversations and rec.get("category") not in categories:
            continue
        out.append(rec)
    if limit is not None and limit >= 0:
        out = out[:limit]
    return out


def format_call_estimate(items: list[dict[str, Any]], is_conversations: bool) -> str:
    """Format the pre-run LLM call estimate for SQL-only evaluation."""
    if is_conversations:
        n_turns = sum(
            1
            for conv in items
            for turn in conv.get("turns", [])
            if turn.get("followup_type") in {"new_query", "refine_sql", "transform_result"}
        )
        return (
            f"{len(items)} conversations ({n_turns} SQL/transform turns), "
            f"about {n_turns} to {2 * n_turns} LLM calls (1 per turn plus retries)"
        )
    n = len(items)
    return f"{n} questions, about {n} to {2 * n} LLM calls (1 per question plus retries)"


def evaluate_single_turn(
    questions: list[dict[str, Any]],
    cfg: Config,
    con: sqlite3.Connection,
    tracker: LLMTracker,
    delay: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Evaluate single-turn questions via the SQL-only path (generate, validate, execute + retries)."""
    results: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for idx, rec in enumerate(questions):
        qid = str(rec["id"])
        question = str(rec["question"])
        category = str(rec["category"])
        difficulty = str(rec["difficulty"])
        split = str(rec["split"])
        answerable = bool(rec["answerable"])
        gold_sql = rec.get("gold_sql")
        answer_columns = rec.get("answer_columns")
        gold_sql_alternatives = rec.get("gold_sql_alternatives") or []
        notes = str(rec.get("notes") or "")

        if idx > 0 and delay > 0:
            time.sleep(delay)

        calls_before = tracker.total_calls
        live_before = tracker.live_calls

        try:
            sys_sql_raw, _sys_df_pipe, _attempts, sys_error = _run_sql_with_retries(
                question=question,
                config=cfg,
            )
        except CacheMissInRescoreError:
            print(f"[{idx + 1}/{len(questions)}] {qid} -> SKIP (cache miss in --rescore mode)")
            continue
        except BudgetExhaustedError:
            tracker.stopped_reason = "budget"
            print(f"[BUDGET] Stopped at {qid} after {tracker.live_calls} live LLM calls.")
            break
        except llm_client_mod.LLMRateLimitError as exc:
            if exc.daily_limit_reached or llm_client_mod.was_daily_limit_reached():
                tracker.stopped_reason = "daily_limit"
                print(
                    f"[DAILY LIMIT] Stopped at {qid} after {tracker.live_calls} live LLM calls; "
                    "writing partial report."
                )
                break
            raise

        llm_calls_used = tracker.total_calls - calls_before
        live_calls_used = tracker.live_calls - live_before

        sys_sql = sys_sql_raw or None
        coverage = "none" if (sys_error or (sys_sql and sys_sql.strip().upper() == "CANNOT_ANSWER")) else "full"

        passed = False
        diff_reason = ""
        failure_type: str | None = None

        if not answerable:
            is_refused = (
                (isinstance(sys_sql, str) and sys_sql.strip().upper() == "CANNOT_ANSWER")
                or coverage == "none"
            )
            if is_refused:
                passed = True
                diff_reason = "ok (refused unanswerable)"
            else:
                passed = False
                diff_reason = f"Expected CANNOT_ANSWER or coverage=none, got coverage={coverage!r}, sql={sys_sql!r}"
                failure_type = "answered_unanswerable"
        else:
            if not sys_sql or sys_sql.strip().upper() == "CANNOT_ANSWER" or sys_error:
                passed = False
                diff_reason = sys_error or f"No executable SQL returned (sql={sys_sql!r}, coverage={coverage!r})"
            else:
                try:
                    sys_df = _exec_readonly_sql(con, sys_sql)
                except Exception as exc:
                    passed = False
                    sys_error = f"System SQL execution error: {exc}"
                    diff_reason = sys_error
                else:
                    try:
                        passed, diff_reason = compare_sql_results(
                            con=con,
                            gold_sql=str(gold_sql),
                            sys_sql=sys_sql,
                            sys_df=sys_df,
                            answer_columns=answer_columns,
                            gold_sql_alternatives=gold_sql_alternatives,
                        )
                    except Exception as exc:
                        passed = False
                        diff_reason = f"Gold SQL execution error: {exc}"

            if not passed:
                failure_type = classify_failure(
                    answerable=answerable,
                    category=category,
                    gold_sql=gold_sql,
                    system_sql=sys_sql,
                    coverage=coverage,
                    error=sys_error,
                    diff_reason=diff_reason,
                )

        row_result = {
            "id": qid,
            "category": category,
            "difficulty": difficulty,
            "split": split,
            "answerable": answerable,
            "question": question,
            "gold_sql": gold_sql,
            "system_sql": sys_sql,
            "coverage": coverage,
            "passed": passed,
            "failure_type": failure_type,
            "error": diff_reason if not passed else None,
            "llm_calls": llm_calls_used,
            "live_llm_calls": live_calls_used,
            "notes": notes,
        }
        results.append(row_result)
        if not passed:
            failures.append(row_result)

        status_str = "PASS" if passed else f"FAIL ({failure_type})"
        print(
            f"[{idx + 1}/{len(questions)}] {qid} ({category}/{difficulty}) -> {status_str} "
            f"| llm_calls={llm_calls_used} (live={live_calls_used})"
        )

    return results, failures


def evaluate_conversations(
    conversations: list[dict[str, Any]],
    cfg: Config,
    con: sqlite3.Connection,
    tracker: LLMTracker,
    delay: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Evaluate 3-turn conversations via the SQL-only path (skipping router, explainer, charts)."""
    results: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    budget_hit = False

    for c_idx, conv in enumerate(conversations):
        if budget_hit:
            break
        cid = str(conv["id"])
        split = str(conv.get("split", ""))
        pattern = str(conv.get("pattern", ""))

        gold_last_df: pd.DataFrame | None = None
        sys_last_question = ""
        sys_last_sql = ""
        sys_last_df: pd.DataFrame | None = None

        for turn in conv.get("turns", []):
            if (c_idx > 0 or turn["turn"] > 1) and delay > 0:
                time.sleep(delay)

            tnum = int(turn["turn"])
            tid = f"{cid}.T{tnum}"
            question = str(turn["question"])
            ftype = str(turn["followup_type"])
            gold_sql = turn.get("gold_sql")
            gold_op = turn.get("gold_result_op")
            answer_columns = turn.get("answer_columns")
            notes = str(turn.get("notes") or "")

            calls_before = tracker.total_calls
            live_before = tracker.live_calls

            passed = False
            diff_reason = ""
            failure_type: str | None = None
            sys_sql: str | None = None
            sys_error: str | None = None
            coverage = "full"

            try:
                if ftype in {"new_query", "refine_sql"}:
                    gold_df = _exec_readonly_sql(con, str(gold_sql))
                    gold_last_df = gold_df

                    if ftype == "refine_sql" and sys_last_sql:
                        prompt_q = (
                            f"Previous question: {sys_last_question}\n"
                            f"Previous SQL:\n{sys_last_sql}\n"
                            f"Follow-up request: {question}\n"
                            "Instruction: modify the previous SQL to satisfy the new request; keep everything else."
                        )
                    else:
                        prompt_q = question

                    sys_sql_raw, pipe_df, _attempts, sys_error = _run_sql_with_retries(
                        question=prompt_q,
                        config=cfg,
                    )
                    sys_sql = sys_sql_raw or None
                    coverage = "none" if (sys_error or (sys_sql and sys_sql.strip().upper() == "CANNOT_ANSWER")) else "full"

                    if not sys_sql or sys_error:
                        passed = False
                        diff_reason = sys_error or "No SQL returned"
                    else:
                        try:
                            sys_df = _exec_readonly_sql(con, sys_sql)
                            sys_last_question = question
                            sys_last_sql = sys_sql
                            sys_last_df = sys_df
                            passed, diff_reason = compare_sql_results(
                                con=con,
                                gold_sql=str(gold_sql),
                                sys_sql=sys_sql,
                                sys_df=sys_df,
                                answer_columns=answer_columns,
                                gold_sql_alternatives=turn.get("gold_sql_alternatives") or [],
                            )
                        except Exception as exc:
                            passed = False
                            sys_error = f"System SQL execution error: {exc}"
                            diff_reason = sys_error

                elif ftype == "transform_result":
                    if gold_last_df is None or sys_last_df is None:
                        passed = False
                        diff_reason = "No prior DataFrame available for transform_result"
                        coverage = "none"
                    else:
                        gold_df, _ = orchestrator_mod._apply_transform_ops(
                            gold_last_df, gold_op, standalone=question
                        )
                        gold_last_df = gold_df
                        dtypes = {str(c): str(dt) for c, dt in sys_last_df.dtypes.items()}
                        user_prompt = (
                            f"Columns and dtypes: {dtypes}\n"
                            f"Row count: {len(sys_last_df)}\n"
                            f"Follow-up request: {question}\nJSON:"
                        )
                        raw_ops = llm_client_mod.generate(
                            system_prompt=orchestrator_mod._TRANSFORM_SYSTEM_PROMPT,
                            user_prompt=user_prompt,
                            temperature=0.0,
                            config=cfg,
                        )
                        ops = orchestrator_mod._parse_transform_ops(raw_ops)
                        if not ops:
                            passed = False
                            sys_error = "No valid transform operations returned."
                            diff_reason = sys_error
                            coverage = "none"
                        else:
                            try:
                                transformed_df, _ = orchestrator_mod._apply_transform_ops(
                                    sys_last_df, ops, standalone=question
                                )
                                sys_last_df = transformed_df
                                sys_sql = sys_last_sql or None
                                order_sensitive = any(
                                    op.get("op") in {"sort", "limit"} for op in (gold_op or [])
                                )
                                passed, diff_reason = compare_dataframes(
                                    gold_df,
                                    transformed_df,
                                    order_sensitive=order_sensitive,
                                    tol=compute_numeric_tolerance(sys_last_sql, sys_last_sql),
                                    answer_columns=answer_columns,
                                )
                            except Exception as exc:
                                passed = False
                                sys_error = f"Transform op failed: {exc}"
                                diff_reason = sys_error
                                coverage = "none"

                elif ftype == "explain_result":
                    # SQL-only eval skips explainer LLM calls; pass if prior DataFrame is non-empty.
                    if sys_last_df is not None and not sys_last_df.empty:
                        passed = True
                        diff_reason = "ok (explainer skipped in SQL-only eval)"
                        sys_sql = sys_last_sql or None
                    else:
                        passed = False
                        diff_reason = "No prior non-empty DataFrame for explain_result"
                        coverage = "none"
            except CacheMissInRescoreError:
                print(f"[{c_idx + 1}/{len(conversations)}] {tid} -> SKIP (cache miss in --rescore mode)")
                break
            except BudgetExhaustedError:
                tracker.stopped_reason = "budget"
                print(f"[BUDGET] Stopped at {tid} after {tracker.live_calls} live LLM calls.")
                budget_hit = True
                break
            except llm_client_mod.LLMRateLimitError as exc:
                if exc.daily_limit_reached or llm_client_mod.was_daily_limit_reached():
                    tracker.stopped_reason = "daily_limit"
                    print(
                        f"[DAILY LIMIT] Stopped at {tid} after {tracker.live_calls} live LLM calls; "
                        "writing partial report."
                    )
                    budget_hit = True
                    break
                raise

            llm_calls_used = tracker.total_calls - calls_before
            live_calls_used = tracker.live_calls - live_before

            if not passed:
                failure_type = classify_failure(
                    answerable=True,
                    category=ftype,
                    gold_sql=gold_sql,
                    system_sql=sys_sql,
                    coverage=coverage,
                    error=sys_error,
                    diff_reason=diff_reason,
                )

            turn_result = {
                "id": tid,
                "category": ftype,
                "difficulty": pattern or "conversation",
                "split": split,
                "answerable": True,
                "question": question,
                "gold_sql": gold_sql,
                "system_sql": sys_sql,
                "coverage": coverage,
                "passed": passed,
                "failure_type": failure_type,
                "error": diff_reason if not passed else None,
                "llm_calls": llm_calls_used,
                "live_llm_calls": live_calls_used,
                "notes": notes,
            }
            results.append(turn_result)
            if not passed:
                failures.append(turn_result)

            status_str = "PASS" if passed else f"FAIL ({failure_type})"
            print(
                f"[{c_idx + 1}/{len(conversations)}] {tid} ({ftype}) -> {status_str} "
                f"| llm_calls={llm_calls_used} (live={live_calls_used})"
            )

    return results, failures


def _md_escape(text: Any) -> str:
    if text is None:
        return "null"
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def write_report(
    report_path: Path,
    results: list[dict[str, Any]],
    failures: list[dict[str, Any]],
    *,
    cfg: Config,
    tracker: LLMTracker,
    args: argparse.Namespace,
) -> None:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    acc = (100.0 * passed / total) if total else 0.0

    ans_rows = [r for r in results if r["answerable"]]
    unans_rows = [r for r in results if not r["answerable"]]
    ans_passed = sum(1 for r in ans_rows if r["passed"])
    unans_passed = sum(1 for r in unans_rows if r["passed"])

    status_label = (
        f"partial (stopped: `{tracker.stopped_reason}`)"
        if tracker.stopped_reason
        else "complete"
    )
    lines: list[str] = [
        "# Bank Evaluation Report",
        "",
        f"- **Generated (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Run Status:** {status_label}",
        f"- **Mode:** {'conversations' if args.conversations else 'single-turn'}",
        f"- **Provider / Model:** `{cfg.llm_provider}` / `{cfg.llm_model}`",
        f"- **Filters:** split=`{args.split or 'all'}`, category=`{args.category or 'all'}`, "
        f"ids=`{args.ids or 'all'}`, limit=`{args.limit}`",
        f"- **LLM Calls:** live=`{tracker.live_calls}`, cache_hits=`{tracker.cache_hits}`, "
        f"budget=`{args.budget if args.budget is not None else 'unlimited'}`",
        "",
        "## Overall Accuracy",
        "",
        f"- **Overall:** **{passed}/{total} ({acc:.2f}%)**",
    ]
    if ans_rows:
        lines.append(
            f"- **Answerable:** {ans_passed}/{len(ans_rows)} ({100.0 * ans_passed / len(ans_rows):.2f}%)"
        )
    if unans_rows:
        lines.append(
            f"- **Unanswerable:** {unans_passed}/{len(unans_rows)} ({100.0 * unans_passed / len(unans_rows):.2f}%)"
        )

    # Accuracy per category
    lines.extend(["", "## Accuracy by Category", "", "| Category | Passed | Total | Accuracy |", "| :--- | ---: | ---: | ---: |"])
    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        by_cat[str(r["category"])].append(r)
    for cat in sorted(by_cat):
        rows = by_cat[cat]
        p = sum(1 for r in rows if r["passed"])
        lines.append(f"| `{cat}` | {p} | {len(rows)} | {100.0 * p / len(rows):.2f}% |")

    # Accuracy per difficulty
    lines.extend(["", "## Accuracy by Difficulty", "", "| Difficulty | Passed | Total | Accuracy |", "| :--- | ---: | ---: | ---: |"])
    by_diff: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        by_diff[str(r["difficulty"])].append(r)
    diff_order = [d for d in ("easy", "medium", "hard") if d in by_diff] + sorted(
        d for d in by_diff if d not in {"easy", "medium", "hard"}
    )
    for diff in diff_order:
        rows = by_diff[diff]
        p = sum(1 for r in rows if r["passed"])
        lines.append(f"| `{diff}` | {p} | {len(rows)} | {100.0 * p / len(rows):.2f}% |")

    # Failure type breakdown
    lines.extend(["", "## Failure Summary", ""])
    if not failures:
        lines.append("No failures recorded.")
    else:
        ft_counts = Counter(str(f.get("failure_type") or "other") for f in failures)
        lines.extend(["| Failure Type | Count |", "| :--- | ---: |"])
        for ftype in FAILURE_TYPES:
            if ft_counts[ftype]:
                lines.append(f"| `{ftype}` | {ft_counts[ftype]} |")

        lines.extend(
            [
                "",
                "## Failures",
                "",
                "| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for f in failures:
            lines.append(
                f"| `{_md_escape(f['id'])}` "
                f"| `{_md_escape(f['category'])}` "
                f"| `{_md_escape(f['difficulty'])}` "
                f"| `{_md_escape(f['failure_type'])}` "
                f"| {_md_escape(f['question'])} "
                f"| `{_md_escape(f['gold_sql'])}` "
                f"| `{_md_escape(f['system_sql'])}` "
                f"| {_md_escape(f['error'])} |"
            )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_failures_jsonl(failures_path: Path, failures: list[dict[str, Any]]) -> None:
    failures_path.parent.mkdir(parents=True, exist_ok=True)
    with failures_path.open("w", encoding="utf-8") as fh:
        for rec in failures:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run NL2SQL execution-accuracy evaluation on the question bank."
    )
    parser.add_argument("--split", choices=("train", "dev", "test"), default=None)
    parser.add_argument(
        "--category",
        type=str,
        default=None,
        help="Filter by category (comma-separated for multiple).",
    )
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Filter by comma-separated IDs (e.g. Q001,Q002 or C001).",
    )
    parser.add_argument("--limit", type=int, default=None, help="Max items to evaluate.")
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Seconds to sleep between evaluated items/turns.",
    )
    parser.add_argument(
        "--budget",
        type=int,
        default=None,
        help="Maximum number of live (uncached) LLM calls allowed.",
    )
    parser.add_argument(
        "--conversations",
        action="store_true",
        help="Evaluate eval/bank/conversations.jsonl instead of single-turn questions.",
    )
    parser.add_argument(
        "--llm-cache",
        action="store_true",
        help="Enable on-disk LLM reply cache keyed by provider, model, system prompt, and user prompt.",
    )
    parser.add_argument(
        "--rescore",
        action="store_true",
        help="Re-score using the on-disk LLM cache only and refuse any live LLM call.",
    )
    parser.add_argument("--questions-path", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--conversations-path", type=Path, default=DEFAULT_CONVERSATIONS_PATH)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--failures-path", type=Path, default=DEFAULT_FAILURES_PATH)
    parser.add_argument("--llm-cache-path", type=Path, default=DEFAULT_LLM_CACHE_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = load_config()
    # Disable the app's internal SQL/explanation cache during eval so --llm-cache controls caching.
    eval_cfg = replace(cfg, cache_enabled=False)

    categories = (
        {c.strip() for c in args.category.split(",") if c.strip()}
        if args.category
        else None
    )
    ids = {i.strip() for i in args.ids.split(",") if i.strip()} if args.ids else None

    source_path = args.conversations_path if args.conversations else args.questions_path
    all_items = _load_jsonl(source_path)
    items = _filter_records(
        all_items,
        split=args.split,
        categories=categories,
        ids=ids,
        limit=args.limit,
        is_conversations=args.conversations,
    )

    use_cache = bool(args.llm_cache or args.rescore)
    estimate_str = format_call_estimate(items, is_conversations=args.conversations)
    budget_note = f" | budget={args.budget}" if args.budget is not None else ""
    cache_note = "rescore (cache-only)" if args.rescore else ("enabled" if use_cache else "disabled")

    print(estimate_str)
    print(
        f"Config: provider={eval_cfg.llm_provider} model={eval_cfg.llm_model} "
        f"| llm-cache={cache_note}{budget_note}"
    )

    if not items:
        print("No items matched the given filters.")
        return 0

    db_path = Path(eval_cfg.db_path)
    if not db_path.is_absolute():
        db_path = ROOT / db_path

    llm_cache = DiskLLMCache(args.llm_cache_path) if use_cache else None
    tracker = LLMTracker(budget=args.budget, cache=llm_cache, cache_only=args.rescore)

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        with patch_llm_generate(tracker):
            if args.conversations:
                results, failures = evaluate_conversations(
                    items, eval_cfg, con, tracker, delay=args.delay
                )
            else:
                results, failures = evaluate_single_turn(
                    items, eval_cfg, con, tracker, delay=args.delay
                )
    finally:
        con.close()
        if llm_cache is not None:
            llm_cache.close()

    write_report(
        args.report_path,
        results,
        failures,
        cfg=eval_cfg,
        tracker=tracker,
        args=args,
    )
    write_failures_jsonl(args.failures_path, failures)

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    acc = (100.0 * passed / total) if total else 0.0
    print(
        f"\nDone: {passed}/{total} passed ({acc:.2f}%) | "
        f"live LLM calls={tracker.live_calls} | cache hits={tracker.cache_hits}"
    )
    print(f"Report written to {args.report_path}")
    print(f"Failures written to {args.failures_path} ({len(failures)} failures)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
