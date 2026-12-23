"""Tests for scripts/build_glossary.py, which keeps llm/glossary.md in step with the wiki."""

from pathlib import Path

import pytest

from chat.wiki_answerer import load_wiki_pages
from scripts.build_glossary import DEFAULT_GLOSSARY_PATH, PAGE_HEADER, main, render_glossary


def _page(row: str) -> str:
    return f"# Terms\n\n{PAGE_HEADER}\n| :--- | :--- | :--- | :--- |\n{row}\n\n## Sources\n"


def test_glossary_matches_the_wiki_page() -> None:
    assert main(["--check"]) == 0


def test_rule_column_is_dropped() -> None:
    text = render_glossary(_page("| **senior** | `A = 'S'` | Note. | [Para 20, p. 23] |"))
    assert text.endswith("| **senior** | `A = 'S'` | Note. |\n")
    assert "Para 20" not in text


@pytest.mark.parametrize("row", ["| a | b | c |", "| a | b | | d |", "| a | b | c | d | e |", ""])
def test_bad_or_missing_rows_are_rejected(row: str) -> None:
    with pytest.raises(ValueError):
        render_glossary(_page(row))


def test_check_reports_a_stale_glossary_without_writing(tmp_path: Path) -> None:
    stale = tmp_path / "glossary.md"
    stale.write_text("old", encoding="utf-8")
    assert main(["--check", "--out", str(stale)]) == 1
    assert stale.read_text(encoding="utf-8") == "old"
    assert main(["--out", str(stale)]) == 0
    assert stale.read_text(encoding="utf-8") == DEFAULT_GLOSSARY_PATH.read_text(encoding="utf-8")


def test_bank_terms_are_not_used_for_rules_answers() -> None:
    assert "data/bank-terms.md" not in [p["path"] for p in load_wiki_pages("wiki")]
