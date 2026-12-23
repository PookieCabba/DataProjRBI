"""Generate llm/glossary.md from the table in wiki/data/bank-terms.md (the one place to edit terms)."""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TERMS_PAGE = ROOT / "wiki" / "data" / "bank-terms.md"
DEFAULT_GLOSSARY_PATH = ROOT / "llm" / "glossary.md"

PAGE_HEADER = "| Business Term / Synonym | Exact SQLite Mapping | Notes | KYC Rule |"
GLOSSARY_INTRO = """# Banking Term Glossary (`customer` table, SQLite)

Use these exact SQL mappings when translating bank-analyst questions against the `customer` table:

| Business Term / Synonym | Exact SQLite Mapping | Notes |
| :--- | :--- | :--- |
"""


def render_glossary(page_text: str) -> str:
    """Return the glossary text for a bank-terms page: same rows, without the KYC Rule column."""
    lines = page_text.splitlines()
    if lines.count(PAGE_HEADER) != 1:
        raise ValueError(f"The page must contain this table header exactly once: {PAGE_HEADER}")
    rows: list[str] = []
    for line in lines[lines.index(PAGE_HEADER) + 2 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not all(cells):
            raise ValueError(f"Every row needs 4 filled cells and no '|' inside a cell: {line}")
        rows.append(f"| {cells[0]} | {cells[1]} | {cells[2]} |")
    if not rows:
        raise ValueError("The bank-terms table has no rows.")
    return GLOSSARY_INTRO + "\n".join(rows) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Write the glossary, or with --check only report whether it is up to date."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Do not write; exit 1 if out of date.")
    parser.add_argument("--page", type=Path, default=DEFAULT_TERMS_PAGE)
    parser.add_argument("--out", type=Path, default=DEFAULT_GLOSSARY_PATH)
    args = parser.parse_args(argv)

    expected = render_glossary(args.page.read_text(encoding="utf-8"))
    current = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
    if expected == current:
        print("Glossary is up to date.")
        return 0
    if args.check:
        print("llm/glossary.md is out of date. Run: venv/bin/python scripts/build_glossary.py")
        return 1
    args.out.write_text(expected, encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
