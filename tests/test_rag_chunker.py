"""Pytest suite for rag.chunker."""

from pathlib import Path

import pytest

from rag.chunker import DEFAULT_PAGES_PATH, build_chunks


@pytest.mark.skipif(
    not DEFAULT_PAGES_PATH.exists(),
    reason="data/circular/pages.jsonl not present",
)
def test_build_chunks_structure_and_sequence(tmp_path: Path) -> None:
    """Chunker validates 1..83 sequence, Para 5 terms, sub-clause lead-ins, and footnotes."""
    out_path = tmp_path / "chunks.jsonl"
    chunks, seq = build_chunks(DEFAULT_PAGES_PATH, out_path)

    assert seq == list(range(1, 84))
    assert out_path.exists()
    assert len(chunks) > 100

    by_path = {c.para_path: c for c in chunks}
    assert "Introduction" in by_path
    assert "42(1)" in by_path
    assert "42(3)(v)" in by_path
    assert "50(1)" in by_path
    assert "65(2)" in by_path

    # Sub-clause chunks must include parent lead-in.
    assert "Updation / Periodic Updation of KYC" in by_path["42(3)(v)"].text
    assert "Individuals:" in by_path["42(3)(v)"].text

    # Para 5 defined terms must populate defined_term metadata.
    para5_terms = [c for c in chunks if c.para_path.startswith("5(") and c.defined_term]
    assert len(para5_terms) >= 30

    # Footnote on page 6 must be preserved.
    assert any("September 18, 2026" in c.text for c in chunks if c.page_start <= 6 <= c.page_end)

    # Annexes must be tagged.
    assert any(c.annex == "Annex-I" for c in chunks)
    assert any(c.annex == "Annex-II" for c in chunks)

