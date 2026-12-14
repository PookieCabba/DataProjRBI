"""Pytest suite verifying exact page_start and page_end tracking for every chunk."""

import json
from pathlib import Path
import re

import pytest

from rag.chunker import (
    DEFAULT_PAGES_PATH,
    DocumentPageIndex,
    _split_page_footnotes,
    build_chunks,
)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@pytest.mark.skipif(
    not DEFAULT_PAGES_PATH.exists(),
    reason="data/circular/pages.jsonl not present",
)
def test_every_chunk_body_matches_page_span_and_specific_paras(tmp_path: Path) -> None:
    """Every chunk's body_text appears on page_start..page_end and starts on page_start."""
    pages = [
        json.loads(line)
        for line in DEFAULT_PAGES_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    page_body_by_num: dict[int, str] = {}
    for rec in pages:
        pnum = int(rec["page"])
        body_lines, _ = _split_page_footnotes(rec["clean_text"])
        page_body_by_num[pnum] = _norm(" ".join(l.strip() for l in body_lines if l.strip()))

    doc_index = DocumentPageIndex(pages, min_page=3)
    chunks, _ = build_chunks(DEFAULT_PAGES_PATH, tmp_path / "chunks.jsonl")

    cursor = 0
    for chunk in chunks:
        body = _norm(chunk.body_text)
        assert body, f"Chunk {chunk.para_path} has empty body_text"

        span_text = " ".join(
            page_body_by_num[p]
            for p in range(chunk.page_start, chunk.page_end + 1)
            if p in page_body_by_num
        )
        assert body in span_text, (
            f"Chunk {chunk.para_path} body not found in pages {chunk.page_start}..{chunk.page_end}"
        )

        head = body[:60]
        pos = doc_index.full_text.find(head, cursor)
        if pos == -1:
            pos = doc_index.full_text.find(head)
        assert pos != -1, f"First 60 chars of {chunk.para_path} not found in document"
        first_page = doc_index.page_at_offset(pos)
        assert chunk.page_start == first_page, (
            f"Chunk {chunk.para_path}: expected page_start={first_page}, got {chunk.page_start}"
        )
        cursor = pos + 1

    by_path = {c.para_path: c for c in chunks}
    assert by_path["44(1)"].page_start == 47
    assert by_path["42(1)"].page_start == 42
    assert by_path["50(1)"].page_start == 53

