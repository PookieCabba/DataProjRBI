"""Build and persist the ChromaDB vector index from data/circular/chunks.jsonl."""

import json
from pathlib import Path
import re
from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer

from config import Config, load_config

DEFAULT_CHUNKS_PATH = Path("data/circular/chunks.jsonl")
COLLECTION_NAME = "kyc_directions"
BATCH_SIZE = 64


_LEADING_NUM_RE = re.compile(r"^(\d+)")


def _format_pages(page_start: int, page_end: int) -> str:
    return str(page_start) if page_start == page_end else f"{page_start}-{page_end}"


def _extract_top_level_para(para_path: str) -> str:
    """Extract leading top-level paragraph number (e.g. '42(1)' -> '42'), or ''."""
    match = _LEADING_NUM_RE.match(str(para_path).strip())
    return match.group(1) if match else ""


def build_index(
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
    config: Config | None = None,
) -> int:
    """Embed all chunks and rebuild the persistent ChromaDB collection."""
    cfg = config or load_config()
    chunks_file = Path(chunks_path)
    if not chunks_file.exists():
        raise FileNotFoundError(f"Chunks file not found: {chunks_file}")

    records: list[dict[str, Any]] = []
    with chunks_file.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                records.append(json.loads(line))

    model = SentenceTransformer(cfg.embed_model, device="cpu")
    embed_texts = [rec["embed_text"] for rec in records]
    embeddings = model.encode(
        embed_texts,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    cfg.chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(cfg.chroma_dir))

    existing_names = [col.name for col in client.list_collections()]
    if COLLECTION_NAME in existing_names:
        client.delete_collection(COLLECTION_NAME)

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    for start in range(0, len(records), BATCH_SIZE):
        batch = records[start : start + BATCH_SIZE]
        batch_emb = embeddings[start : start + BATCH_SIZE].tolist()
        collection.add(
            ids=[rec["id"] for rec in batch],
            embeddings=batch_emb,
            documents=[rec["text"] for rec in batch],
            metadatas=[
                {
                    "para_path": rec["para_path"],
                    "top_level_para": _extract_top_level_para(rec["para_path"]),
                    "chapter": rec["chapter"],
                    "section": rec["section"],
                    "page_start": int(rec["page_start"]),
                    "page_end": int(rec["page_end"]),
                    "pages": _format_pages(int(rec["page_start"]), int(rec["page_end"])),
                    "annex": rec["annex"] or "",
                    "defined_term": rec["defined_term"] or "",
                    "refs": json.dumps(rec.get("refs", [])),
                }
                for rec in batch
            ],
        )

    return len(records)


if __name__ == "__main__":
    count = build_index()
    print(f"Indexed {count} chunks into ChromaDB.")

