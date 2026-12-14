"""Pytest suite for rag.tables."""

from pathlib import Path
import shutil

import pytest

from rag.chunker import DEFAULT_CHUNKS_PATH
from rag.tables import DEFAULT_PDF_PATH, extract_fpi_table_chunks, replace_table_chunks


@pytest.mark.skipif(
    not DEFAULT_PDF_PATH.exists() or not DEFAULT_CHUNKS_PATH.exists(),
    reason="PDF or chunks.jsonl not present",
)
def test_extract_and_replace_fpi_tables(tmp_path: Path) -> None:
    """FPI table extraction yields 21 row chunks with forward-filled groups and footnotes."""
    table_chunks = extract_fpi_table_chunks(DEFAULT_PDF_PATH)
    assert len(table_chunks) == 21
    assert all(c.para_path == "49(2)-table" for c in table_chunks)

    # Check forward-filled groups and footnotes
    assert any("FPI Document Group: Entity Level | Document type: PAN" in c.text for c in table_chunks)
    assert any(
        "Document type: Board Resolution @@" in c.text and "Global Custodian/Local Custodian" in c.text
        for c in table_chunks
    )
    assert any("FPI Category: II." in c.text and "Mutual Funds" in c.text for c in table_chunks)

    # Verify idempotent replacement in a temp copy of chunks.jsonl
    temp_chunks = tmp_path / "chunks.jsonl"
    shutil.copy(DEFAULT_CHUNKS_PATH, temp_chunks)
    updated = replace_table_chunks(DEFAULT_PDF_PATH, temp_chunks)
    assert not any(c.para_path == "49(2)" for c in updated)
    assert sum(1 for c in updated if c.para_path == "49(2)-table") == 21

