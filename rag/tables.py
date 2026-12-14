"""Extract FPI tables on pp. 50-52 with pdfplumber and replace mangled chunks in chunks.jsonl."""

from dataclasses import asdict
import json
from pathlib import Path
import re
from typing import Any

import pdfplumber

from rag.chunker import Chunk, _make_chunk

DEFAULT_PDF_PATH = Path("data/circular/kyc_directions_2025.pdf")
DEFAULT_CHUNKS_PATH = Path("data/circular/chunks.jsonl")

FPI_CHAPTER = "Chapter VI – Customer Due Diligence (CDD) Procedure"
FPI_SECTION = "F.2 Simplified Due Diligence"

STAR_FOOTNOTE = (
    "* Not required while opening the bank account. However, FPIs concerned may submit "
    "an undertaking that upon demand by Regulators/Law Enforcement Agencies the "
    "relative document/s would be submitted to the bank."
)
AT_FOOTNOTE = (
    "@@ FPIs from certain jurisdictions where the practice of passing Board Resolution "
    "for the purpose of opening bank accounts etc. is not in vogue, may submit "
    "'Power of Attorney granted to Global Custodian/Local Custodian in lieu of Board Resolution'."
)


def _clean_cell(value: str | None) -> str:
    """Collapse internal line breaks and whitespace in a table cell."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _forward_fill_first_col(rows: list[list[str | None]]) -> list[list[str]]:
    """Clean all cells and forward-fill merged (None/empty) cells in column 0."""
    cleaned_rows: list[list[str]] = []
    last_col0 = ""
    for row in rows:
        cells = [_clean_cell(cell) for cell in row]
        if cells and cells[0]:
            last_col0 = cells[0]
        elif cells:
            cells[0] = last_col0
        cleaned_rows.append(cells)
    return cleaned_rows


def extract_fpi_table_chunks(
    pdf_path: Path | str = DEFAULT_PDF_PATH,
    start_index: int = 1,
) -> list[Chunk]:
    """Extract FPI KYC matrix (pp. 50-51) and FPI Category table (p. 52) into row chunks."""
    chunks: list[Chunk] = []
    idx = start_index

    with pdfplumber.open(pdf_path) as pdf:
        # Pages 50 and 51: FPI KYC document matrix
        for page_num in (50, 51):
            tables = pdf.pages[page_num - 1].extract_tables()
            if not tables:
                continue
            rows = _forward_fill_first_col(tables[0])
            data_rows = rows[2:] if page_num == 50 else rows
            for row in data_rows:
                if len(row) < 5:
                    continue
                group, doc_type, cat1, cat2, cat3 = row[:5]
                if not doc_type:
                    continue

                lines = [
                    "49. Simplified KYC norms for Foreign Portfolio Investors (FPIs): "
                    "(2) KYC documents for eligible FPIs under PIS:",
                    (
                        f"FPI Document Group: {group} | Document type: {doc_type} | "
                        f"Category I: {cat1} | Category II: {cat2} | Category III: {cat3}"
                    ),
                ]
                joined = " ".join(row)
                if "*" in joined:
                    lines.append(STAR_FOOTNOTE)
                if "@@" in joined:
                    lines.append(AT_FOOTNOTE)

                chunks.append(
                    _make_chunk(
                        index=idx,
                        para_path="49(2)-table",
                        chapter=FPI_CHAPTER,
                        section=FPI_SECTION,
                        page_start=page_num,
                        page_end=page_num,
                        annex=None,
                        defined_term=None,
                        text="\n".join(lines),
                    )
                )
                idx += 1

        # Page 52: FPI Category I/II/III eligible investors table
        tables_52 = pdf.pages[51].extract_tables()
        if tables_52:
            rows_52 = _forward_fill_first_col(tables_52[0])
            for row in rows_52[1:]:
                if len(row) < 2:
                    continue
                category, investors = row[0], row[1]
                if not category:
                    continue
                text = (
                    "49. Simplified KYC norms for Foreign Portfolio Investors (FPIs):\n"
                    f"FPI Category: {category} | Eligible Foreign Investors: {investors}\n"
                    f"{AT_FOOTNOTE}"
                )
                chunks.append(
                    _make_chunk(
                        index=idx,
                        para_path="49(2)-table",
                        chapter=FPI_CHAPTER,
                        section=FPI_SECTION,
                        page_start=52,
                        page_end=52,
                        annex=None,
                        defined_term=None,
                        text=text,
                    )
                )
                idx += 1

    return chunks


def replace_table_chunks(
    pdf_path: Path | str = DEFAULT_PDF_PATH,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> list[Chunk]:
    """Replace mangled 49(2) table chunks in ``chunks.jsonl`` with pdfplumber row chunks."""
    chunks_file = Path(chunks_path)
    existing: list[dict[str, Any]] = []
    with chunks_file.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                existing.append(json.loads(line))

    table_chunks = extract_fpi_table_chunks(pdf_path=pdf_path)

    merged: list[dict[str, Any]] = []
    inserted = False
    for rec in existing:
        if rec["para_path"] in ("49(2)", "49(2)-table"):
            if not inserted:
                merged.extend(asdict(tc) for tc in table_chunks)
                inserted = True
            continue
        merged.append(rec)

    if not inserted:
        merged.extend(asdict(tc) for tc in table_chunks)

    final_chunks: list[Chunk] = []
    with chunks_file.open("w", encoding="utf-8") as fh:
        for new_idx, rec in enumerate(merged, start=1):
            rec["id"] = f"chunk_{new_idx:04d}"
            chunk = Chunk(**rec)
            final_chunks.append(chunk)
            fh.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")

    return final_chunks


if __name__ == "__main__":
    updated = replace_table_chunks()
    table_only = [c for c in updated if c.para_path == "49(2)-table"]
    print(f"Total chunks after replacement: {len(updated)}")
    print(f"Table chunks inserted: {len(table_only)}\n")
    for i, chunk in enumerate(table_only, start=1):
        print(f"--- Table Chunk {i} (p. {chunk.page_start}) ---")
        print(chunk.text)
        print()

