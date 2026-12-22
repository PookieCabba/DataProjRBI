"""Offline wiki page-selection check (no LLM calls): do the picked pages contain the expected paras?"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chat.wiki_answerer import load_wiki_pages, select_wiki_pages  # noqa: E402
from config import load_config  # noqa: E402
from eval.run_rules_compare import (  # noqa: E402
    load_chunk_para_paths,
    normalize_expected_paras,
    para_prefix_matches,
)

DEFAULT_QUESTIONS = ROOT / "eval" / "rag_questions.json"
DEFAULT_WIKI_DIR = ROOT / "wiki"
DEFAULT_CACHE_DIR = ROOT / "data" / "wiki_index_cache"
_PARA_RE = re.compile(r"Para\s+(\d+[0-9A-Za-z()]*)")


def paras_in_pages(pages: list[dict[str, Any]]) -> set[str]:
    """Return every Para path mentioned in the selected pages' sources and bodies."""
    found: set[str] = set()
    for page in pages:
        text = "\n".join([str(page.get("body") or "")] + [str(s) for s in page.get("sources") or []])
        found.update(m.group(1) for m in _PARA_RE.finditer(text))
    return found


def retrieval_recall(expected: list[str], available: set[str]) -> float:
    """Share of expected paras that some selected page mentions (either one nested under the other)."""
    if not expected:
        return 1.0
    hits = sum(
        1
        for exp in expected
        if any(para_prefix_matches(exp, got) or para_prefix_matches(got, exp) for got in available)
    )
    return hits / len(expected)


def run_check(include_headings: bool, k: int, questions_path: Path) -> tuple[float, list[dict[str, Any]]]:
    """Return (average retrieval recall, per-question rows) for one embedding mode."""
    cfg = load_config()
    pages = load_wiki_pages(DEFAULT_WIKI_DIR)
    valid_chunks = load_chunk_para_paths()
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for q in questions:
        if not q.get("answerable", True):
            continue
        expected = normalize_expected_paras(list(q.get("expected_paras") or []), valid_chunks)
        selected = select_wiki_pages(
            q["question"],
            pages=pages,
            k=k,
            embed_model=cfg.embed_model,
            cache_dir=DEFAULT_CACHE_DIR,
            include_headings=include_headings,
        )
        recall = retrieval_recall(expected, paras_in_pages(selected))
        rows.append(
            {
                "id": q["id"],
                "recall": recall,
                "expected": expected,
                "pages": [p["path"] for p in selected],
            }
        )
    avg = sum(r["recall"] for r in rows) / len(rows) if rows else 0.0
    return avg, rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    args = parser.parse_args(argv)

    base_avg, base_rows = run_check(False, args.k, args.questions)
    head_avg, head_rows = run_check(True, args.k, args.questions)

    print(f"Answerable questions: {len(base_rows)} | k={args.k}")
    print(f"Retrieval recall, title+summary:          {base_avg:.1%}")
    print(f"Retrieval recall, title+summary+headings: {head_avg:.1%}")
    print("\nQuestions where the two modes differ:")
    changed = 0
    for b, h in zip(base_rows, head_rows):
        if abs(b["recall"] - h["recall"]) > 1e-9:
            changed += 1
            print(f"  Q{b['id']}: {b['recall']:.2f} -> {h['recall']:.2f} | expected {', '.join(b['expected'])}")
    if not changed:
        print("  (none)")
    print("\nQuestions with retrieval recall 0 in BOTH modes:")
    zeros = [b for b, h in zip(base_rows, head_rows) if b["recall"] == 0 and h["recall"] == 0]
    for b in zeros:
        print(f"  Q{b['id']}: expected {', '.join(b['expected'])} | picked {', '.join(b['pages'])}")
    if not zeros:
        print("  (none)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
