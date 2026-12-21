"""Tests for scripts/export_chunks.py."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.export_chunks import (
    DEFAULT_CHUNKS_PATH,
    DEFAULT_OUTPUT_DIR,
    export_chunks,
    format_pages,
    format_para_label,
    main as export_main,
    slugify_chapter,
)


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text(
        "\n".join(json.dumps(r) for r in records) + "\n",
        encoding="utf-8",
    )


def test_slugify_and_format_helpers() -> None:
    assert slugify_chapter("Chapter I – Preliminary") == "chapter-i-preliminary"
    assert slugify_chapter("Annex-I") == "annex-i"
    assert slugify_chapter("  ") == "uncategorized"

    assert format_para_label("42(1)") == "Para 42(1)"
    assert format_para_label("Introduction") == "Introduction"
    assert format_para_label("Annex-I 5.1(i)") == "Annex-I 5.1(i)"

    assert format_pages(42, 42) == "p. 42"
    assert format_pages(42, 43) == "pp. 42-43"
    assert format_pages(5, None) == "p. 5"
    assert format_pages(None, None) == "unknown"


def test_export_chunks_groups_by_chapter_and_includes_fields(tmp_path: Path) -> None:
    chunks_path = tmp_path / "chunks.jsonl"
    out_dir = tmp_path / "out"
    _write_jsonl(
        chunks_path,
        [
            {
                "id": "chunk_0001",
                "para_path": "Introduction",
                "chapter": "Introduction",
                "section": "",
                "page_start": 3,
                "page_end": 3,
                "text": "Intro text.",
            },
            {
                "id": "chunk_0163",
                "para_path": "42(1)",
                "chapter": "Chapter VI – Customer Due Diligence (CDD) Procedure",
                "section": "E. On-going Due Diligence",
                "page_start": 42,
                "page_end": 42,
                "text": "Periodic updation every two years for high-risk.",
            },
            {
                "id": "chunk_0166",
                "para_path": "42(3)(ii)",
                "chapter": "Chapter VI – Customer Due Diligence (CDD) Procedure",
                "section": "E. On-going Due Diligence",
                "page_start": 42,
                "page_end": 43,
                "text": "Change in address self-declaration.",
            },
        ],
    )

    written = export_chunks(chunks_path=chunks_path, output_dir=out_dir)
    assert len(written) == 2
    names = [p.name for p in written]
    assert names == [
        "introduction.md",
        "chapter-vi-customer-due-diligence-cdd-procedure.md",
    ]

    ch6 = (out_dir / "chapter-vi-customer-due-diligence-cdd-procedure.md").read_text(
        encoding="utf-8"
    )
    assert "# Chapter VI – Customer Due Diligence (CDD) Procedure" in ch6
    assert "Chunks: 2 | Pages: pp. 42-43" in ch6
    assert "## Para 42(1)" in ch6
    assert "- **Para path:** Para 42(1)" in ch6
    assert "- **Pages:** p. 42" in ch6
    assert "Periodic updation every two years for high-risk." in ch6
    assert "## Para 42(3)(ii)" in ch6
    assert "- **Pages:** pp. 42-43" in ch6
    assert "Change in address self-declaration." in ch6


def test_export_chunks_reads_jsonl_only_never_pdf(tmp_path: Path) -> None:
    """Export works when only chunks.jsonl exists (no PDF present)."""
    chunks_path = tmp_path / "chunks.jsonl"
    out_dir = tmp_path / "chunks_md"
    _write_jsonl(
        chunks_path,
        [
            {
                "id": "chunk_0002",
                "para_path": "1",
                "chapter": "Chapter I – Preliminary",
                "section": "A. Short Title",
                "page_start": 4,
                "page_end": 4,
                "text": "Short title text.",
            }
        ],
    )
    rc = export_main(["--chunks", str(chunks_path), "--out", str(out_dir)])
    assert rc == 0
    assert (out_dir / "chapter-i-preliminary.md").is_file()


def test_export_chunks_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        export_chunks(tmp_path / "nonexistent.jsonl", tmp_path / "out")


def test_repo_exported_chapter_files_match_chunk_store() -> None:
    """Verify the real exported data/circular/chunks/*.md files exist and contain Para 42(1)."""
    assert DEFAULT_CHUNKS_PATH.is_file()
    assert DEFAULT_OUTPUT_DIR.is_dir()
    exported = sorted(DEFAULT_OUTPUT_DIR.glob("*.md"))
    assert len(exported) == 14
    ch6 = DEFAULT_OUTPUT_DIR / "chapter-vi-customer-due-diligence-cdd-procedure.md"
    assert ch6.is_file()
    content = ch6.read_text(encoding="utf-8")
    assert "## Para 42(1)" in content
    assert "- **Pages:** p. 42" in content
