"""Grounded RAG answerer for the RBI KYC Directions 2025 circular."""

import argparse
import json
from pathlib import Path
import re
from typing import Any

from config import Config, load_config
from llm.client import generate
from rag.retriever import search, search_multi

DEFAULT_CHUNKS_PATH = Path("data/circular/chunks.jsonl")
MAX_EXTRA_REF_CHUNKS = 2
_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)
_INLINE_CITE_RE = re.compile(r"\[Para\s+([^,\]]+),\s*pp?\.\s*[^\]]+\]", re.IGNORECASE)
_PAGE_SUFFIX_RE = re.compile(r",?\s*\bpp?\.\s*(\d+(?:\s*[-–]\s*\d+)?)\s*$", re.IGNORECASE)
_PARA_PREFIX_RE = re.compile(r"^(?:paragraphs?|paras?)\.?\s+", re.IGNORECASE)

VALID_COVERAGE: frozenset[str] = frozenset({"full", "partial", "none"})

ANSWERER_SYSTEM_PROMPT = """You are a banking compliance assistant answering questions about the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026).

Rules:
- First split the question into at most 4 distinct parts (usually 1 or 2).
- Answer each part ONLY from the provided excerpts; set "covered" to false for any part the excerpts do not answer and state clearly in the answer what is not covered. Every covered part's "answer" must include a [Para X, p. N] citation tag.
- The final "answer" must address every part in order, be concise and plain-spoken, and never invent numbers or quote more than a short phrase.
- Preserve conditions and qualifiers exactly (if, unless, provided that, where, subject to).
- Never expand an abbreviation (RE, BO, CDD, EDD, CKYCR and similar) unless the excerpt itself gives the expansion; use the exact wording of the excerpts for defined terms.
- End every sentence that states a rule with a citation tag like [Para 42(3)(v), p. 43].
- Mention that the document is the "Updated as on November 27, 2026" version whenever giving thresholds or timelines.
- Set "coverage" to "full" if all parts are covered, "partial" if some parts are covered, or "none" if no part is covered (in which case set "answer" to: "The Directions do not specify this.").
- Return ONLY a single valid JSON object with this exact schema and nothing else:
  {"parts": [{"question_part": "...", "covered": true|false, "answer": "..."}], "answer": "...", "cited_paras": ["..."], "coverage": "full"|"partial"|"none"}"""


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


def _derive_coverage_from_parts(raw_parts: object) -> tuple[str | None, list[dict[str, Any]]]:
    """Derive coverage from valid ``parts`` list, or return ``(None, [])`` if missing/malformed."""
    if not isinstance(raw_parts, list) or not raw_parts:
        return None, []

    cleaned_parts: list[dict[str, Any]] = []
    for item in raw_parts:
        if not isinstance(item, dict) or not isinstance(item.get("covered"), bool):
            return None, []
        cleaned_parts.append(
            {
                "question_part": str(item.get("question_part", "")).strip(),
                "covered": item["covered"],
                "answer": str(item.get("answer", "")).strip(),
            }
        )

    covered_flags = [p["covered"] for p in cleaned_parts]
    if all(covered_flags):
        return "full", cleaned_parts
    if any(covered_flags):
        return "partial", cleaned_parts
    return "none", cleaned_parts


def _parse_llm_json(raw: str) -> tuple[str, list[str], str, list[dict[str, Any]], bool]:
    """Safely parse LLM JSON into ``(answer, cited_paras, coverage, parts, is_truncated)``."""
    cleaned = raw.strip()
    fence_match = _JSON_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Strip opening fence if output was truncated before closing ```
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE).strip()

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
            derived_cov, parts = _derive_coverage_from_parts(parsed.get("parts"))
            if derived_cov is not None:
                coverage = derived_cov
            else:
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
            return answer_text, cited_paras, coverage, parts, False
    except json.JSONDecodeError:
        if cleaned.startswith("{"):
            return "Unable to generate a complete answer (output truncated).", [], "error", [], True

    lower = cleaned.lower()
    coverage = "none" if ("do not specify" in lower or not cleaned) else "full"
    return (cleaned or "The Directions do not specify this."), [], coverage, [], False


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


def _part_has_valid_citation(part_answer: str, chunks_used: list[dict[str, Any]]) -> bool:
    """Return True if ``part_answer`` contains at least one [Para X, p. N] matching ``chunks_used``."""
    for match in _INLINE_CITE_RE.finditer(part_answer):
        for para_path, _ in normalize_citation(match.group(0)):
            if any(
                c["para_path"] == para_path
                or c["para_path"].startswith(para_path)
                or para_path.startswith(c["para_path"])
                for c in chunks_used
            ):
                return True
    return False


def _verify_parts_citations(
    parts: list[dict[str, Any]],
    chunks_used: list[dict[str, Any]],
    answer_text: str,
) -> tuple[list[dict[str, Any]], str | None, str]:
    """Require a valid citation tag on each covered part and re-derive coverage."""
    if not parts:
        return parts, None, answer_text

    verified: list[dict[str, Any]] = []
    uncovered_parts: list[str] = []
    for part in parts:
        is_cov = bool(part.get("covered")) and _part_has_valid_citation(
            str(part.get("answer", "")), chunks_used
        )
        updated = dict(part)
        updated["covered"] = is_cov
        verified.append(updated)
        if not is_cov and updated.get("question_part"):
            uncovered_parts.append(str(updated["question_part"]))

    flags = [p["covered"] for p in verified]
    if all(flags):
        new_cov = "full"
    elif any(flags):
        new_cov = "partial"
    else:
        new_cov = "none"

    final_answer = answer_text
    if new_cov == "none":
        final_answer = "The Directions do not specify this."
    elif new_cov == "partial" and uncovered_parts:
        lower_ans = final_answer.lower()
        if not any(
            phrase in lower_ans
            for phrase in ("not covered", "not specified", "do not specify", "does not specify")
        ):
            final_answer = f"{final_answer.rstrip()} Not covered by the excerpts: {'; '.join(uncovered_parts)}."

    return verified, new_cov, final_answer


def answer(
    question: str,
    k: int | None = None,
    config: Config | None = None,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
    sub_questions: list[str] | None = None,
) -> dict[str, Any]:
    """Answer a question strictly from retrieved circular chunks with citations."""
    cfg = config or load_config()
    top_k = k if k is not None else cfg.rag_top_k

    sub_qs = [sq.strip() for sq in (sub_questions or []) if sq and sq.strip()]
    if sub_qs:
        retrieved = search_multi([question] + sub_qs, k=k, config=cfg)
    else:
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
            "parts": [],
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
            max_output_tokens=cfg.rag_answer_max_tokens,
        )
    except Exception as exc:
        return {
            "answer": "Unable to generate an answer due to an LLM error.",
            "parts": [],
            "citations": [],
            "unverified_citations": [],
            "coverage": "error",
            "supported": False,
            "reason": f"error: {exc}",
            "chunks_used": chunks_used,
        }

    answer_text, cited_paras, coverage, parts, is_truncated = _parse_llm_json(raw)
    if is_truncated:
        try:
            raw_retry = generate(
                system_prompt=ANSWERER_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                temperature=0.0,
                config=cfg,
                max_output_tokens=cfg.rag_answer_max_tokens * 2,
            )
            answer_text, cited_paras, coverage, parts, is_truncated = _parse_llm_json(
                raw_retry
            )
        except Exception as exc:
            return {
                "answer": "Unable to generate an answer due to an LLM error.",
                "parts": [],
                "citations": [],
                "unverified_citations": [],
                "coverage": "error",
                "supported": False,
                "reason": f"error: {exc}",
                "chunks_used": chunks_used,
            }

    if is_truncated:
        return {
            "answer": answer_text,
            "parts": [],
            "citations": [],
            "unverified_citations": [],
            "coverage": "error",
            "supported": False,
            "reason": "truncated",
            "chunks_used": chunks_used,
        }

    if parts:
        parts, derived_cov, answer_text = _verify_parts_citations(
            parts, chunks_used, answer_text
        )
        if derived_cov is not None:
            coverage = derived_cov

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
        "parts": parts,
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

