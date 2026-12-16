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
MAX_EXPAND_TOTAL_WORDS = 1000
MAX_EXPAND_GAP_FROM_BEST = 0.08
_BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_LEADING_NUM_RE = re.compile(r"^(\d+)")
_ANNEX_GROUP_RE = re.compile(r"^(Annex-[IVX]+\s+\d+(?:\.\d+)?[A-Z]?)", re.IGNORECASE)
_CLAUSE_LABEL_RE = re.compile(r"^(\d+)([A-Za-z]*)$")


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
def _load_chunks_cached(chunks_path_str: str) -> list[dict[str, Any]]:
    """Load and cache chunk records from ``chunks.jsonl`` once per process."""
    chunks_file = Path(chunks_path_str)
    if not chunks_file.exists():
        return []
    records: list[dict[str, Any]] = []
    with chunks_file.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                records.append(json.loads(line))
    return records


@lru_cache(maxsize=2)
def _get_bm25_index(chunks_path_str: str) -> tuple[BM25Okapi, list[dict[str, Any]]]:
    """Build and cache an in-memory BM25 index over chunks' embed_text."""
    records = _load_chunks_cached(chunks_path_str)
    corpus_tokens = [
        _tokenize_bm25(rec.get("embed_text", rec.get("text", "")))
        for rec in records
    ]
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
    scores: dict[tuple[str, ...], float] = defaultdict(float)
    by_key: dict[tuple[str, ...], dict[str, Any]] = {}
    dense_scores_by_key: dict[tuple[str, ...], float] = {}

    def _hit_key(hit: dict[str, Any]) -> tuple[str, ...]:
        chunk_id = str(hit.get("id") or hit.get("chunk_id") or "").strip()
        if chunk_id:
            return ("id", chunk_id)
        return (
            "fallback",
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
    question: str,
    n_results: int,
    cfg: Config,
    restrict_top_level: list[str] | None = None,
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
    query_kwargs: dict[str, Any] = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if restrict_top_level:
        query_kwargs["where"] = {"top_level_para": {"$in": [str(p) for p in restrict_top_level]}}
    result = collection.query(**query_kwargs)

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


def _sibling_parent(para_path: str) -> tuple[str, str] | None:
    """Return ``(top_level_num, parent_prefix)`` for expandable sub-clauses, or None."""
    if not para_path or para_path.startswith(("Annex-", "Introduction", "5(")) or "-table" in para_path:
        return None
    last_open = para_path.rfind("(")
    if last_open == -1 or not para_path.endswith(")"):
        return None
    top_m = _LEADING_NUM_RE.match(para_path)
    if not top_m:
        return None
    return top_m.group(1), para_path[:last_open]


def _clause_sort_key(para_path: str) -> tuple[int, str]:
    """Sort sibling clauses naturally (e.g. (2) before (10))."""
    last_open = para_path.rfind("(")
    label = para_path[last_open + 1 : -1] if last_open != -1 else para_path
    m = _CLAUSE_LABEL_RE.match(label)
    if m:
        return (int(m.group(1)), m.group(2))
    return (10**6, label)


def expand_siblings(
    selected_hits: list[dict[str, Any]],
    all_records: list[dict[str, Any]],
    max_words_per_para: int = 450,
    max_total_words: int = MAX_EXPAND_TOTAL_WORDS,
    min_score: float = 0.75,
    max_gap_from_best: float = MAX_EXPAND_GAP_FROM_BEST,
    enabled: bool = True,
) -> list[dict[str, Any]]:
    """Expand top-level paragraphs having >=3 selected chunks and passing score gating."""
    if not enabled or not selected_hits or not all_records:
        return selected_hits

    top_counts: dict[str, int] = defaultdict(int)
    top_max_dense: dict[str, float] = {}
    parent_order: list[tuple[str, str]] = []
    seen_parents: set[tuple[str, str]] = set()
    best_overall = max(
        (float(h["dense_score"]) for h in selected_hits if h.get("dense_score") is not None),
        default=0.0,
    )

    for hit in selected_hits:
        info = _sibling_parent(str(hit.get("para_path", "")))
        if info is None:
            continue
        top_num, _ = info
        top_counts[top_num] += 1
        d_score = hit.get("dense_score")
        if d_score is not None:
            val = float(d_score)
            if top_num not in top_max_dense or val > top_max_dense[top_num]:
                top_max_dense[top_num] = val
        if info not in seen_parents:
            seen_parents.add(info)
            parent_order.append(info)

    selected_paths = {str(h.get("para_path", "")) for h in selected_hits}
    expanded_hits: list[dict[str, Any]] = [dict(h) for h in selected_hits]
    total_extra_words = 0

    for top_num, parent_prefix in parent_order:
        if top_counts[top_num] < 3 or total_extra_words >= max_total_words:
            continue
        para_max = top_max_dense.get(top_num, 0.0)
        if para_max < min_score or (best_overall - para_max) > max_gap_from_best:
            continue

        siblings = [
            rec
            for rec in all_records
            if rec.get("para_path") not in selected_paths
            and (_sibling_parent(str(rec.get("para_path", ""))) == (top_num, parent_prefix))
        ]
        siblings.sort(key=lambda r: _clause_sort_key(str(r.get("para_path", ""))))

        para_extra_words = 0
        for rec in siblings:
            text = str(rec.get("text", ""))
            words = len(text.split())
            if para_extra_words + words > max_words_per_para:
                continue
            if total_extra_words + words > max_total_words:
                break

            pages = (
                str(rec["pages"])
                if "pages" in rec
                else _format_pages(int(rec["page_start"]), int(rec["page_end"]))
            )
            expanded_hits.append(
                {
                    "id": str(rec.get("id", "")),
                    "para_path": str(rec.get("para_path", "")),
                    "pages": pages,
                    "defined_term": str(rec.get("defined_term") or ""),
                    "text": text,
                    "dense_score": None,
                    "fused_score": None,
                    "score": None,
                    "refs": list(rec.get("refs", [])),
                    "expanded": True,
                }
            )
            selected_paths.add(str(rec.get("para_path", "")))
            para_extra_words += words
            total_extra_words += words

    return expanded_hits


def search(
    question: str,
    k: int | None = None,
    config: Config | None = None,
    candidates: int | None = None,
    max_per_para: int | None = None,
    hybrid: bool | None = None,
    rrf_dense_weight: int | None = None,
    expand: bool | None = None,
    expand_max_words: int | None = None,
    expand_min_score: float | None = None,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
    restrict_top_level: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Return top-k matching chunks with optional RRF, diversification, and sibling expansion."""
    cfg = config or load_config()
    top_k = k if k is not None else cfg.rag_top_k
    num_candidates = candidates if candidates is not None else cfg.rag_candidates
    per_para_cap = max_per_para if max_per_para is not None else cfg.rag_max_per_para
    use_hybrid = hybrid if hybrid is not None else cfg.rag_hybrid
    dense_wt = rrf_dense_weight if rrf_dense_weight is not None else cfg.rag_rrf_dense_weight
    use_expand = expand if expand is not None else cfg.rag_expand
    exp_max_words = expand_max_words if expand_max_words is not None else cfg.rag_expand_max_words
    exp_min_score = expand_min_score if expand_min_score is not None else cfg.rag_expand_min_score

    fetch_n = max(top_k, num_candidates) if per_para_cap > 0 or use_hybrid else top_k
    dense_hits, query_embedding = _search_dense(
        question,
        n_results=fetch_n,
        cfg=cfg,
        restrict_top_level=restrict_top_level,
    )

    if use_hybrid:
        bm25_hits = _search_bm25(question, n_results=fetch_n, chunks_path=chunks_path)
        if restrict_top_level:
            allowed = {str(p) for p in restrict_top_level}
            bm25_hits = [
                h
                for h in bm25_hits
                if (m := _LEADING_NUM_RE.match(str(h.get("para_path", "")))) and m.group(1) in allowed
            ]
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

    if use_expand:
        all_records = _load_chunks_cached(str(chunks_path))
        return expand_siblings(
            final_hits,
            all_records,
            max_words_per_para=exp_max_words,
            max_total_words=MAX_EXPAND_TOTAL_WORDS,
            min_score=exp_min_score,
            max_gap_from_best=MAX_EXPAND_GAP_FROM_BEST,
            enabled=True,
        )
    return final_hits


def _chunk_dedup_key(hit: dict[str, Any]) -> tuple[str, ...]:
    """Stable deduplication key for merged search results."""
    cid = str(hit.get("id") or hit.get("chunk_id") or "").strip()
    if cid:
        return ("id", cid)
    return ("fallback", str(hit.get("para_path", "")), str(hit.get("text", ""))[:60])


def search_with_anchors(
    question: str,
    anchor_paras: list[str],
    k: int | None = None,
    config: Config | None = None,
    sub_questions: list[str] | None = None,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> list[dict[str, Any]]:
    """Run anchor-scoped search (k=6) + normal search, merging scoped-first if qualified."""
    cfg = config or load_config()
    top_k = k if k is not None else cfg.rag_top_k
    sub_qs = [sq.strip() for sq in (sub_questions or []) if sq and sq.strip()]

    scoped_raw = search(
        question,
        k=6,
        config=cfg,
        max_per_para=0,
        expand=False,
        chunks_path=chunks_path,
        restrict_top_level=anchor_paras,
    )
    normal_raw = (
        search_multi([question] + sub_qs, k=top_k, config=cfg)
        if sub_qs
        else search(question, k=top_k, config=cfg, chunks_path=chunks_path)
    )

    min_scoped_score = cfg.rag_min_score - 0.05
    scoped_qualified = [
        h
        for h in scoped_raw
        if h.get("dense_score") is not None and float(h["dense_score"]) >= min_scoped_score
    ]
    if not scoped_qualified:
        return normal_raw

    merged: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    for hit in scoped_qualified + normal_raw:
        key = _chunk_dedup_key(hit)
        if key not in seen:
            seen.add(key)
            merged.append(hit)

    per_para_cap = cfg.rag_max_per_para
    capped = (
        diversify_results(merged, k=top_k, max_per_para=per_para_cap)
        if per_para_cap > 0
        else merged[:top_k]
    )
    if cfg.rag_expand:
        all_records = _load_chunks_cached(str(chunks_path))
        return expand_siblings(
            capped,
            all_records,
            max_words_per_para=cfg.rag_expand_max_words,
            max_total_words=MAX_EXPAND_TOTAL_WORDS,
            min_score=cfg.rag_expand_min_score,
            max_gap_from_best=MAX_EXPAND_GAP_FROM_BEST,
            enabled=True,
        )
    return capped


def search_multi(
    queries: list[str],
    k: int | None = None,
    config: Config | None = None,
    max_per_para: int | None = None,
) -> list[dict[str, Any]]:
    """Run search() per query, merge round-robin, dedup by id, cap per para, return top k."""
    cleaned_queries = [q.strip() for q in queries if q and q.strip()]
    if not cleaned_queries:
        return []

    cfg = config or load_config()
    if k is not None:
        effective_k = k
    elif len(cleaned_queries) >= 2:
        effective_k = max(cfg.rag_top_k, 10)
    else:
        effective_k = cfg.rag_top_k

    per_para_cap = max_per_para if max_per_para is not None else cfg.rag_max_per_para

    per_query_results = [
        search(q, k=effective_k, config=cfg) for q in cleaned_queries
    ]

    merged: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    max_len = max((len(r) for r in per_query_results), default=0)

    for idx in range(max_len):
        for ranking in per_query_results:
            if idx >= len(ranking):
                continue
            hit = ranking[idx]
            dedup_key = str(hit.get("id") or hit.get("para_path") or "")
            if dedup_key and dedup_key in seen_ids:
                continue
            if dedup_key:
                seen_ids.add(dedup_key)
            merged.append(hit)

    if per_para_cap > 0:
        return diversify_results(merged, k=effective_k, max_per_para=per_para_cap)
    return merged[:effective_k]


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
