"""Retrieve relevant circular chunks using dense ChromaDB, optional BM25+RRF, and diversification."""

import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any

import chromadb
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from config import Config, load_config
from rag.index import COLLECTION_NAME

DEFAULT_CHUNKS_PATH = Path("data/circular/chunks.jsonl")
_BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_LEADING_NUM_RE = re.compile(r"^(\d+)")
_ANNEX_GROUP_RE = re.compile(r"^(Annex-[IVX]+\s+\d+(?:\.\d+)?[A-Z]?)", re.IGNORECASE)


def _format_query(question: str, model_name: str) -> str:
    """Apply the model's recommended query prefix when applicable."""
    cleaned = question.strip()
    if "bge-" in model_name.lower():
        return f"{_BGE_QUERY_PREFIX}{cleaned}"
    return cleaned


def _tokenize_bm25(text: str) -> list[str]:
    """Lowercase and tokenize text, keeping hyphenated tokens like 'v-cip' intact."""
    return _TOKEN_RE.findall(text.lower())


def _format_pages(page_start: int, page_end: int) -> str:
    return str(page_start) if page_start == page_end else f"{page_start}-{page_end}"


@lru_cache(maxsize=4)
def _get_embed_model(model_name: str) -> SentenceTransformer:
    """Load and cache the SentenceTransformer model once per process."""
    return SentenceTransformer(model_name, device="cpu")


@lru_cache(maxsize=4)
def _get_chroma_client(chroma_dir: str) -> chromadb.PersistentClient:
    """Create and cache the ChromaDB PersistentClient once per process."""
    return chromadb.PersistentClient(path=chroma_dir)


@lru_cache(maxsize=2)
def _get_bm25_index(chunks_path_str: str) -> tuple[BM25Okapi, list[dict[str, Any]]]:
    """Build and cache an in-memory BM25 index over chunks' embed_text."""
    chunks_file = Path(chunks_path_str)
    records: list[dict[str, Any]] = []
    corpus_tokens: list[list[str]] = []

    with chunks_file.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            records.append(rec)
            corpus_tokens.append(_tokenize_bm25(rec.get("embed_text", rec.get("text", ""))))

    return BM25Okapi(corpus_tokens), records


def _para_group_key(hit: dict[str, Any]) -> str:
    """Return grouping key for per-paragraph diversification cap."""
    para_path = str(hit.get("para_path", ""))
    defined_term = str(hit.get("defined_term", "") or "").strip()

    if para_path.startswith("5(") and defined_term:
        return f"5:{defined_term}"

    annex_match = _ANNEX_GROUP_RE.match(para_path)
    if annex_match:
        return annex_match.group(1)

    num_match = _LEADING_NUM_RE.match(para_path)
    if num_match:
        return num_match.group(1)

    return para_path


def diversify_results(
    candidates: list[dict[str, Any]],
    k: int,
    max_per_para: int,
) -> list[dict[str, Any]]:
    """Select up to ``k`` chunks, keeping at most ``max_per_para`` per paragraph group."""
    if max_per_para <= 0:
        return candidates[:k]

    counts: dict[str, int] = defaultdict(int)
    selected: list[dict[str, Any]] = []

    for hit in candidates:
        key = _para_group_key(hit)
        if counts[key] >= max_per_para:
            continue
        counts[key] += 1
        selected.append(hit)
        if len(selected) >= k:
            break

    return selected


def reciprocal_rank_fusion(
    dense_hits: list[dict[str, Any]],
    bm25_hits: list[dict[str, Any]],
    rrf_k: int = 60,
    dense_weight: int = 1,
) -> list[dict[str, Any]]:
    """Merge dense and BM25 rankings using Reciprocal Rank Fusion (RRF)."""
    scores: dict[tuple[str, str, str], float] = defaultdict(float)
    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    dense_scores_by_key: dict[tuple[str, str, str], float] = {}

    def _hit_key(hit: dict[str, Any]) -> tuple[str, str, str]:
        return (
            str(hit.get("para_path", "")),
            str(hit.get("pages", "")),
            str(hit.get("text", ""))[:60],
        )

    for rank, hit in enumerate(dense_hits, start=1):
        key = _hit_key(hit)
        scores[key] += float(dense_weight) / (rrf_k + rank)
        by_key[key] = dict(hit)
        if hit.get("dense_score") is not None:
            dense_scores_by_key[key] = float(hit["dense_score"])

    for rank, hit in enumerate(bm25_hits, start=1):
        key = _hit_key(hit)
        scores[key] += 1.0 / (rrf_k + rank)
        if key not in by_key:
            by_key[key] = dict(hit)
            by_key[key]["dense_score"] = None

    merged: list[dict[str, Any]] = []
    for key, rrf_score in sorted(scores.items(), key=lambda item: item[1], reverse=True):
        entry = by_key[key]
        fused = round(rrf_score, 6)
        entry["fused_score"] = fused
        entry["score"] = fused
        if key in dense_scores_by_key:
            entry["dense_score"] = dense_scores_by_key[key]
        merged.append(entry)
    return merged


def _search_dense(
    question: str, n_results: int, cfg: Config
) -> tuple[list[dict[str, Any]], list[float]]:
    model = _get_embed_model(cfg.embed_model)
    query_text = _format_query(question, cfg.embed_model)
    query_embedding = model.encode(
        [query_text],
        normalize_embeddings=True,
        show_progress_bar=False,
    )[0].tolist()

    client = _get_chroma_client(str(cfg.chroma_dir))
    collection = client.get_collection(name=COLLECTION_NAME)
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    ids = result.get("ids", [[]])[0]
    docs = result.get("documents", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]

    hits: list[dict[str, Any]] = []
    for cid, doc, meta, dist in zip(ids, docs, metas, distances):
        dense = round(1.0 - float(dist), 4)
        refs_raw = meta.get("refs", "[]")
        try:
            refs = json.loads(refs_raw) if isinstance(refs_raw, str) else list(refs_raw)
        except json.JSONDecodeError:
            refs = []

        hits.append(
            {
                "id": str(cid),
                "para_path": str(meta.get("para_path", "")),
                "pages": str(meta.get("pages", "")),
                "defined_term": str(meta.get("defined_term", "")),
                "text": str(doc),
                "dense_score": dense,
                "fused_score": dense,
                "score": dense,
                "refs": refs,
            }
        )
    return hits, query_embedding


def _fill_missing_dense_scores(
    hits: list[dict[str, Any]],
    query_embedding: list[float],
    cfg: Config,
) -> None:
    """Compute cosine similarity (dense_score) for any BM25-only hits."""
    missing = [h for h in hits if h.get("dense_score") is None and h.get("id")]
    if not missing:
        return

    client = _get_chroma_client(str(cfg.chroma_dir))
    collection = client.get_collection(name=COLLECTION_NAME)
    got = collection.get(ids=[h["id"] for h in missing], include=["embeddings"])
    emb_by_id = dict(zip(got.get("ids", []), got.get("embeddings", [])))

    for h in missing:
        emb = emb_by_id.get(h["id"])
        if emb is not None:
            dot = sum(float(a) * float(b) for a, b in zip(query_embedding, emb))
            h["dense_score"] = round(dot, 4)


def _search_bm25(
    question: str,
    n_results: int,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> list[dict[str, Any]]:
    bm25, records = _get_bm25_index(str(chunks_path))
    query_tokens = _tokenize_bm25(question)
    if not query_tokens or not records:
        return []

    raw_scores = bm25.get_scores(query_tokens)
    ranked_indices = sorted(
        range(len(records)),
        key=lambda idx: float(raw_scores[idx]),
        reverse=True,
    )[:n_results]

    hits: list[dict[str, Any]] = []
    for idx in ranked_indices:
        rec = records[idx]
        hits.append(
            {
                "id": str(rec.get("id", "")),
                "para_path": str(rec.get("para_path", "")),
                "pages": _format_pages(int(rec["page_start"]), int(rec["page_end"])),
                "defined_term": str(rec.get("defined_term") or ""),
                "text": str(rec.get("text", "")),
                "dense_score": None,
                "fused_score": round(float(raw_scores[idx]), 4),
                "score": round(float(raw_scores[idx]), 4),
                "refs": list(rec.get("refs", [])),
            }
        )
    return hits


def search(
    question: str,
    k: int | None = None,
    config: Config | None = None,
    candidates: int | None = None,
    max_per_para: int | None = None,
    hybrid: bool | None = None,
    rrf_dense_weight: int | None = None,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> list[dict[str, Any]]:
    """Return top-k matching chunks with dense_score, fused_score, optional RRF, and diversification."""
    cfg = config or load_config()
    top_k = k if k is not None else cfg.rag_top_k
    num_candidates = candidates if candidates is not None else cfg.rag_candidates
    per_para_cap = max_per_para if max_per_para is not None else cfg.rag_max_per_para
    use_hybrid = hybrid if hybrid is not None else cfg.rag_hybrid
    dense_wt = rrf_dense_weight if rrf_dense_weight is not None else cfg.rag_rrf_dense_weight

    fetch_n = max(top_k, num_candidates) if per_para_cap > 0 or use_hybrid else top_k
    dense_hits, query_embedding = _search_dense(question, n_results=fetch_n, cfg=cfg)

    if use_hybrid:
        bm25_hits = _search_bm25(question, n_results=fetch_n, chunks_path=chunks_path)
        pool = reciprocal_rank_fusion(
            dense_hits, bm25_hits, rrf_k=60, dense_weight=dense_wt
        )
    else:
        pool = dense_hits

    final_hits = (
        diversify_results(pool, k=top_k, max_per_para=per_para_cap)
        if per_para_cap > 0
        else pool[:top_k]
    )
    if use_hybrid:
        _fill_missing_dense_scores(final_hits, query_embedding, cfg)
    return final_hits


def main() -> None:
    """CLI entry point: ``python -m rag.retriever \"question\"``."""
    parser = argparse.ArgumentParser(description="Search RBI KYC Directions 2025 chunks.")
    parser.add_argument("question", help="Plain-English question to search")
    parser.add_argument("-k", type=int, default=None, help="Number of results to return")
    args = parser.parse_args()

    results = search(args.question, k=args.k)
    for idx, hit in enumerate(results, start=1):
        preview = hit["text"].replace("\n", " ")[:200]
        print(
            f"[{idx}] Para {hit['para_path']} (p. {hit['pages']}) | "
            f"dense_score={hit['dense_score']} | fused_score={hit['fused_score']} | {preview}"
        )


if __name__ == "__main__":
    main()
