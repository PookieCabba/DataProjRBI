"""Tests for the full source text shown in the citation side panel."""

import json

from chat.hybrid import _parse_extraction_json
from chat.orchestrator import _build_citation_excerpts
from chat.wiki_answerer import _load_chunk_store_index
from rag.source_text import format_source_text


def test_source_panel_shows_the_whole_paragraph() -> None:
    chunk = _load_chunk_store_index()["42(1)"]
    cites = _build_citation_excerpts([{"para_path": "42(1)", "pages": "42"}], [chunk])
    excerpt = cites[0]["excerpt"]
    assert "at least once in every two years for high-risk customers" in excerpt
    assert "once in every 10 years for low-risk customers" in excerpt
    assert excerpt.endswith("delegated.")
    assert excerpt.count("\n") == 1


def test_clause_breaks_are_kept_and_wrapped_lines_joined() -> None:
    text = "28. The bank shall open an\naccount, with limits:\n(1) credits up to\none lakh;\n• a point"
    assert format_source_text(text) == (
        "28. The bank shall open an account, with limits:\n(1) credits up to one lakh;\n• a point"
    )
    assert format_source_text("") == ""


def test_no_words_are_lost_in_any_paragraph() -> None:
    for chunk in _load_chunk_store_index().values():
        assert format_source_text(chunk["text"]).split() == chunk["text"].split()


def test_hybrid_citation_shows_rbi_text_not_the_wiki_page() -> None:
    wiki_chunk = {
        "para_path": "42(1)",
        "para_paths": ["42(1)"],
        "para_pages": {"42(1)": "42"},
        "pages": "42",
        "text": "# Wiki page body",
        "wiki_page": "topics/periodic-kyc-updation.md",
    }
    raw = json.dumps(
        {"coverage": "full", "rules": [{"para_path": "42(1)", "statement": "Every two years."}]}
    )
    citation = _parse_extraction_json(raw, [wiki_chunk])["citations"][0]
    assert "Wiki page body" not in citation["excerpt"]
    assert "once in every two years for high-risk customers" in citation["excerpt"]
