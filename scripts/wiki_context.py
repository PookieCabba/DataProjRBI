"""Inspect the exact wiki context and prompt chat/wiki_answerer.py would send to the LLM (zero LLM calls).

Usage:
    venv/bin/python scripts/wiki_context.py "question text" [--k 3]
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chat.context import estimate_tokens
from chat.wiki_answerer import (
    DEFAULT_WIKI_CACHE_DIR,
    DEFAULT_WIKI_DIR,
    DEFINITIONS_PAGE_PATH,
    DEFINITION_MIN_SCORE,
    DEFINITION_TOP_K,
    WIKI_CONTEXT_TOKEN_BUDGET,
    _build_wiki_user_prompt,
    _format_wiki_page_block,
    budget_wiki_pages,
    load_wiki_pages,
    select_definition_rows,
    select_wiki_pages,
)

DEFAULT_EMBED_MODEL = "BAAI/bge-small-en-v1.5"


def format_wiki_context_report(
    question: str,
    k: int = 3,
    wiki_dir: Path | str = DEFAULT_WIKI_DIR,
    cache_dir: Path | str = DEFAULT_WIKI_CACHE_DIR,
    embed_model: str = DEFAULT_EMBED_MODEL,
    token_budget: int = WIKI_CONTEXT_TOKEN_BUDGET,
) -> tuple[str, dict[str, Any]]:
    """Build a human-readable diagnostic report of wiki page selection, budgeting, and final prompt."""
    pages = load_wiki_pages(wiki_dir=wiki_dir)
    defs_page = next((p for p in pages if p["path"] == DEFINITIONS_PAGE_PATH), None)

    selected_defs = select_definition_rows(
        question=question,
        defs_page=defs_page,
        top_k=DEFINITION_TOP_K,
        min_score=DEFINITION_MIN_SCORE,
        embed_model=embed_model,
        cache_dir=cache_dir,
    )
    selected_pages = select_wiki_pages(
        question=question,
        pages=pages,
        k=k,
        embed_model=embed_model,
        cache_dir=cache_dir,
    )
    budgeted_pages = budget_wiki_pages(selected_pages, token_budget=token_budget)
    user_prompt = _build_wiki_user_prompt(question=question, pages=budgeted_pages)

    lines: list[str] = [
        f"Question: {question}",
        f"Top-k: {k} | Token budget: {token_budget} | Embed model: {embed_model}",
        "",
        "=== Selected Pages (with similarity scores) ===",
    ]
    if not selected_pages:
        lines.append("  (none)")
    else:
        for idx, page in enumerate(selected_pages, start=1):
            tag = " [protected]" if page.get("protected") else ""
            lines.append(
                f"  {idx}. {page['path']} ({page['title']}) — score={float(page.get('score') or 0.0):.4f}{tag}"
            )

    lines.extend(["", f"=== Selected Definition Rows (top {DEFINITION_TOP_K}, min_score={DEFINITION_MIN_SCORE}) ==="])
    if not selected_defs:
        lines.append("  (none)")
    else:
        for idx, row in enumerate(selected_defs, start=1):
            lines.append(
                f"  {idx}. {row['term']} {row['citation']} — score={float(row.get('score') or 0.0):.4f}"
            )

    lines.extend(["", "=== Per-Page Token Counts & Truncation ==="])
    before_blocks = [_format_wiki_page_block(p, str(p.get("body") or "")) for p in selected_pages]
    after_blocks = [_format_wiki_page_block(p, str(p.get("body") or "")) for p in budgeted_pages]
    total_before = estimate_tokens("\n\n---\n\n".join(before_blocks)) if before_blocks else 0
    total_after = estimate_tokens("\n\n---\n\n".join(after_blocks)) if after_blocks else 0

    truncations: list[dict[str, Any]] = []
    for orig, bud, b_blk, a_blk in zip(selected_pages, budgeted_pages, before_blocks, after_blocks):
        before_tok = estimate_tokens(b_blk)
        after_tok = estimate_tokens(a_blk)
        orig_body = str(orig.get("body") or "")
        bud_body = str(bud.get("body") or "")
        was_truncated = bud_body != orig_body
        if was_truncated:
            marker_pos = bud_body.find("... [truncated]")
            line_num = bud_body[:marker_pos].count("\n") + 1 if marker_pos >= 0 else 1
            kept_sources = "## Sources" in bud_body
            trunc_detail = (
                f"TRUNCATED at char {marker_pos} (line {line_num}, "
                f"kept_sources={'yes' if kept_sources else 'no'})"
            )
            truncations.append(
                {
                    "path": orig["path"],
                    "char_pos": marker_pos,
                    "line": line_num,
                    "kept_sources": kept_sources,
                }
            )
        else:
            trunc_detail = "intact"
        lines.append(
            f"  - {orig['path']}: before={before_tok} tok, after={after_tok} tok ({trunc_detail})"
        )

    lines.append(f"  Total context tokens: before={total_before}, after={total_after} (budget={token_budget})")
    lines.extend(["", "=== Final User Prompt ===", user_prompt])

    report = "\n".join(lines)
    meta = {
        "selected_pages": selected_pages,
        "selected_defs": selected_defs,
        "budgeted_pages": budgeted_pages,
        "total_before_tokens": total_before,
        "total_after_tokens": total_after,
        "truncations": truncations,
        "user_prompt": user_prompt,
    }
    return report, meta


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for inspecting wiki context without calling the LLM."""
    parser = argparse.ArgumentParser(
        description="Print the exact wiki context and prompt chat/wiki_answerer.py would send to the LLM."
    )
    parser.add_argument("question", help="Question text to inspect.")
    parser.add_argument(
        "--k",
        type=int,
        default=int(os.getenv("WIKI_TOP_K", "3") or "3"),
        help="Number of non-definition wiki pages to select (default: WIKI_TOP_K or 3).",
    )
    parser.add_argument(
        "--wiki",
        type=Path,
        default=DEFAULT_WIKI_DIR,
        help=f"Path to wiki directory (default: {DEFAULT_WIKI_DIR}).",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=DEFAULT_WIKI_CACHE_DIR,
        help=f"Path to wiki embedding cache directory (default: {DEFAULT_WIKI_CACHE_DIR}).",
    )
    parser.add_argument(
        "--budget",
        type=int,
        default=WIKI_CONTEXT_TOKEN_BUDGET,
        help=f"Context token budget (default: {WIKI_CONTEXT_TOKEN_BUDGET}).",
    )
    args = parser.parse_args(argv)

    embed_model = os.getenv("EMBED_MODEL", DEFAULT_EMBED_MODEL).strip() or DEFAULT_EMBED_MODEL
    report, _ = format_wiki_context_report(
        question=args.question,
        k=args.k,
        wiki_dir=args.wiki,
        cache_dir=args.cache,
        embed_model=embed_model,
        token_budget=args.budget,
    )
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
