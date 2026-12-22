"""Heading-aware wiki page embedding and the offline retrieval-recall check."""

from pathlib import Path

import pytest

import chat.wiki_answerer as wa
from eval.wiki_retrieval_check import paras_in_pages, retrieval_recall


def _write(root: Path, rel: str, title: str, summary: str, body: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"---\ntitle: {title}\ntype: topic\nsummary: {summary}\nsources:\n  - Para 1\n---\n{body}\n",
        encoding="utf-8",
    )


def _bag_embed(texts: list[str], model_name: str) -> list[list[float]]:
    vocab = ["ckycr", "reliance", "sanctions", "kyc"]
    out = []
    for t in texts:
        low = t.lower()
        vec = [float(low.count(w)) for w in vocab]
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        out.append([v / norm for v in vec])
    return out


def test_page_embed_text_adds_headings_but_skips_boilerplate() -> None:
    page = {
        "title": "T",
        "summary": "S",
        "body": "# T\n\n## Overview\n\nx\n\n## CKYCR reliance\n\n### Who verifies\n\n## Sources\n- Para 1",
    }
    assert wa._page_embed_text(page, include_headings=False) == "T\nS"
    assert wa._page_embed_text(page, include_headings=True) == "T\nS\nCKYCR reliance; Who verifies"


def test_headings_change_selection_and_use_separate_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wiki = tmp_path / "wiki"
    _write(wiki, "topics/a.md", "Uploads", "kyc kyc", "# Uploads\n\n## CKYCR reliance\n\ntext")
    _write(wiki, "topics/b.md", "Screening", "kyc sanctions", "# Screening\n\n## Lists\n\ntext")
    monkeypatch.setattr("chat.wiki_answerer._embed_texts", _bag_embed)
    monkeypatch.setattr("chat.wiki_answerer._format_query", lambda q, m: q)
    pages = wa.load_wiki_pages(wiki)
    cache = tmp_path / "cache"

    plain = wa.select_wiki_pages("ckycr reliance", pages=pages, k=1, cache_dir=cache)
    with_h = wa.select_wiki_pages(
        "ckycr reliance", pages=pages, k=1, cache_dir=cache, include_headings=True
    )
    assert with_h[0]["path"] == "topics/a.md"
    assert with_h[0]["score"] > plain[0]["score"]
    assert (cache / "page_vectors.json").is_file()
    assert (cache / "page_vectors_headings.json").is_file()


def test_retrieval_recall_helpers() -> None:
    pages = [{"body": "See [Para 65(10), p. 62].", "sources": ["Para 23"]}]
    found = paras_in_pages(pages)
    assert found == {"65(10)", "23"}
    assert retrieval_recall(["23", "65(10)"], found) == 1.0
    assert retrieval_recall(["23", "42(1)"], found) == 0.5
    assert retrieval_recall(["65"], found) == 1.0
    assert retrieval_recall([], found) == 1.0
