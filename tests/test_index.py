"""Tests verifying INDEX.md is up to date with scripts/build_index.py."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_index import (
    INDEX_PATH,
    NO_DESCRIPTION,
    build_index_markdown,
    strip_generated_date,
)


def test_index_is_up_to_date() -> None:
    """Fail if INDEX.md is missing or out of date relative to scripts/build_index.py."""
    assert INDEX_PATH.exists(), "INDEX.md is missing; run: venv/bin/python scripts/build_index.py"
    expected_md, no_desc_files = build_index_markdown(ROOT)
    actual_md = INDEX_PATH.read_text(encoding="utf-8")

    if no_desc_files:
        print(f"\nFiles with '{NO_DESCRIPTION}' ({len(no_desc_files)}):")
        for path in no_desc_files:
            print(f"  - {path}")

    assert strip_generated_date(actual_md) == strip_generated_date(expected_md), (
        "INDEX.md is out of date. Run: venv/bin/python scripts/build_index.py"
    )

