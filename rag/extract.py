"""Extract and conservatively clean page text from the RBI KYC Directions PDF."""

import json
from pathlib import Path
import re
from typing import Any

import pymupdf

DEFAULT_PDF_PATH = Path("data/circular/kyc_directions_2025.pdf")
DEFAULT_OUTPUT_PATH = Path("data/circular/pages.jsonl")

WATERMARK_LINES: frozenset[str] = frozenset({"BANK", "BANKO", "BANK O"})
_DEVANAGARI_OR_GARBLED_RE = re.compile(r"[\u0900-\u097F\ufffd]")


def clean_page_text(raw_text: str, page_num: int) -> tuple[str, dict[str, int]]:
    """Apply conservative whole-line cleaning rules while keeping line breaks and footnotes."""
    stats = {
        "page_number_first_line": 0,
        "watermark_line": 0,
        "devanagari_masthead": 0,
    }
    raw_lines = raw_text.splitlines()
    while raw_lines and not raw_lines[0].strip():
        raw_lines.pop(0)

    kept_lines: list[str] = []

    for idx, raw_line in enumerate(raw_lines):
        normalized = re.sub(r"[ \t]+", " ", raw_line).strip()

        if idx == 0 and normalized == str(page_num):
            stats["page_number_first_line"] += 1
            continue

        if normalized in WATERMARK_LINES:
            stats["watermark_line"] += 1
            continue

        if page_num == 1 and _DEVANAGARI_OR_GARBLED_RE.search(normalized):
            stats["devanagari_masthead"] += 1
            continue

        kept_lines.append(re.sub(r"[ \t]+", " ", raw_line).rstrip())

    cleaned = "\n".join(kept_lines)
    cleaned = re.sub(r"\n{4,}", "\n\n", cleaned)
    return cleaned, stats


def extract_pages(
    pdf_path: Path | str = DEFAULT_PDF_PATH,
    output_path: Path | str = DEFAULT_OUTPUT_PATH,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Extract all pages from ``pdf_path`` and write JSONL to ``output_path``."""
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        raise FileNotFoundError(f"Circular PDF not found: {pdf_file}")

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    total_stats = {
        "page_number_first_line": 0,
        "watermark_line": 0,
        "devanagari_masthead": 0,
    }
    records: list[dict[str, Any]] = []

    with pymupdf.open(pdf_file) as doc:
        for page_index in range(len(doc)):
            page_num = page_index + 1
            raw_text = doc[page_index].get_text("text")
            clean_text, page_stats = clean_page_text(raw_text, page_num=page_num)
            for key, count in page_stats.items():
                total_stats[key] += count

            records.append(
                {
                    "page": page_num,
                    "raw_text": raw_text,
                    "clean_text": clean_text,
                }
            )

    with out_file.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    return records, total_stats


if __name__ == "__main__":
    extracted, removed_stats = extract_pages()
    print(f"Extracted {len(extracted)} pages to {DEFAULT_OUTPUT_PATH}")
    print("Lines removed per rule:")
    for rule, count in removed_stats.items():
        print(f"  - {rule}: {count}")

    for target_page in (6, 24):
        match = next((r for r in extracted if r["page"] == target_page), None)
        if match:
            print(f"\n--- Clean text of page {target_page} ---")
            print(match["clean_text"])

