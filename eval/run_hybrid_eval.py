"""Evaluate the hybrid ('both' route) pipeline against eval/hybrid_questions.json.

Usage (do NOT run without API key / cache):
    venv/bin/python eval/run_hybrid_eval.py --limit 2
    venv/bin/python eval/run_hybrid_eval.py --llm-cache eval/bank/llm_cache.sqlite
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any

# Ensure project root is importable when invoked as `python eval/run_hybrid_eval.py`.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chat.hybrid import HybridResult, run_hybrid
from config import Config, load_config
from eval.run_bank_eval import (
    DiskLLMCache,
    LLMTracker,
    compare_sql_results,
    patch_llm_generate,
)

DEFAULT_HYBRID_QUESTIONS_PATH = ROOT / "eval" / "hybrid_questions.json"

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?")
_DATA_SECTION_RE = re.compile(
    r"\*\*Customer Data Result:\*\*\s*(.*?)(?:\n\n\*\*|$)",
    re.DOTALL | re.IGNORECASE,
)


def load_hybrid_questions(path: Path = DEFAULT_HYBRID_QUESTIONS_PATH) -> list[dict[str, Any]]:
    """Load the hybrid evaluation questions JSON list."""
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON list in {path}, got {type(data).__name__}")
    return data


def estimate_llm_calls(items: list[dict[str, Any]]) -> tuple[int, int]:
    """Return ``(min_calls, max_typical_calls)`` for running ``items`` through ``run_hybrid``.

    Each question uses 1 rule-extraction LLM call; questions with ``gold_sql`` also run
    the data path (typically 3 calls: SQL generation, explanation, chart suggestion).
    """
    sql_qs = sum(1 for item in items if item.get("gold_sql"))
    no_sql_qs = len(items) - sql_qs
    typical = sql_qs * 4 + no_sql_qs * 1
    worst = sql_qs * 6 + no_sql_qs * 1
    return typical, worst


def format_hybrid_call_estimate(items: list[dict[str, Any]]) -> str:
    """Format a human-readable pre-run LLM call estimate."""
    sql_qs = sum(1 for item in items if item.get("gold_sql"))
    no_sql_qs = len(items) - sql_qs
    typical, worst = estimate_llm_calls(items)
    return (
        f"Estimated LLM calls before running {len(items)} hybrid question(s): "
        f"~{typical} typical (up to {worst} with SQL retries) "
        f"[{sql_qs} SQL-backed x 4 calls + {no_sql_qs} non-SQL x 1 call]"
    )


def _para_matches(expected_para: str, actual_para: str) -> bool:
    """Return True if ``actual_para`` matches ``expected_para`` (exact or parent/child prefix)."""
    exp = expected_para.strip().lower()
    act = actual_para.strip().lower()
    if not exp or not act:
        return False
    return act == exp or act.startswith(f"{exp}(") or act.startswith(f"{exp}-") or exp.startswith(f"{act}(")


def _check_expected_citation(res: HybridResult, expected_para: str | None) -> tuple[bool, str]:
    """Check whether ``expected_para`` is cited in ``res.citations`` or ``res.rules``."""
    if not expected_para:
        return True, "not required"
    cited_paras = [
        str(c.get("para_path", "")).strip()
        for c in (res.citations or [])
        if str(c.get("para_path", "")).strip()
    ]
    rule_paras = [
        str(r.get("para_path", "")).strip()
        for r in (res.rules or [])
        if str(r.get("para_path", "")).strip()
    ]
    all_paras = cited_paras + [p for p in rule_paras if p not in cited_paras]
    if any(_para_matches(expected_para, p) for p in all_paras):
        return True, f"cited {expected_para}"
    return False, f"expected Para {expected_para} not in cited={all_paras}"


def _has_invented_numbers_in_data_section(answer: str, question: str) -> list[str]:
    """Return any numeric tokens in the Customer Data Result section not present in the question."""
    match = _DATA_SECTION_RE.search(answer or "")
    if not match:
        return []
    data_text = match.group(1)
    question_nums = set(_NUMBER_RE.findall(question))
    found = _NUMBER_RE.findall(data_text)
    return [num for num in found if num not in question_nums]


def evaluate_hybrid_question(
    item: dict[str, Any],
    res: HybridResult,
    con: sqlite3.Connection,
) -> dict[str, Any]:
    """Score a single ``HybridResult`` against its gold spec."""
    qid = str(item["id"])
    gold_sql: str | None = item.get("gold_sql")
    expected_para: str | None = item.get("expected_para")
    expect_assumptions = bool(item.get("expect_assumptions", True))
    expect_missing_data = bool(item.get("expect_missing_data", False))
    expect_no_invented = bool(item.get("expect_no_invented_numbers", False))

    reasons: list[str] = []

    # 1. Data result check (reusing run_bank_eval.compare_sql_results for SQL-backed questions).
    if gold_sql:
        if not res.sql or res.error:
            data_ok = False
            data_detail = f"missing/failed SQL (error={res.error!r})"
        else:
            data_ok, data_detail = compare_sql_results(
                con=con,
                gold_sql=gold_sql,
                sys_sql=res.sql,
                sys_df=res.dataframe,
                answer_columns=item.get("answer_columns"),
            )
    else:
        invented = (
            _has_invented_numbers_in_data_section(res.answer, str(item.get("question", "")))
            if expect_no_invented
            else []
        )
        ran_unexpected_rows = bool(res.sql and not res.error and not res.dataframe.empty)
        if ran_unexpected_rows:
            data_ok = False
            data_detail = f"unexpected non-empty SQL result ({len(res.dataframe)} rows)"
        elif invented:
            data_ok = False
            data_detail = f"invented numbers in Customer Data Result: {invented}"
        else:
            data_ok = True
            data_detail = "no fabricated data result"
    if not data_ok:
        reasons.append(f"data: {data_detail}")

    # 2. Expected paragraph citation check.
    citation_ok, citation_detail = _check_expected_citation(res, expected_para)
    if not citation_ok:
        reasons.append(f"citation: {citation_detail}")

    # 3. Assumptions non-empty check.
    if expect_assumptions:
        assumptions_ok = bool(res.assumptions)
        assumptions_detail = (
            f"{len(res.assumptions)} assumption(s)" if assumptions_ok else "assumptions empty"
        )
    else:
        assumptions_ok = True
        assumptions_detail = "not required"
    if not assumptions_ok:
        reasons.append(f"assumptions: {assumptions_detail}")

    # 4. Missing data check (required for Q5 and Q6).
    if expect_missing_data:
        missing_data_ok = bool(res.missing_data)
        missing_data_detail = (
            f"{len(res.missing_data)} missing_data item(s)"
            if missing_data_ok
            else "missing_data empty"
        )
    else:
        missing_data_ok = True
        missing_data_detail = "not required"
    if not missing_data_ok:
        reasons.append(f"missing_data: {missing_data_detail}")

    passed = data_ok and citation_ok and assumptions_ok and missing_data_ok
    return {
        "id": qid,
        "question": item["question"],
        "passed": passed,
        "coverage": res.coverage,
        "data_ok": data_ok,
        "data_detail": data_detail,
        "citation_ok": citation_ok,
        "citation_detail": citation_detail,
        "assumptions_ok": assumptions_ok,
        "assumptions_detail": assumptions_detail,
        "missing_data_ok": missing_data_ok,
        "missing_data_detail": missing_data_detail,
        "reasons": reasons,
        "sql": res.sql,
        "citations": res.citations,
        "assumptions": res.assumptions,
        "missing_data": res.missing_data,
    }


def evaluate_hybrid_bank(
    items: list[dict[str, Any]],
    *,
    db_path: Path,
    config: Config | None = None,
    llm_cache_path: Path | None = None,
) -> tuple[list[dict[str, Any]], LLMTracker]:
    """Run ``run_hybrid`` over ``items`` and score each result against ``db_path``."""
    cfg = config or load_config()
    cache = DiskLLMCache(llm_cache_path) if llm_cache_path is not None else None
    tracker = LLMTracker(budget=None, cache=cache, cache_only=False)
    results: list[dict[str, Any]] = []

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        with patch_llm_generate(tracker):
            for item in items:
                res = run_hybrid(
                    standalone_question=str(item["question"]),
                    sub_questions=item.get("sub_questions"),
                    config=cfg,
                )
                scored = evaluate_hybrid_question(item, res, con)
                results.append(scored)
    finally:
        con.close()
        if cache is not None:
            cache.close()

    return results, tracker


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate the hybrid ('both' route) pipeline against eval/hybrid_questions.json."
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_HYBRID_QUESTIONS_PATH,
        help="Path to hybrid_questions.json",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite DB path (defaults to config.db_path)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Run only the first N hybrid questions",
    )
    parser.add_argument(
        "--llm-cache",
        type=Path,
        default=None,
        help="Optional SQLite disk cache path for LLM responses",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = load_config()
    db_path = args.db or Path(cfg.db_path)
    if not db_path.is_absolute():
        db_path = ROOT / db_path

    items = load_hybrid_questions(args.questions)
    if args.limit is not None:
        if args.limit <= 0:
            raise ValueError("--limit must be a positive integer")
        items = items[: args.limit]

    print(format_hybrid_call_estimate(items))
    results, tracker = evaluate_hybrid_bank(
        items,
        db_path=db_path,
        config=cfg,
        llm_cache_path=args.llm_cache,
    )

    passed_count = 0
    for rec in results:
        status = "PASS" if rec["passed"] else "FAIL"
        if rec["passed"]:
            passed_count += 1
        detail = "" if rec["passed"] else f" | {'; '.join(rec['reasons'])}"
        print(
            f"[{status}] {rec['id']} (coverage={rec['coverage']}) "
            f"data={rec['data_ok']} cite={rec['citation_ok']} "
            f"assump={rec['assumptions_ok']} missing={rec['missing_data_ok']}{detail}"
        )

    print(
        f"\nSummary: {passed_count}/{len(results)} passed | "
        f"LLM calls: {tracker.live_calls} live, {tracker.cache_hits} cache hits"
    )
    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

