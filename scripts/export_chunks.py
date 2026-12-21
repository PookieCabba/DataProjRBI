"""Export the RAG JSONL chunk store as plain-text Markdown files grouped by chapter.

Reads ``data/circular/chunks.jsonl`` (never the source PDF) and writes one
Markdown file per chapter under ``data/circular/chunks/<chapter>.md`` containing
each chunk's para path, page numbers, and text.
"""

from __future__ import annotations

import argparse
from collections import OrderedDict
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHUNKS_PATH = ROOT / "data" / "circular" / "chunks.jsonl"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "circular" / "chunks"

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def slugify_chapter(chapter: str) -> str:
    """Convert a chapter heading into a deterministic ASCII filename stem."""
    cleaned = chapter.strip().lower()
    slug = _NON_ALNUM_RE.sub("-", cleaned).strip("-")
    return slug or "uncategorized"


def format_para_label(para_path: str) -> str:
    """Return canonical display label for a chunk's para_path."""
    raw = para_path.strip()
    if raw and raw[0].isdigit():
        return f"Para {raw}"
    return raw


def format_pages(page_start: int | None, page_end: int | None) -> str:
    """Format start/end page numbers as ``p. N`` or ``pp. N-M``."""
    if page_start is not None and page_end is not None:
        if page_start == page_end:
            return f"p. {page_start}"
        return f"pp. {page_start}-{page_end}"
    if page_start is not None:
        return f"p. {page_start}"
    if page_end is not None:
        return f"p. {page_end}"
    return "unknown"


def load_chunks(chunks_path: Path) -> list[dict[str, Any]]:
    """Load chunk records from a JSONL chunk store."""
    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunk store not found: {chunks_path}")
    chunks: list[dict[str, Any]] = []
    with chunks_path.open("r", encoding="utf-8") as fh:
        for lineno, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON on line {lineno} of {chunks_path}: {exc}"
                ) from exc
            if not isinstance(record, dict):
                raise ValueError(
                    f"Expected JSON object on line {lineno} of {chunks_path}."
                )
            chunks.append(record)
    return chunks


def render_chapter_markdown(chapter: str, chunks: list[dict[str, Any]]) -> str:
    """Render all chunks belonging to a single chapter as plain Markdown."""
    starts = [c["page_start"] for c in chunks if c.get("page_start") is not None]
    ends = [c["page_end"] for c in chunks if c.get("page_end") is not None]
    chapter_pages = format_pages(
        min(starts) if starts else None,
        max(ends) if ends else None,
    )

    lines: list[str] = [
        f"# {chapter}",
        "",
        f"> Exported from RAG chunk store | Chunks: {len(chunks)} | Pages: {chapter_pages}",
        "",
    ]

    for chunk in chunks:
        raw_para = str(chunk.get("para_path", "")).strip()
        para_label = format_para_label(raw_para)
        pages_str = format_pages(chunk.get("page_start"), chunk.get("page_end"))
        chunk_id = str(chunk.get("id", "")).strip()
        section = str(chunk.get("section", "")).strip()
        text = str(chunk.get("text", "")).strip()

        lines.append("---")
        lines.append("")
        lines.append(f"## {para_label}")
        lines.append("")
        lines.append(f"- **Para path:** {para_label}")
        lines.append(f"- **Pages:** {pages_str}")
        if chunk_id:
            lines.append(f"- **Chunk ID:** {chunk_id}")
        if section:
            lines.append(f"- **Section:** {section}")
        lines.append("")
        lines.append(text)
        lines.append("")

    return "\n".join(lines)


def export_chunks(
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> list[Path]:
    """Export chunks from ``chunks_path`` to per-chapter Markdown files in ``output_dir``."""
    chunks = load_chunks(chunks_path)
    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    for chunk in chunks:
        chapter = str(chunk.get("chapter") or "Uncategorized").strip() or "Uncategorized"
        grouped.setdefault(chapter, []).append(chunk)

    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    seen_slugs: set[str] = set()

    for chapter, chapter_chunks in grouped.items():
        slug = slugify_chapter(chapter)
        if slug in seen_slugs:
            suffix = 2
            while f"{slug}-{suffix}" in seen_slugs:
                suffix += 1
            slug = f"{slug}-{suffix}"
        seen_slugs.add(slug)

        out_path = output_dir / f"{slug}.md"
        out_path.write_text(
            render_chapter_markdown(chapter, chapter_chunks),
            encoding="utf-8",
        )
        written.append(out_path)

    return written


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for exporting the RAG chunk store by chapter."""
    parser = argparse.ArgumentParser(
        description="Export RAG chunk store (chunks.jsonl) as per-chapter Markdown files."
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=DEFAULT_CHUNKS_PATH,
        help=f"Path to chunks.jsonl (default: {DEFAULT_CHUNKS_PATH})",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for chapter Markdown files (default: {DEFAULT_OUTPUT_DIR})",
    )
    args = parser.parse_args(argv)

    written = export_chunks(chunks_path=args.chunks, output_dir=args.out)
    print(f"Exported {len(written)} chapter files to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
