"""Tests for scripts/wiki_lint.py."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.wiki_lint import (
    DEFAULT_CHUNKS_PATH,
    DEFAULT_WIKI_DIR,
    lint_wiki,
    main as lint_main,
)


def _make_sample_wiki(tmp_path: Path) -> tuple[Path, Path]:
    """Create a minimal valid wiki directory and chunk store under tmp_path."""
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "id": "chunk_0163",
            "para_path": "42(1)",
            "chapter": "Chapter VI – Customer Due Diligence (CDD) Procedure",
            "section": "E. On-going Due Diligence",
            "page_start": 42,
            "page_end": 42,
            "text": "Periodic updation text.",
        },
        {
            "id": "chunk_0164",
            "para_path": "42(2)",
            "chapter": "Chapter VI – Customer Due Diligence (CDD) Procedure",
            "section": "E. On-going Due Diligence",
            "page_start": 42,
            "page_end": 42,
            "text": "Low-risk customer grace period.",
        },
    ]
    chunks_path.write_text(
        "\n".join(json.dumps(c) for c in chunks) + "\n",
        encoding="utf-8",
    )

    wiki_dir = tmp_path / "wiki"
    (wiki_dir / "topics").mkdir(parents=True)
    (wiki_dir / "data").mkdir(parents=True)
    (wiki_dir / "answers").mkdir(parents=True)

    (wiki_dir / "AGENTS.md").write_text("# Schema\n", encoding="utf-8")
    (wiki_dir / "log.md").write_text(
        "# Log\n\n## [2026-12-21] ingest | Periodic KYC\n",
        encoding="utf-8",
    )
    (wiki_dir / "index.md").write_text(
        "# Wiki Index\n\n"
        "- [Periodic KYC](topics/periodic-kyc.md) — Summary line (1 source)\n",
        encoding="utf-8",
    )
    (wiki_dir / "topics" / "periodic-kyc.md").write_text(
        "---\n"
        "title: Periodic KYC\n"
        "type: topic\n"
        "summary: Periodic updation rules.\n"
        "sources:\n"
        "  - Para 42(1)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "# Periodic KYC\n\n"
        "Banks must update high-risk KYC every two years [Para 42(1), p. 42].\n",
        encoding="utf-8",
    )
    return wiki_dir, chunks_path


def test_real_wiki_passes_lint() -> None:
    errors = lint_wiki(wiki_dir=DEFAULT_WIKI_DIR, chunks_path=DEFAULT_CHUNKS_PATH)
    assert errors == []
    assert lint_main(["--wiki", str(DEFAULT_WIKI_DIR), "--chunks", str(DEFAULT_CHUNKS_PATH)]) == 0


def test_valid_synthetic_wiki_passes(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    assert lint_wiki(wiki_dir, chunks_path) == []
    assert lint_main(["--wiki", str(wiki_dir), "--chunks", str(chunks_path)]) == 0


def test_missing_frontmatter_fails(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    (wiki_dir / "topics" / "periodic-kyc.md").write_text(
        "# No Frontmatter\n\nSome fact [Para 42(1), p. 42].\n",
        encoding="utf-8",
    )
    errors = lint_wiki(wiki_dir, chunks_path)
    assert any("missing YAML frontmatter" in e for e in errors)
    assert lint_main(["--wiki", str(wiki_dir), "--chunks", str(chunks_path)]) == 1


def test_invalid_frontmatter_fields_fail(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    (wiki_dir / "topics" / "periodic-kyc.md").write_text(
        "---\n"
        "title: Periodic KYC\n"
        "type: invalid-type\n"
        "summary: |\n"
        "  line one\n"
        "  line two\n"
        "sources: []\n"
        "related: []\n"
        "updated: not-a-date\n"
        "---\n\n"
        "Body [Para 42(1), p. 42].\n",
        encoding="utf-8",
    )
    errors = lint_wiki(wiki_dir, chunks_path)
    assert any("frontmatter 'type'" in e for e in errors)
    assert any("single line" in e for e in errors)
    assert any("frontmatter 'sources'" in e for e in errors)
    assert any("frontmatter 'updated'" in e for e in errors)


def test_broken_body_and_related_links_fail(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    (wiki_dir / "topics" / "periodic-kyc.md").write_text(
        "---\n"
        "title: Periodic KYC\n"
        "type: topic\n"
        "summary: Periodic updation rules.\n"
        "sources:\n"
        "  - Para 42(1)\n"
        "related:\n"
        "  - topics/does-not-exist.md\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "See [missing](../data/nope.md) [Para 42(1), p. 42].\n",
        encoding="utf-8",
    )
    errors = lint_wiki(wiki_dir, chunks_path)
    assert any("broken related link" in e for e in errors)
    assert any("broken link target '../data/nope.md'" in e for e in errors)


def test_unknown_para_citation_in_body_and_sources_fails(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    (wiki_dir / "topics" / "periodic-kyc.md").write_text(
        "---\n"
        "title: Periodic KYC\n"
        "type: topic\n"
        "summary: Periodic updation rules.\n"
        "sources:\n"
        "  - Para 999(1)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "Invented rule [Para 888(2), p. 99].\n",
        encoding="utf-8",
    )
    errors = lint_wiki(wiki_dir, chunks_path)
    assert any("frontmatter source 'Para 999(1)'" in e for e in errors)
    assert any("cited Para path 'Para 888(2)'" in e for e in errors)


def test_orphan_and_unindexed_page_fails(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    (wiki_dir / "topics" / "orphan.md").write_text(
        "---\n"
        "title: Orphan Page\n"
        "type: topic\n"
        "summary: Not listed in index.\n"
        "sources:\n"
        "  - Para 42(2)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "Fact [Para 42(2), p. 42].\n",
        encoding="utf-8",
    )
    errors = lint_wiki(wiki_dir, chunks_path)
    assert any("index.md: missing listing for page 'topics/orphan.md'" in e for e in errors)
    assert any("topics/orphan.md: orphan page" in e for e in errors)


def test_index_extra_and_duplicate_entries_fail(tmp_path: Path) -> None:
    wiki_dir, chunks_path = _make_sample_wiki(tmp_path)
    (wiki_dir / "index.md").write_text(
        "# Wiki Index\n\n"
        "- [Periodic KYC](topics/periodic-kyc.md)\n"
        "- [Periodic KYC again](topics/periodic-kyc.md)\n"
        "- [Ghost Page](topics/ghost.md)\n",
        encoding="utf-8",
    )
    errors = lint_wiki(wiki_dir, chunks_path)
    assert any("duplicate listing for 'topics/periodic-kyc.md'" in e for e in errors)
    assert any("broken link target 'topics/ghost.md'" in e for e in errors)
