"""NotebookLM-backed rules answerer (RULES_MODE=notebook), called through the notebooklm command-line tool."""

from __future__ import annotations

from functools import lru_cache
import json
import logging
import os
from pathlib import Path
import re
import subprocess
from typing import Any
import unicodedata

from config import Config, load_config
from rag.answerer import DEFAULT_CHUNKS_PATH, _format_pages, user_message_for_error_reason

logger = logging.getLogger(__name__)

NOTEBOOK_TIMEOUT_SECONDS = 150
MAX_INLINE_PARAS = 3
NOT_FOUND_SENTENCE = "The Directions do not specify this."

NOTEBOOK_PROMPT_TEMPLATE = (
    "Answer only from the RBI KYC Directions in this notebook, in at most 150 words. "
    "Keep every condition, number and time limit exact, and cite the source for every rule you state. "
    f'If the Directions do not answer the question, reply exactly: "{NOT_FOUND_SENTENCE}" '
    "Do not suggest follow-up topics.\n\n"
    "Question: {question}"
)

# Only these environment variables reach the external tool, so our API keys never do.
_PASSED_ENV_VARS: tuple[str, ...] = (
    "HOME",
    "PATH",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "HTTPS_PROXY",
    "HTTP_PROXY",
    "NO_PROXY",
    "SSL_CERT_FILE",
    "NOTEBOOKLM_HOME",
    "NOTEBOOKLM_PROFILE",
)

_MARKER_RE = re.compile(r"\s*\[(\d+(?:\s*[-–,]\s*\d+)*)\]")
_SUGGESTION_RE = re.compile(r"\n+(?:-{3,}\s*\n+)?💡.*\Z", re.DOTALL)
_BULLET_RE = re.compile(r"^(\s*)\*\s+", re.MULTILINE)
_LEAF_LABEL_RE = re.compile(r"^\s*(?:\((?:\d{1,2}[A-Z]?|[ivxl]+|[a-zA-Z]{1,2})\)|\d{1,3}[A-Z]?\.)\s*")

_GRAM = 12
_MIN_BODY_CHARS = 15
_MATCH_SHARE = 0.6
_FALLBACK_SHARE = 0.3
_NEW_TEXT_SHARE = 0.5
_WHOLE_SHARE = 0.97


class NotebookError(RuntimeError):
    """A NotebookLM call failed; ``reason`` uses the same words as the other answerers."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def _reason_for_code(code: str) -> str:
    """Map the tool's error code to our reason words."""
    upper = code.upper()
    if upper == "RATE_LIMITED":
        return "rate_limited"
    if upper.startswith("AUTH") or upper in {"NOT_FOUND", "VALIDATION_ERROR"}:
        return "config_error"
    if "TIMEOUT" in upper:
        return "timeout"
    return "llm_error"


def ask_notebook(prompt: str, config: Config) -> str:
    """Ask NotebookLM one question in a fresh conversation and return its raw JSON reply.

    ``--new`` clears the previous chat of this one notebook, so answers never depend on
    earlier questions. The notebook id is always passed, so no other notebook is touched.
    """
    notebook_id = config.notebook_id.strip()
    if not notebook_id:
        raise NotebookError("config_error", "NOTEBOOK_ID is not set in .env.")

    command = [
        str(Path(config.notebooklm_bin).expanduser()),
        "ask",
        "--notebook",
        notebook_id,
        "--new",
        "--json",
        "--prompt-file",
        "-",
    ]
    env = {name: os.environ[name] for name in _PASSED_ENV_VARS if name in os.environ}
    try:
        done = subprocess.run(
            command,
            input=prompt,
            capture_output=True,
            encoding="utf-8",
            env=env,
            timeout=NOTEBOOK_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError as exc:
        raise NotebookError("config_error", f"notebooklm tool not found: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise NotebookError("timeout", "NotebookLM did not answer in time.") from exc

    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError as exc:
        detail = (done.stderr or done.stdout).strip()[-300:]
        raise NotebookError("llm_error", f"NotebookLM returned no JSON: {detail}") from exc
    if not isinstance(reply, dict):
        raise NotebookError("llm_error", "NotebookLM returned an unexpected reply.")
    if reply.get("error"):
        code = str(reply.get("code") or "")
        raise NotebookError(_reason_for_code(code), f"{code}: {reply.get('message')}")
    if not str(reply.get("answer") or "").strip():
        raise NotebookError("empty_response", "NotebookLM returned an empty answer.")
    return done.stdout


def _squeeze(text: str) -> str:
    """Keep only lowercase letters and digits, so spacing and punctuation never matter."""
    folded = unicodedata.normalize("NFKC", text).lower()
    return "".join(ch for ch in folded if ch.isalnum())


def _grams(squeezed: str) -> frozenset[str]:
    if len(squeezed) <= _GRAM:
        return frozenset({squeezed}) if squeezed else frozenset()
    return frozenset(squeezed[i : i + _GRAM] for i in range(len(squeezed) - _GRAM + 1))


@lru_cache(maxsize=4)
def _load_para_index(chunks_path: str) -> tuple[dict[str, Any], ...]:
    """Load every chunk with its own clause text prepared for matching."""
    path = Path(chunks_path)
    if not path.exists():
        return ()
    index: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        text = str(rec.get("text") or "")
        own_text = _LEAF_LABEL_RE.sub("", str(rec.get("body_text") or text), count=1)
        body = _squeeze(own_text)
        index.append(
            {
                "para_path": str(rec.get("para_path") or "").strip(),
                "pages": _format_pages(
                    int(rec.get("page_start") or 0), int(rec.get("page_end") or 0)
                ),
                "text": text,
                "section": str(rec.get("section") or ""),
                "body_text": str(rec.get("body_text") or ""),
                "body": body,
                "body_grams": _grams(body),
                "text_grams": _grams(_squeeze(text)),
            }
        )
    return tuple(index)


def match_paragraphs(
    cited_text: str,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> list[dict[str, Any]]:
    """Find the numbered paragraphs that a passage quoted by NotebookLM came from.

    A paragraph is a candidate when most of its text is inside the passage, or when most of
    the passage is inside the paragraph. The Directions repeat some wording (Annex I and II,
    for example), so candidates are taken best first, and one is kept only if the passage holds
    all of it or it explains text that the kept ones do not. If there is no candidate, the single closest paragraph is
    used, but only when a real share of the passage is found in it.
    """
    passage = _squeeze(cited_text)
    if len(passage) < _MIN_BODY_CHARS:
        return []
    passage_grams = _grams(passage)

    candidates: list[tuple[int, frozenset[str], float, dict[str, Any]]] = []
    closest: dict[str, Any] | None = None
    closest_share = 0.0
    for order, para in enumerate(_load_para_index(str(chunks_path))):
        if len(para["body"]) < _MIN_BODY_CHARS or not para["para_path"]:
            continue
        shared = para["body_grams"] & passage_grams
        body_share = len(shared) / len(para["body_grams"])
        if body_share >= _MATCH_SHARE or len(shared) / len(passage_grams) >= _MATCH_SHARE:
            candidates.append((order, shared, body_share, para))
            continue
        share = len(para["text_grams"] & passage_grams) / len(passage_grams)
        if share > closest_share:
            closest, closest_share = para, share

    kept: list[tuple[int, dict[str, Any]]] = []
    explained: set[str] = set()
    while candidates:
        best = max(candidates, key=lambda c: (len(c[1] - explained), c[2], -c[0]))
        candidates.remove(best)
        order, shared, body_share, para = best
        if body_share < _WHOLE_SHARE and len(shared - explained) < _NEW_TEXT_SHARE * len(shared):
            continue
        explained |= shared
        if all(para["para_path"] != k["para_path"] for _, k in kept):
            kept.append((order, para))
    if kept:
        return [para for _, para in sorted(kept, key=lambda item: item[0])]
    if closest is not None and closest_share >= _FALLBACK_SHARE:
        return [closest]
    return []


def _marker_numbers(marker: str) -> list[int]:
    """Expand a citation marker such as '1', '1, 3' or '2-4' into numbers."""
    numbers: list[int] = []
    for part in marker.split(","):
        ends = [int(n) for n in re.findall(r"\d+", part)]
        if len(ends) == 2 and ends[0] <= ends[1] <= ends[0] + 20:
            numbers.extend(range(ends[0], ends[1] + 1))
        else:
            numbers.extend(ends)
    return numbers


def format_notebook_answer(answer: str, paras_by_number: dict[int, list[dict[str, Any]]]) -> str:
    """Swap [1]-style markers for [Para X, p. N] tags and drop Markdown and suggestions."""

    def _replace(match: re.Match[str]) -> str:
        tags: list[str] = []
        for number in _marker_numbers(match.group(1)):
            for para in paras_by_number.get(number, []):
                tag = f"[Para {para['para_path']}, p. {para['pages']}]"
                if tag not in tags:
                    tags.append(tag)
        return "".join(f" {tag}" for tag in tags[:MAX_INLINE_PARAS])

    text = _SUGGESTION_RE.sub("", answer.strip())
    text = _BULLET_RE.sub(r"\1- ", text).replace("**", "")
    return _MARKER_RE.sub(_replace, text).strip()


def _result(answer: str, coverage: str, reason: str, **extra: Any) -> dict[str, Any]:
    """Build the same answer dict that the RAG and wiki answerers return."""
    return {
        "answer": answer,
        "parts": [],
        "citations": [],
        "unverified_citations": [],
        "related_sections": [],
        "coverage": coverage,
        "supported": coverage in ("full", "partial"),
        "reason": reason,
        "chunks_used": [],
        "wiki_pages": [],
        **extra,
    }


def notebook_answer(
    question: str,
    sub_questions: list[str] | None = None,
    anchor_paras: list[str] | None = None,
    config: Config | None = None,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> dict[str, Any]:
    """Answer a rules question with NotebookLM and tie its quotes to paragraph numbers."""
    _ = (sub_questions, anchor_paras)  # NotebookLM does its own search.
    cfg = config or load_config()
    prompt = NOTEBOOK_PROMPT_TEMPLATE.replace("{question}", question.strip())
    try:
        reply = json.loads(ask_notebook(prompt, cfg))
    except NotebookError as exc:
        logger.warning("NotebookLM call failed (%s): %s", exc.reason, exc)
        return _result(user_message_for_error_reason(exc.reason), "error", exc.reason)

    paras_by_number: dict[int, list[dict[str, Any]]] = {}
    chunks_used: list[dict[str, Any]] = []
    unverified: list[str] = []
    seen: set[str] = set()
    for ref in reply.get("references") or []:
        number = int(ref.get("citation_number") or 0)
        paras = match_paragraphs(str(ref.get("cited_text") or ""), chunks_path)
        if not paras:
            unverified.append(f"NotebookLM citation {number}")
            continue
        known = paras_by_number.setdefault(number, [])
        for para in paras:
            if para not in known:
                known.append(para)
            if para["para_path"] not in seen:
                seen.add(para["para_path"])
                chunks_used.append(
                    {key: para[key] for key in ("para_path", "pages", "text", "section", "body_text")}
                )

    answer_text = format_notebook_answer(str(reply["answer"]), paras_by_number)
    says_not_found = NOT_FOUND_SENTENCE.rstrip(".").lower() in answer_text.lower()
    if not chunks_used:
        reason = "llm_says_none" if says_not_found else "no_verified_citation"
        return _result(answer_text, "none", reason, unverified_citations=unverified)

    return _result(
        answer_text,
        "partial" if says_not_found else "full",
        "ok",
        citations=[{"para_path": c["para_path"], "pages": c["pages"]} for c in chunks_used],
        unverified_citations=unverified,
        chunks_used=chunks_used,
    )
