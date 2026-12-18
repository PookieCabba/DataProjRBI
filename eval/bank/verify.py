"""Verify eval/bank/questions.jsonl and eval/bank/conversations.jsonl against the DB.

Usage:
    venv/bin/python eval/bank/verify.py
    venv/bin/python eval/bank/verify.py --sample 5
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import re
import sqlite3
import sys
from typing import Any

import pandas as pd

# Ensure project root is importable when invoked as `python eval/bank/verify.py`.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chat.orchestrator import _apply_transform_ops
from config import load_config
from pipeline.validator import validate_sql

DEFAULT_QUESTIONS_PATH = ROOT / "eval" / "bank" / "questions.jsonl"
DEFAULT_CONVERSATIONS_PATH = ROOT / "eval" / "bank" / "conversations.jsonl"

REQUIRED_Q_FIELDS = {
    "id",
    "question",
    "category",
    "difficulty",
    "gold_sql",
    "answerable",
    "answer_columns",
    "notes",
    "split",
}
VALID_DIFFICULTIES = {"easy", "medium", "hard"}
VALID_SPLITS = {"train", "dev", "test"}
VALID_FOLLOWUP_TYPES = {"refine_sql", "transform_result", "explain_result"}


def _norm_question(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
    return records


def _get_allowed_tables(con: sqlite3.Connection) -> set[str]:
    rows = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {r[0].lower() for r in rows}


def _exec_sql(con: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, con)


def verify_questions(
    questions: list[dict[str, Any]],
    con: sqlite3.Connection,
    allowed_tables: set[str],
) -> tuple[list[str], list[str], list[str], dict[str, pd.DataFrame]]:
    """Return (errors, empty_results, duplicates, executed_dfs)."""
    errors: list[str] = []
    empty_results: list[str] = []
    duplicates: list[str] = []
    executed_dfs: dict[str, pd.DataFrame] = {}

    seen_ids: set[str] = set()
    seen_questions: dict[str, str] = {}

    for idx, rec in enumerate(questions, start=1):
        qid = str(rec.get("id", f"row_{idx}"))
        missing = REQUIRED_Q_FIELDS - set(rec.keys())
        if missing:
            errors.append(f"{qid}: missing fields {sorted(missing)}")
            continue

        if qid in seen_ids:
            duplicates.append(f"Duplicate question ID: {qid}")
        seen_ids.add(qid)

        norm_q = _norm_question(str(rec["question"]))
        if norm_q in seen_questions:
            duplicates.append(
                f"Duplicate question text: {qid} duplicates {seen_questions[norm_q]} ({rec['question']!r})"
            )
        else:
            seen_questions[norm_q] = qid

        if rec["difficulty"] not in VALID_DIFFICULTIES:
            errors.append(f"{qid}: invalid difficulty {rec['difficulty']!r}")
        if rec["split"] not in VALID_SPLITS:
            errors.append(f"{qid}: invalid split {rec['split']!r}")
        if not isinstance(rec["answerable"], bool):
            errors.append(f"{qid}: answerable must be bool, got {type(rec['answerable']).__name__}")
            continue

        if rec["answerable"]:
            sql = rec["gold_sql"]
            if not isinstance(sql, str) or not sql.strip():
                errors.append(f"{qid}: answerable=True but gold_sql is empty/null")
                continue
            is_valid, val_err = validate_sql(sql, allowed_tables=allowed_tables)
            if not is_valid:
                errors.append(f"{qid}: validator rejected SQL: {val_err} | SQL={sql}")
                continue
            try:
                df = _exec_sql(con, sql)
                executed_dfs[qid] = df
                if df.empty:
                    empty_results.append(f"{qid} [{rec['category']}]: 0 rows returned | Q={rec['question']!r}")
                ans_cols = rec.get("answer_columns")
                if not isinstance(ans_cols, list) or not ans_cols:
                    errors.append(f"{qid}: answerable=True requires non-empty list answer_columns")
                else:
                    missing_cols = [c for c in ans_cols if c not in df.columns]
                    if missing_cols:
                        errors.append(f"{qid}: answer_columns {missing_cols} not in gold columns {list(df.columns)}")
                alts = rec.get("gold_sql_alternatives")
                if alts is not None:
                    if not isinstance(alts, list) or not all(isinstance(a, str) and a.strip() for a in alts):
                        errors.append(f"{qid}: gold_sql_alternatives must be a list of non-empty SQL strings")
                    else:
                        for alt_idx, alt_sql in enumerate(alts, start=1):
                            alt_valid, alt_err = validate_sql(alt_sql, allowed_tables=allowed_tables)
                            if not alt_valid:
                                errors.append(f"{qid}.alt{alt_idx}: validator rejected SQL: {alt_err} | SQL={alt_sql}")
                                continue
                            try:
                                alt_df = _exec_sql(con, alt_sql)
                                if alt_df.empty:
                                    empty_results.append(f"{qid}.alt{alt_idx} [{rec['category']}]: 0 rows returned")
                            except Exception as exc:
                                errors.append(f"{qid}.alt{alt_idx}: SQL execution error: {exc} | SQL={alt_sql}")
            except Exception as exc:
                errors.append(f"{qid}: SQL execution error: {exc} | SQL={sql}")
        else:
            if rec["gold_sql"] is not None:
                errors.append(f"{qid}: answerable=False must have gold_sql=null")
            if not isinstance(rec["notes"], str) or not rec["notes"].strip():
                errors.append(f"{qid}: unanswerable question missing notes naming closest column")

    return errors, empty_results, duplicates, executed_dfs


def verify_conversations(
    conversations: list[dict[str, Any]],
    con: sqlite3.Connection,
    allowed_tables: set[str],
) -> tuple[list[str], list[str], list[str]]:
    """Return (errors, empty_results, duplicates)."""
    errors: list[str] = []
    empty_results: list[str] = []
    duplicates: list[str] = []

    seen_ids: set[str] = set()
    seen_seqs: dict[tuple[str, ...], str] = {}

    for idx, conv in enumerate(conversations, start=1):
        cid = str(conv.get("id", f"conv_{idx}"))
        if cid in seen_ids:
            duplicates.append(f"Duplicate conversation ID: {cid}")
        seen_ids.add(cid)

        if conv.get("split") not in VALID_SPLITS:
            errors.append(f"{cid}: invalid split {conv.get('split')!r}")

        turns = conv.get("turns")
        if not isinstance(turns, list) or len(turns) != 3:
            errors.append(f"{cid}: expected exactly 3 turns, got {len(turns) if isinstance(turns, list) else type(turns).__name__}")
            continue

        seq = tuple(_norm_question(str(t.get("question", ""))) for t in turns)
        if seq in seen_seqs:
            duplicates.append(f"Duplicate conversation sequence: {cid} duplicates {seen_seqs[seq]}")
        else:
            seen_seqs[seq] = cid

        last_df: pd.DataFrame | None = None
        for expected_turn_num, turn in enumerate(turns, start=1):
            tnum = turn.get("turn")
            ftype = turn.get("followup_type")
            sql = turn.get("gold_sql")
            op = turn.get("gold_result_op")
            label = f"{cid}.T{expected_turn_num}"

            if tnum != expected_turn_num:
                errors.append(f"{label}: expected turn={expected_turn_num}, got {tnum!r}")

            if expected_turn_num == 1:
                if ftype != "new_query":
                    errors.append(f"{label}: turn 1 must be 'new_query', got {ftype!r}")
            else:
                if ftype not in VALID_FOLLOWUP_TYPES:
                    errors.append(f"{label}: invalid followup_type {ftype!r}")

            if ftype in {"new_query", "refine_sql"}:
                if not isinstance(sql, str) or not sql.strip():
                    errors.append(f"{label}: {ftype} requires non-empty gold_sql")
                    last_df = None
                    continue
                if op is not None:
                    errors.append(f"{label}: {ftype} should have gold_result_op=null")
                is_valid, val_err = validate_sql(sql, allowed_tables=allowed_tables)
                if not is_valid:
                    errors.append(f"{label}: validator rejected SQL: {val_err} | SQL={sql}")
                    last_df = None
                    continue
                try:
                    df = _exec_sql(con, sql)
                    last_df = df
                    if df.empty:
                        empty_results.append(f"{label} [{ftype}]: 0 rows returned | Q={turn.get('question')!r}")
                    ans_cols = turn.get("answer_columns")
                    if not isinstance(ans_cols, list) or not ans_cols:
                        errors.append(f"{label}: {ftype} requires non-empty list answer_columns")
                    else:
                        missing_cols = [c for c in ans_cols if c not in df.columns]
                        if missing_cols:
                            errors.append(f"{label}: answer_columns {missing_cols} not in gold columns {list(df.columns)}")
                except Exception as exc:
                    errors.append(f"{label}: SQL execution error: {exc} | SQL={sql}")
                    last_df = None

            elif ftype == "transform_result":
                if sql is not None:
                    errors.append(f"{label}: transform_result should have gold_sql=null")
                if not isinstance(op, list) or not op:
                    errors.append(f"{label}: transform_result requires non-empty list gold_result_op")
                    continue
                if last_df is None:
                    errors.append(f"{label}: no prior DataFrame available for transform_result")
                    continue
                try:
                    new_df, _ = _apply_transform_ops(last_df, op, standalone=str(turn.get("question", "")))
                    last_df = new_df
                    if new_df.empty:
                        empty_results.append(f"{label} [transform_result]: 0 rows after transform | op={op}")
                    ans_cols = turn.get("answer_columns")
                    if not isinstance(ans_cols, list) or not ans_cols:
                        errors.append(f"{label}: transform_result requires non-empty list answer_columns")
                    else:
                        missing_cols = [c for c in ans_cols if c not in new_df.columns]
                        if missing_cols:
                            errors.append(f"{label}: answer_columns {missing_cols} not in transformed columns {list(new_df.columns)}")
                except Exception as exc:
                    errors.append(f"{label}: transform_result op failed: {exc} | op={op} | cols={list(last_df.columns)}")

            elif ftype == "explain_result":
                if sql is not None:
                    errors.append(f"{label}: explain_result should have gold_sql=null")
                if not isinstance(op, dict) or op.get("op") != "explain":
                    errors.append(f"{label}: explain_result requires gold_result_op={{'op': 'explain', ...}}")
                if last_df is None or last_df.empty:
                    errors.append(f"{label}: explain_result has no non-empty prior DataFrame to explain")

    return errors, empty_results, duplicates


def print_summary(
    questions: list[dict[str, Any]],
    conversations: list[dict[str, Any]],
) -> None:
    print("\n=== Single-Turn Questions: Counts by Category x Split ===")
    cat_splits: dict[str, Counter[str]] = defaultdict(Counter)
    split_totals: Counter[str] = Counter()
    for rec in questions:
        cat_splits[rec["category"]][rec["split"]] += 1
        split_totals[rec["split"]] += 1

    header = f"{'Category':<30} {'Train':>6} {'Dev':>6} {'Test':>6} {'Total':>6}"
    print(header)
    print("-" * len(header))
    for cat in sorted(cat_splits):
        c = cat_splits[cat]
        tot = c["train"] + c["dev"] + c["test"]
        print(f"{cat:<30} {c['train']:>6} {c['dev']:>6} {c['test']:>6} {tot:>6}")
    print("-" * len(header))
    total_q = sum(split_totals.values())
    print(
        f"{'TOTAL':<30} {split_totals['train']:>6} {split_totals['dev']:>6} "
        f"{split_totals['test']:>6} {total_q:>6}"
    )

    diff_counts = Counter(r["difficulty"] for r in questions)
    print(
        f"Difficulty: easy={diff_counts['easy']}, medium={diff_counts['medium']}, hard={diff_counts['hard']}"
    )

    print("\n=== Conversations (3-turn): Counts by Pattern x Split ===")
    pat_splits: dict[str, Counter[str]] = defaultdict(Counter)
    c_split_totals: Counter[str] = Counter()
    turn_type_counts: Counter[str] = Counter()
    for conv in conversations:
        pat = conv.get("pattern") or f"{conv['turns'][1]['followup_type']}->{conv['turns'][2]['followup_type']}"
        pat_splits[pat][conv["split"]] += 1
        c_split_totals[conv["split"]] += 1
        for t in conv["turns"]:
            turn_type_counts[t["followup_type"]] += 1

    c_header = f"{'Pattern (T2->T3)':<36} {'Train':>6} {'Dev':>6} {'Test':>6} {'Total':>6}"
    print(c_header)
    print("-" * len(c_header))
    for pat in sorted(pat_splits):
        c = pat_splits[pat]
        tot = c["train"] + c["dev"] + c["test"]
        print(f"{pat:<36} {c['train']:>6} {c['dev']:>6} {c['test']:>6} {tot:>6}")
    print("-" * len(c_header))
    total_c = sum(c_split_totals.values())
    print(
        f"{'TOTAL':<36} {c_split_totals['train']:>6} {c_split_totals['dev']:>6} "
        f"{c_split_totals['test']:>6} {total_c:>6}"
    )
    print(f"Turn types across {total_c * 3} turns: {dict(sorted(turn_type_counts.items()))}")


def print_samples(
    questions: list[dict[str, Any]],
    executed_dfs: dict[str, pd.DataFrame],
    n: int,
    seed: int | None,
) -> None:
    rng = random.Random(seed)
    k = min(n, len(questions))
    picked = rng.sample(questions, k)
    print(f"\n=== Random Sample ({k} rows from questions.jsonl) ===")
    for rec in picked:
        qid = rec["id"]
        print(
            f"\n[{qid}] category={rec['category']} | difficulty={rec['difficulty']} "
            f"| split={rec['split']} | answerable={rec['answerable']}"
        )
        print(f"  Q: {rec['question']}")
        print(f"  SQL: {rec['gold_sql']}")
        if qid in executed_dfs:
            df = executed_dfs[qid]
            preview = df.head(3).to_dict(orient="records")
            print(f"  Result: {len(df)} row(s) | preview={preview}")
        else:
            print(f"  Notes: {rec['notes']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify NL2SQL evaluation question bank.")
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--conversations", type=Path, default=DEFAULT_CONVERSATIONS_PATH)
    parser.add_argument("--db", type=Path, default=None, help="SQLite DB path (defaults to config.db_path)")
    parser.add_argument("--sample", type=int, default=0, help="Print N random rows from questions.jsonl")
    parser.add_argument("--seed", type=int, default=None, help="Optional random seed for --sample")
    args = parser.parse_args()

    cfg = load_config()
    db_path = args.db or Path(cfg.db_path)
    if not db_path.is_absolute():
        db_path = ROOT / db_path

    questions = _load_jsonl(args.questions)
    conversations = _load_jsonl(args.conversations)

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        allowed_tables = _get_allowed_tables(con)
        q_errors, q_empty, q_dups, executed_dfs = verify_questions(questions, con, allowed_tables)
        c_errors, c_empty, c_dups = verify_conversations(conversations, con, allowed_tables)
    finally:
        con.close()

    all_errors = q_errors + c_errors
    all_empty = q_empty + c_empty
    all_dups = q_dups + c_dups

    print(f"Verified {len(questions)} single-turn questions and {len(conversations)} conversations against {db_path}")
    print(f"Errors: {len(all_errors)} | Unintended empty results: {len(all_empty)} | Duplicates: {len(all_dups)}")

    if all_errors:
        print("\n--- ERRORS ---")
        for msg in all_errors:
            print("  ERROR:", msg)
    if all_empty:
        print("\n--- UNINTENDED EMPTY RESULTS ---")
        for msg in all_empty:
            print("  EMPTY:", msg)
    if all_dups:
        print("\n--- DUPLICATES ---")
        for msg in all_dups:
            print("  DUP:", msg)

    print_summary(questions, conversations)

    if args.sample > 0:
        print_samples(questions, executed_dfs, args.sample, args.seed)

    return 0 if not (all_errors or all_empty or all_dups) else 1


if __name__ == "__main__":
    raise SystemExit(main())
