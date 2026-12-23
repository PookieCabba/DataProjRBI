"""File a good rules answer back into the wiki as an ``answers/`` page (no LLM calls)."""

from __future__ import annotations

from datetime import date
import hashlib
from pathlib import Path
import re
import threading
from typing import Any

import yaml

from chat import wiki_answerer
from scripts.wiki_lint import lint_wiki

MAX_TITLE_CHARS = 110
MAX_SLUG_CHARS = 60
MAX_EXCERPT_CHARS = 1200
NO_PAGES_MARKER = "_No pages yet._"
ANSWERS_HEADING_RE = re.compile(r"^## Answers\b.*$", re.MULTILINE)
NEXT_HEADING_RE = re.compile(r"^## ", re.MULTILINE)
TABLE_HEADER = "| Page | Summary | Sources |\n| --- | --- | --- |"
_BRACKET_RE = re.compile(r"\[([^\[\]]*)\]")
_SINGLE_CITE_RE = re.compile(r"^([^,;\[\]]+),\s*pp?\.\s*\d+(?:\s*[-–]\s*\d+)?$")
_PARA_PREFIX_RE = re.compile(r"^para\s+", re.IGNORECASE)
_CITE_WORD_RE = re.compile(r"\bparas?\b|\bpp?\.\s*\d|\bannex", re.IGNORECASE)

_write_lock = threading.Lock()


class WikiSaveError(ValueError):
    """Raised when an answer cannot be filed into the wiki."""


def _one_line(text: str) -> str:
    """Collapse whitespace and swap square brackets, which would look like links or citations."""
    return " ".join(str(text).split()).replace("[", "(").replace("]", ")")


def _shorten(text: str, limit: int) -> str:
    """Cut ``text`` at a word boundary so that it is at most ``limit`` characters."""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def _source_label(para_path: str) -> str:
    """Return ``'Para 42(1)'`` for numbered paras and the bare path for the rest."""
    return f"Para {para_path}" if para_path[:1].isdigit() else para_path


def _citation(para_path: str, pages: str) -> str:
    """Return an inline citation such as ``[Para 42(3)(ii), pp. 42-43]``."""
    prefix = "pp." if re.search(r"[-–]", pages) else "p."
    return f"[{_source_label(para_path)}, {prefix} {pages}]"


def answer_page_path(question: str) -> str:
    """Return the wiki-relative page path for ``question`` (same question, same path)."""
    normalized = " ".join(question.lower().split())
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")[:MAX_SLUG_CHARS].strip("-")
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:8]
    return f"answers/{slug or 'answer'}-{digest}.md"


def _clean_answer(answer: str, citations: list[dict[str, str]]) -> str:
    """Keep only verified inline citations; add all of them at the end if none is left."""
    allowed = {c["para_path"] for c in citations}
    kept = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal kept
        inner = match.group(1).strip()
        single = _SINGLE_CITE_RE.match(inner)
        if single and _PARA_PREFIX_RE.sub("", single.group(1).strip()) in allowed:
            kept += 1
            return f"[{inner}]"
        if _CITE_WORD_RE.search(inner):
            return ""
        return f"({inner})"

    text = _BRACKET_RE.sub(_replace, answer)
    lines = [re.sub(r"^\s*#+\s*", "", line).rstrip() for line in text.splitlines()]
    text = re.sub(r"[ \t]+([.,;])", r"\1", "\n".join(lines)).strip()
    if kept == 0:
        text += " " + " ".join(_citation(c["para_path"], c["pages"]) for c in citations)
    return text


def _render_page(
    question: str,
    answer: str,
    citations: list[dict[str, str]],
    chunk_index: dict[str, dict[str, Any]],
    related: list[str],
    today: date,
) -> tuple[str, str, str]:
    """Return ``(title, summary, page_text)`` for an answer page."""
    clean_question = _one_line(question)
    title = _shorten(clean_question, MAX_TITLE_CHARS)
    paras = ", ".join(_source_label(c["para_path"]) for c in citations)
    summary = f"Saved answer to: {title} (from {paras})"
    frontmatter = yaml.safe_dump(
        {
            "title": title,
            "type": "answer",
            "summary": summary,
            "sources": [_source_label(c["para_path"]) for c in citations],
            "related": related,
            "updated": today.isoformat(),
        },
        sort_keys=False,
        allow_unicode=True,
        width=10_000,
    ).strip()
    provisions = "\n".join(
        f"- {_shorten(_one_line(chunk_index[c['para_path']].get('text', '')), MAX_EXCERPT_CHARS)} "
        f"{_citation(c['para_path'], c['pages'])}"
        for c in citations
    )
    sources = "\n".join(f"- {_citation(c['para_path'], c['pages'])}" for c in citations)
    page = (
        f"---\n{frontmatter}\n---\n\n"
        f"# {title}\n\n"
        f"## Question\n\n{clean_question}\n\n"
        f"## Direct Answer\n\n{_clean_answer(answer, citations)}\n\n"
        f"## Supporting Provisions\n\n{provisions}\n\n"
        f"## Sources\n\n{sources}\n"
    )
    return title, summary, page


def _add_index_row(index_text: str, row: str) -> str:
    """Add ``row`` to the table in the ``## Answers`` section of ``index.md``."""
    heading = ANSWERS_HEADING_RE.search(index_text)
    if heading is None:
        raise WikiSaveError("wiki/index.md has no '## Answers' section.")
    following = NEXT_HEADING_RE.search(index_text, heading.end())
    end = following.start() if following else len(index_text)
    body = index_text[heading.end() : end].replace(NO_PAGES_MARKER, "").strip()
    if not body:
        body = TABLE_HEADER
    tail = index_text[end:]
    return f"{index_text[: heading.end()]}\n\n{body}\n{row}\n" + (f"\n{tail}" if tail else "")


def save_answer_page(
    question: str,
    answer: str,
    cited_paras: list[str],
    related_pages: list[str] | None = None,
    wiki_dir: Path | str | None = None,
    chunks_path: Path | str | None = None,
    today: date | None = None,
) -> dict[str, str]:
    """Write one answer page plus its index row and log entry, or change nothing at all.

    Returns ``{"status": "saved" | "already_saved", "path": ..., "title": ...}``.
    Raises ``WikiSaveError`` if the answer has no verified source or the wiki lint finds a problem.
    """
    root = Path(wiki_dir if wiki_dir is not None else wiki_answerer.DEFAULT_WIKI_DIR)
    chunks = Path(chunks_path if chunks_path is not None else wiki_answerer.DEFAULT_CHUNKS_PATH)
    day = today or date.today()
    if not question.strip() or not answer.strip():
        raise WikiSaveError("Question and answer must not be empty.")

    chunk_index = wiki_answerer._load_chunk_store_index(chunks_path=chunks)
    citations = [
        {"para_path": para, "pages": str(chunk_index[para].get("pages") or "")}
        for para in dict.fromkeys(cited_paras)
        if para in chunk_index and chunk_index[para].get("pages")
    ]
    if not citations:
        raise WikiSaveError("The answer has no verified citation, so it cannot be saved.")

    rel_path = answer_page_path(question)
    page_path = root / rel_path
    index_path = root / "index.md"
    log_path = root / "log.md"
    related = [
        page
        for page in dict.fromkeys(related_pages or [])
        if not page.startswith("answers/") and (root / page).is_file()
    ]
    title, summary, page_text = _render_page(
        question, answer, citations, chunk_index, related, day
    )

    with _write_lock:
        if page_path.exists():
            return {"status": "already_saved", "path": rel_path, "title": title}

        old_index = index_path.read_text(encoding="utf-8")
        old_log = log_path.read_text(encoding="utf-8")
        cell = summary.replace("|", "\\|")
        label = title.replace("|", "\\|")
        new_index = _add_index_row(old_index, f"| [{label}]({rel_path}) | {cell} | {len(citations)} |")
        new_log = (
            f"{old_log.rstrip()}\n\n## [{day.isoformat()}] ingest | {title}\n\n"
            f"- Saved answer page [{rel_path}]({rel_path}) from the chat.\n"
        )
        errors_before = set(lint_wiki(wiki_dir=root, chunks_path=chunks))
        try:
            page_path.parent.mkdir(parents=True, exist_ok=True)
            page_path.write_text(page_text, encoding="utf-8")
            index_path.write_text(new_index, encoding="utf-8")
            log_path.write_text(new_log, encoding="utf-8")
            new_errors = [
                e for e in lint_wiki(wiki_dir=root, chunks_path=chunks) if e not in errors_before
            ]
            if new_errors:
                raise WikiSaveError(f"Wiki lint rejected the page: {new_errors[0]}")
        except Exception:
            page_path.unlink(missing_ok=True)
            index_path.write_text(old_index, encoding="utf-8")
            log_path.write_text(old_log, encoding="utf-8")
            raise

    return {"status": "saved", "path": rel_path, "title": title}
