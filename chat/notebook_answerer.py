"""NotebookLM-backed rules answerer, called through its command-line tool or its MCP server."""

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

from rank_bm25 import BM25Okapi

from config import Config, load_config
from rag.answerer import DEFAULT_CHUNKS_PATH, _format_pages, user_message_for_error_reason

logger = logging.getLogger(__name__)

NOTEBOOK_TIMEOUT_SECONDS = 150
MAX_INLINE_PARAS = 3
MCP_BRIDGE_PATH = Path(__file__).resolve().with_name("notebook_mcp_bridge.py")
NOT_FOUND_SENTENCE = "The Directions do not specify this."

NOTEBOOK_PROMPT_TEMPLATE = (
    "Answer only from the RBI KYC Directions in this notebook, in at most 150 words. "
    "Keep every condition, number and time limit exact, and cite the source for every rule you state. "
    f'If the Directions do not answer the question, reply exactly: "{NOT_FOUND_SENTENCE}" '
    "Do not suggest follow-up topics.\n\n"
    "Question: {question}"
)
# Added for questions about our own customers, who may belong to groups the Directions never name.
GENERAL_RULE_NOTE = (
    "If the Directions have no separate rule for the kind of customer in the question, "
    "give the general rule that covers that customer and say that it is the general rule. "
)

# Added when NOTEBOOK_FOCUSED=true, because NotebookLM likes to add related rules that nobody asked for.
FOCUS_NOTE = (
    "Give only the rule that directly answers the question. Do not add related rules, background or "
    "examples. Mention an exception only if it changes the answer to this question. "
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
_MARKER_RUN_RE = re.compile(rf"(?:{_MARKER_RE.pattern})+")
_WORD_RE = re.compile(r"[a-z0-9]+")
# A closing offer such as "💡 I can also outline..." or "📋 Would you like...".
_SUGGESTION_RE = re.compile(
    r"\n+(?:-{3,}\s*\n+)?(?:💡|[^\w\s*\[(-]{0,3}\s*(?:I can also|I could also|Would you like)\b).*\Z",
    re.DOTALL,
)
_BULLET_RE = re.compile(r"^(\s*)\*\s+", re.MULTILINE)
_LEAF_LABEL_RE = re.compile(r"^\s*(?:\((?:\d{1,2}[A-Z]?|[ivxl]+|[a-zA-Z]{1,2})\)|\d{1,3}[A-Z]?\.)\s*")

_GRAM = 12
_MIN_BODY_CHARS = 15
_MATCH_SHARE = 0.6
_FALLBACK_SHARE = 0.3
_NEW_TEXT_SHARE = 0.5
_WHOLE_SHARE = 0.97
_PART_CHARS = 60
_RELEVANT_SHARE = 0.7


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
    return _run_notebook_command(command, prompt)


def ask_notebook_mcp(prompt: str, config: Config) -> str:
    """Ask NotebookLM one question through its MCP server and return its raw JSON reply.

    The bridge script runs in the NotebookLM environment, so the project needs no new packages.
    """
    notebook_id = config.notebook_id.strip()
    if not notebook_id:
        raise NotebookError("config_error", "NOTEBOOK_ID is not set in .env.")
    python = Path(config.notebooklm_bin).expanduser().parent / "python"
    request = json.dumps({"notebook": notebook_id, "question": prompt})
    return _run_notebook_command([str(python), "-I", str(MCP_BRIDGE_PATH)], request)


def _run_notebook_command(command: list[str], stdin_text: str) -> str:
    """Run one NotebookLM command and return its JSON reply, or raise ``NotebookError``."""
    env = {name: os.environ[name] for name in _PASSED_ENV_VARS if name in os.environ}
    try:
        done = subprocess.run(
            command,
            input=stdin_text,
            capture_output=True,
            encoding="utf-8",
            env=env,
            timeout=NOTEBOOK_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError as exc:
        raise NotebookError("config_error", f"NotebookLM tool not found: {command[0]}") from exc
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


def _words(text: str) -> list[str]:
    """Split text into lowercase words and numbers; '1,00,000' stays one number."""
    return _WORD_RE.findall(text.lower().replace(",", ""))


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


@lru_cache(maxsize=4)
def _load_word_index(chunks_path: str) -> BM25Okapi:
    """Build a word index over each paragraph's own text, in the same order as the para index."""
    return BM25Okapi([_words(p["body_text"] or p["text"]) for p in _load_para_index(chunks_path)])


def match_paragraphs(
    cited_text: str,
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> list[dict[str, Any]]:
    """Find the numbered paragraphs that a passage quoted by NotebookLM came from.

    NotebookLM quotes blocks of the PDF that can start or end inside a paragraph. So a
    paragraph is a candidate when most of its text is inside the passage, when most of the
    passage is inside the paragraph, or when they share a piece of about a line. The Directions repeat some wording (Annex I and II,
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
        if (
            body_share >= _MATCH_SHARE
            or len(shared) / len(passage_grams) >= _MATCH_SHARE
            or len(shared) >= _PART_CHARS
        ):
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


def _most_relevant(
    claim: str,
    paras: list[dict[str, Any]],
    chunks_path: Path | str,
) -> list[dict[str, Any]]:
    """Keep the paragraphs whose words best fit the sentence that cites them."""
    if len(paras) < 2:
        return paras
    order = {id(para): i for i, para in enumerate(_load_para_index(str(chunks_path)))}
    index = _load_word_index(str(chunks_path))
    words = list(dict.fromkeys(_words(claim)))
    scores = index.get_batch_scores(words, [order[id(para)] for para in paras])
    best = max(scores)
    if best <= 0:
        return paras
    return [para for para, score in zip(paras, scores) if score >= _RELEVANT_SHARE * best]


def cite_paragraphs(
    answer: str,
    question: str,
    paras_by_number: dict[int, list[dict[str, Any]]],
    chunks_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> tuple[str, list[dict[str, Any]]]:
    """Swap [1]-style markers for [Para X, p. N] tags and return the paragraphs cited.

    One NotebookLM quote often holds several paragraphs, so each marker keeps only those
    that fit the sentence in front of it. Markdown and follow-up suggestions are dropped.
    """
    text = _SUGGESTION_RE.sub("", answer.strip())
    text = _BULLET_RE.sub(r"\1- ", text).replace("**", "")

    cited: list[dict[str, Any]] = []
    lines: list[str] = []
    for line in text.split("\n"):
        pieces: list[str] = []
        end = 0
        for run in _MARKER_RUN_RE.finditer(line):
            sentence = line[end : run.start()]
            candidates: list[dict[str, Any]] = []
            for marker in _MARKER_RE.finditer(run.group(0)):
                for number in _marker_numbers(marker.group(1)):
                    for para in paras_by_number.get(number, []):
                        if para not in candidates:
                            candidates.append(para)
            chosen = _most_relevant(f"{question} {sentence}", candidates, chunks_path)
            cited.extend(para for para in chosen if para not in cited)
            tags = dict.fromkeys(f" [Para {p['para_path']}, p. {p['pages']}]" for p in chosen)
            pieces.extend([sentence, *list(tags)[:MAX_INLINE_PARAS]])
            end = run.end()
        lines.append("".join(pieces) + line[end:])
    return "\n".join(lines).strip(), cited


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
    via_mcp: bool = False,
    allow_general_rule: bool = False,
) -> dict[str, Any]:
    """Answer a rules question with NotebookLM and tie its quotes to paragraph numbers."""
    _ = (sub_questions, anchor_paras)  # NotebookLM does its own search.
    cfg = config or load_config()
    template = NOTEBOOK_PROMPT_TEMPLATE
    if allow_general_rule:
        template = template.replace("If the Directions do not", GENERAL_RULE_NOTE + "If the Directions do not")
    if cfg.notebook_focused:
        template = template.replace("If the Directions do not answer", FOCUS_NOTE + "If the Directions do not answer")
    prompt = template.replace("{question}", question.strip())
    try:
        ask = ask_notebook_mcp if via_mcp else ask_notebook
        reply = json.loads(ask(prompt, cfg))
    except NotebookError as exc:
        logger.warning("NotebookLM call failed (%s): %s", exc.reason, exc)
        return _result(user_message_for_error_reason(exc.reason), "error", exc.reason)

    paras_by_number: dict[int, list[dict[str, Any]]] = {}
    unverified: list[str] = []
    for ref in reply.get("references") or []:
        number = int(ref.get("citation_number") or 0)
        paras = match_paragraphs(str(ref.get("cited_text") or ""), chunks_path)
        if not paras:
            unverified.append(f"NotebookLM citation {number}")
            continue
        known = paras_by_number.setdefault(number, [])
        known.extend(para for para in paras if para not in known)

    answer_text, cited = cite_paragraphs(
        str(reply["answer"]), question, paras_by_number, chunks_path
    )
    chunks_used: list[dict[str, Any]] = []
    for para in cited:
        if all(para["para_path"] != used["para_path"] for used in chunks_used):
            chunks_used.append(
                {key: para[key] for key in ("para_path", "pages", "text", "section", "body_text")}
            )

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
