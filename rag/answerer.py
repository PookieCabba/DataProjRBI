"""Grounded RAG answerer for the RBI KYC Directions 2025 circular."""

import argparse
import json
from pathlib import Path
import re
from typing import Any

from config import Config, load_config
from llm.client import generate
from rag.retriever import search

DEFAULT_CHUNKS_PATH = Path("data/circular/chunks.jsonl")
MAX_EXTRA_REF_CHUNKS = 2
_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)
_INLINE_CITE_RE = re.compile(r"\[Para\s+([^,\]]+),\s*pp?\.\s*[^\]]+\]", re.IGNORECASE)
_PAGE_SUFFIX_RE = re.compile(r",?\s*\bpp?\.\s*(\d+(?:\s*[-–]\s*\d+)?)\s*$", re.IGNORECASE)
_PARA_PREFIX_RE = re.compile(r"^(?:paragraphs?|paras?)\.?\s+", re.IGNORECASE)

VALID_COVERAGE: frozenset[str] = frozenset({"full", "partial", "none"})

ANSWERER_SYSTEM_PROMPT = """You are a banking compliance assistant answering questions about the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026).

Rules:
- Answer ONLY from the provided excerpts. Do not use outside knowledge.
- Cite each claim inline in the format [Para <para_path>, p. <pages>], for example [Para 42(3)(v), p. 43-44].
- Set "coverage" to:
  * "full" if the excerpts answer the entire question,
  * "partial" if some parts of the question are answered by the excerpts and others are not (explicitly state in the answer which part is not covered),
  * "none" if the excerpts do not contain the answer (set "answer" to: "The Directions do not specify this.").
- Be concise and plain-spoken.
- Never invent numbers, and never quote more than a short phrase from the excerpts.
- Mention that the document is the "Updated as on November 27, 2026" version whenever giving thresholds or timelines.
- Return ONLY a single valid JSON object with this exact schema and nothing else:
  {"answer": "<text>", "cited_paras": ["<para_path>", ...], "coverage": "full"|"partial"|"none"}"""


def _format_pages(page_start: int, page_end: int) -> str:
    return str(page_start) if page_start == page_end else f"{page_start}-{page_end}"


def _load_chunks_by_para(chunks_path: Path | str) -> list[dict[str, Any]]:
    """Load chunks from ``chunks.jsonl`` for first-level reference lookup."""
    path = Path(chunks_path)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                records.append(json.loads(line))
    return records


def _fetch_referenced_chunks(
    retrieved: list[dict[str, Any]],
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
    max_extra: int = MAX_EXTRA_REF_CHUNKS,
) -> list[dict[str, Any]]:
    """Fetch up to ``max_extra`` first-level referenced paragraph chunks not already retrieved."""
    seen_paras = {c["para_path"] for c in retrieved}
    candidate_refs: list[str] = []
    for chunk in retrieved:
        for ref in chunk.get("refs", []):
            ref_str = str(ref).strip()
            if ref_str and ref_str not in candidate_refs:
                candidate_refs.append(ref_str)

    if not candidate_refs:
        return []

    all_chunks = _load_chunks_by_para(chunks_path)
    extras: list[dict[str, Any]] = []

    for ref in candidate_refs:
        if len(extras) >= max_extra:
            break
        match = next(
            (
                rec
                for rec in all_chunks
                if rec["para_path"] not in seen_paras
                and (
                    rec["para_path"] == ref
                    or rec["para_path"].startswith(f"{ref}(")
                    or rec["para_path"].startswith(f"{ref}-")
                )
            ),
            None,
        )
        if match is not None:
            seen_paras.add(match["para_path"])
            extras.append(
                {
                    "para_path": match["para_path"],
                    "pages": _format_pages(int(match["page_start"]), int(match["page_end"])),
                    "text": match["text"],
                    "score": None,
                    "refs": match.get("refs", []),
                }
            )

    return extras


def _build_user_prompt(question: str, chunks: list[dict[str, Any]]) -> str:
    """Format retrieved excerpts and the question for the answerer LLM."""
    excerpts = [
        f"[Para {chunk['para_path']}, p. {chunk['pages']}]\n{chunk['text']}"
        for chunk in chunks
    ]
    joined = "\n\n---\n\n".join(excerpts)
    return f"Excerpts:\n{joined}\n\nQuestion: {question.strip()}\nJSON:"


def _parse_llm_json(raw: str) -> tuple[str, list[str], str]:
    """Safely parse the LLM JSON response into ``(answer, cited_paras, coverage)``."""
    cleaned = raw.strip()
    fence_match = _JSON_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            answer_text = str(parsed.get("answer", "")).strip()
            raw_cited = parsed.get("cited_paras", [])
            cited_paras = (
                [str(p).strip() for p in raw_cited if str(p).strip()]
                if isinstance(raw_cited, list)
                else []
            )
            raw_cov = str(parsed.get("coverage", "")).strip().lower()
            if raw_cov in VALID_COVERAGE:
                coverage = raw_cov
            elif "supported" in parsed:
                coverage = "full" if bool(parsed["supported"]) else "none"
            else:
                coverage = "none"

            if not answer_text:
                answer_text = "The Directions do not specify this."
                coverage = "none"
            return answer_text, cited_paras, coverage
    except json.JSONDecodeError:
        pass

    lower = cleaned.lower()
    coverage = "none" if ("do not specify" in lower or not cleaned) else "full"
    return (cleaned or "The Directions do not specify this."), [], coverage


def normalize_citation(text: str) -> list[tuple[str, str | None]]:
    """Normalize a citation string into ``[(bare_para_path, page_or_none), ...]``."""
    cleaned = text.strip().strip("[]").strip()
    page: str | None = None
    page_match = _PAGE_SUFFIX_RE.search(cleaned)
    if page_match:
        page = page_match.group(1).replace(" ", "").replace("–", "-")
        cleaned = cleaned[: page_match.start()].strip()

    cleaned = _PARA_PREFIX_RE.sub("", cleaned).strip()
    if not cleaned:
        return []

    parts = [p.strip() for p in re.split(r"\s*(?:,|&|\band\b)\s*", cleaned) if p.strip()]
    return [(part, page) for part in parts]


def _build_citations(
    cited_paras: list[str],
    answer_text: str,
    chunks_used: list[dict[str, Any]],
) -> tuple[list[dict[str, str]], list[str]]:
    """Verify cited paras against ``chunks_used``; return ``(citations, unverified_citations)``."""
    raw_candidates = list(cited_paras)
    if not raw_candidates:
        raw_candidates = [m.group(0) for m in _INLINE_CITE_RE.finditer(answer_text)]

    candidates: list[str] = []
    for raw_item in raw_candidates:
        for para_path, _ in normalize_citation(raw_item):
            candidates.append(para_path)

    citations: list[dict[str, str]] = []
    unverified: list[str] = []
    seen_verified: set[str] = set()
    seen_unverified: set[str] = set()

    for para in candidates:
        matched = next(
            (
                c
                for c in chunks_used
                if c["para_path"] == para
                or c["para_path"].startswith(para)
                or para.startswith(c["para_path"])
            ),
            None,
        )
        if matched is not None:
            m_path = str(matched["para_path"])
            if m_path not in seen_verified:
                seen_verified.add(m_path)
                citations.append({"para_path": m_path, "pages": str(matched["pages"])})
        elif para not in seen_unverified:
            seen_unverified.add(para)
            unverified.append(para)

    return citations, unverified


def answer(
    question: str,
    k: int | None = None,
    config: Config | None = None,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> dict[str, Any]:
    """Answer a question strictly from retrieved circular chunks with citations."""
    cfg = config or load_config()
    top_k = k if k is not None else cfg.rag_top_k

    retrieved = search(question, k=top_k, config=cfg)
    dense_scores = [
        float(c["dense_score"])
        for c in retrieved
        if c.get("dense_score") is not None
    ]
    best_dense_score = max(dense_scores, default=0.0)

    if not retrieved or best_dense_score < cfg.rag_min_score:
        return {
            "answer": "The Directions do not specify this.",
            "citations": [],
            "unverified_citations": [],
            "coverage": "none",
            "supported": False,
            "reason": "low_score",
            "chunks_used": retrieved,
        }

    extra_chunks = _fetch_referenced_chunks(retrieved, chunks_path=chunks_path)
    chunks_used = retrieved + extra_chunks

    user_prompt = _build_user_prompt(question=question, chunks=chunks_used)
    try:
        raw = generate(
            system_prompt=ANSWERER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
            config=cfg,
        )
    except Exception as exc:
        return {
            "answer": "Unable to generate an answer due to an LLM error.",
            "citations": [],
            "unverified_citations": [],
            "coverage": "error",
            "supported": False,
            "reason": f"error: {exc}",
            "chunks_used": chunks_used,
        }

    answer_text, cited_paras, coverage = _parse_llm_json(raw)
    if best_dense_score < cfg.rag_min_score:
        coverage = "none"
        reason = "low_score"
    elif coverage == "none":
        reason = "llm_says_none"
    else:
        reason = "ok"

    supported = coverage in ("full", "partial")
    if supported:
        citations, unverified = _build_citations(cited_paras, answer_text, chunks_used)
    else:
        citations, unverified = [], []

    return {
        "answer": answer_text,
        "citations": citations,
        "unverified_citations": unverified,
        "coverage": coverage,
        "supported": supported,
        "reason": reason,
        "chunks_used": chunks_used,
    }


def main() -> None:
    """CLI entry point: ``python -m rag.answerer \"question\"``."""
    parser = argparse.ArgumentParser(description="Answer a question from the RBI KYC Directions.")
    parser.add_argument("question", help="Plain-English question")
    parser.add_argument("-k", type=int, default=None, help="Top-k chunks to retrieve")
    args = parser.parse_args()

    res = answer(args.question, k=args.k)
    print(f"Coverage: {res['coverage']} (supported={res['supported']}, reason={res['reason']})")
    print(f"\nAnswer:\n{res['answer']}")
    print("\nCitations:")
    if not res["citations"]:
        print("  (none)")
    else:
        for cite in res["citations"]:
            print(f"  - Para {cite['para_path']}, p. {cite['pages']}")
    print("\nUnverified citations:")
    if not res["unverified_citations"]:
        print("  (none)")
    else:
        for para in res["unverified_citations"]:
            print(f"  - Para {para}")


if __name__ == "__main__":
    main()

