"""Pytest suite for rag.extract."""

from pathlib import Path
import re

import pytest

from rag.extract import DEFAULT_PDF_PATH, clean_page_text, extract_pages


def test_clean_page_text_rules() -> None:
    """Cleaning removes targeted noise while preserving line breaks and footnotes."""
    raw = "6 \nBANK\nBANKO\nBANK O\n6. Some text   with   spaces  \n1 Inserted with effect from September 18, 2026"
    cleaned, stats = clean_page_text(raw, page_num=6)

    assert stats["page_number_first_line"] == 1
    assert stats["watermark_line"] == 3
    assert cleaned == "6. Some text with spaces\n1 Inserted with effect from September 18, 2026"


def test_clean_page_text_page1_devanagari() -> None:
    """Page 1 garbled Devanagari masthead line is removed."""
    raw = "भारतीय रज़वर् बैंक \nRESERVE BANK OF INDIA\nTable of Contents"
    cleaned, stats = clean_page_text(raw, page_num=1)

    assert stats["devanagari_masthead"] == 1
    assert cleaned == "RESERVE BANK OF INDIA\nTable of Contents"


@pytest.mark.skipif(
    not DEFAULT_PDF_PATH.exists(),
    reason="kyc_directions_2025.pdf not present in data/circular/",
)
def test_extract_kyc_directions_pdf(tmp_path: Path) -> None:
    """Full PDF extraction produces 103 pages with expected structure and footnotes."""
    out_jsonl = tmp_path / "pages.jsonl"
    records, _ = extract_pages(DEFAULT_PDF_PATH, out_jsonl)

    assert len(records) == 103
    assert out_jsonl.exists()

    page_76 = next(r for r in records if r["page"] == 76)
    assert 0 < len(page_76["clean_text"].strip()) < 300

    for rec in records:
        non_blank = [line.strip() for line in rec["clean_text"].splitlines() if line.strip()]
        assert non_blank, f"Page {rec['page']} clean_text is empty"
        assert non_blank[0] != str(rec["page"]), (
            f"First non-blank line on page {rec['page']} is bare page number"
        )

    page_6 = next(r for r in records if r["page"] == 6)
    assert "September 18, 2026" in page_6["clean_text"]

