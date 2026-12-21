"""Static linter for the Karpathy-style LLM Wiki under ``wiki/``.

Validates (pure Python, no LLM calls):
1. YAML frontmatter is present and valid on every wiki page.
2. Every Markdown link and ``related`` link resolves to an existing file.
3. No orphan wiki pages (every page is reachable / linked from the wiki).
4. Every cited Para path (frontmatter ``sources`` and inline citations) exists
   in the RAG chunk store (``data/circular/chunks.jsonl``).
5. ``wiki/index.md`` lists every wiki page and nothing else.

Exits with status code 0 when clean, or 1 if any issue is found.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
from pathlib import Path
import re
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WIKI_DIR = ROOT / "wiki"
DEFAULT_CHUNKS_PATH = ROOT / "data" / "circular" / "chunks.jsonl"

VALID_PAGE_TYPES = frozenset({"topic", "data", "answer", "source-summary"})
META_FILES = frozenset({"AGENTS.md", "index.md", "log.md"})
REQUIRED_FIELDS = ("title", "type", "summary", "sources", "related", "updated")

_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_INLINE_CITATION_RE = re.compile(
    r"\[([^\[\]]+?),\s*pp?\.\s*\d+(?:\s*[-–]\s*\d+)?\](?!\()"
)
_BARE_PARA_CITATION_RE = re.compile(r"\[(Para\s+[^\[\],]+?)\](?!\()")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PARA_PREFIX_RE = re.compile(r"^para\s+", re.IGNORECASE)


def load_valid_para_paths(chunks_path: Path) -> set[str]:
    """Load the set of valid ``para_path`` values from ``chunks.jsonl``."""
    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunk store not found: {chunks_path}")
    paths: set[str] = set()
    with chunks_path.open("r", encoding="utf-8") as fh:
        for lineno, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON on line {lineno} of {chunks_path}: {exc}"
                ) from exc
            para_path = str(record.get("para_path", "")).strip()
            if para_path:
                paths.add(para_path)
    return paths


def normalize_para_path(raw: str) -> str:
    """Normalize a citation path like ``'Para 42(1)'`` to ``'42(1)'``."""
    cleaned = raw.strip()
    return _PARA_PREFIX_RE.sub("", cleaned).strip()


def _strip_code(text: str) -> str:
    """Remove fenced code blocks and inline code spans before scanning text."""
    without_fences = _FENCED_CODE_RE.sub("", text)
    return _INLINE_CODE_RE.sub("", without_fences)


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    """Parse leading YAML frontmatter from Markdown text.

    Returns ``(frontmatter_dict, body, error_message)``.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, "missing YAML frontmatter opening '---'"

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, text, "unterminated YAML frontmatter (missing closing '---')"

    raw_yaml = "\n".join(lines[1:end_idx])
    body = "\n".join(lines[end_idx + 1 :])
    try:
        parsed = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        return None, body, f"invalid YAML frontmatter: {exc}"

    if not isinstance(parsed, dict):
        return None, body, "YAML frontmatter must be a mapping"

    return parsed, body, None


def _is_valid_date(value: Any) -> bool:
    if isinstance(value, datetime):
        return False
    if isinstance(value, date):
        return True
    if isinstance(value, str) and _ISO_DATE_RE.match(value.strip()):
        try:
            date.fromisoformat(value.strip())
            return True
        except ValueError:
            return False
    return False


def _is_external_or_anchor(target: str) -> bool:
    lower = target.lower()
    return (
        lower.startswith("http://")
        or lower.startswith("https://")
        or lower.startswith("mailto:")
        or target.startswith("#")
    )


def _extract_related_target(entry: str) -> str:
    """Extract a file path from a ``related`` entry (plain path or Markdown link)."""
    match = _MD_LINK_RE.fullmatch(entry.strip())
    if match:
        return match.group(2).strip()
    return entry.strip()


def _resolve_wiki_link(
    target: str,
    source_file: Path,
    wiki_dir: Path,
    allow_wiki_root_fallback: bool = False,
) -> Path | None:
    """Resolve a relative link target to a path inside ``wiki_dir`` if it exists."""
    path_part = target.split("#", 1)[0].strip()
    if not path_part:
        return source_file.resolve()

    wiki_root = wiki_dir.resolve()
    candidates: list[Path] = [(source_file.parent / path_part).resolve()]
    if allow_wiki_root_fallback and not path_part.startswith((".", "/")):
        candidates.append((wiki_root / path_part).resolve())

    for candidate in candidates:
        try:
            candidate.relative_to(wiki_root)
        except ValueError:
            continue
        if candidate.is_file():
            return candidate
    return None


def _discover_content_pages(wiki_dir: Path) -> list[Path]:
    """Return sorted list of all wiki content Markdown files."""
    wiki_root = wiki_dir.resolve()
    pages: list[Path] = []
    for md_file in sorted(wiki_root.rglob("*.md")):
        rel = md_file.relative_to(wiki_root)
        if len(rel.parts) == 1 and rel.name in META_FILES:
            continue
        pages.append(md_file)
    return pages


def _validate_frontmatter(
    fm: dict[str, Any],
    rel_path: str,
) -> list[str]:
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in fm:
            errors.append(f"{rel_path}: missing required frontmatter field '{field}'")

    if "title" in fm:
        if not isinstance(fm["title"], str) or not fm["title"].strip():
            errors.append(f"{rel_path}: frontmatter 'title' must be a non-empty string")

    if "type" in fm:
        if not isinstance(fm["type"], str) or fm["type"] not in VALID_PAGE_TYPES:
            errors.append(
                f"{rel_path}: frontmatter 'type' must be one of "
                f"{sorted(VALID_PAGE_TYPES)}, got {fm['type']!r}"
            )

    if "summary" in fm:
        summary = fm["summary"]
        if not isinstance(summary, str) or not summary.strip():
            errors.append(f"{rel_path}: frontmatter 'summary' must be a non-empty string")
        elif "\n" in summary.strip() or "\r" in summary.strip():
            errors.append(f"{rel_path}: frontmatter 'summary' must be a single line")

    if "sources" in fm:
        sources = fm["sources"]
        if not isinstance(sources, list) or len(sources) == 0:
            errors.append(
                f"{rel_path}: frontmatter 'sources' must be a non-empty list of Para paths"
            )
        elif any(not isinstance(s, str) or not s.strip() for s in sources):
            errors.append(
                f"{rel_path}: every entry in frontmatter 'sources' must be a non-empty string"
            )

    if "related" in fm:
        related = fm["related"]
        if not isinstance(related, list) or any(
            not isinstance(r, str) or not r.strip() for r in related
        ):
            errors.append(
                f"{rel_path}: frontmatter 'related' must be a list of non-empty page link strings"
            )

    if "updated" in fm and not _is_valid_date(fm["updated"]):
        errors.append(
            f"{rel_path}: frontmatter 'updated' must be a valid YYYY-MM-DD date, got {fm['updated']!r}"
        )

    return errors


def lint_wiki(
    wiki_dir: Path = DEFAULT_WIKI_DIR,
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
) -> list[str]:
    """Run all wiki lint checks and return a list of error messages (empty = pass)."""
    errors: list[str] = []
    wiki_root = wiki_dir.resolve()

    if not wiki_root.is_dir():
        return [f"Wiki directory not found: {wiki_dir}"]

    try:
        valid_para_paths = load_valid_para_paths(chunks_path)
    except (FileNotFoundError, ValueError) as exc:
        return [str(exc)]

    content_pages = _discover_content_pages(wiki_root)
    content_page_set = {p.resolve() for p in content_pages}

    # Track inbound links to content pages from index.md and other content pages.
    inbound_links: dict[Path, set[Path]] = {p: set() for p in content_page_set}

    # 1. Inspect index.md: links must resolve, and index.md must list every page and nothing else.
    index_path = wiki_root / "index.md"
    indexed_pages: set[Path] = set()
    if not index_path.is_file():
        errors.append("index.md: missing required wiki/index.md")
    else:
        index_text = _strip_code(index_path.read_text(encoding="utf-8"))
        seen_in_index: set[Path] = set()
        for _label, target in _MD_LINK_RE.findall(index_text):
            if _is_external_or_anchor(target):
                continue
            resolved = _resolve_wiki_link(target, index_path, wiki_root)
            if resolved is None:
                errors.append(f"index.md: broken link target '{target}'")
                continue
            rel_target = resolved.relative_to(wiki_root)
            if len(rel_target.parts) == 1 and rel_target.name in META_FILES:
                continue
            if resolved not in content_page_set:
                errors.append(
                    f"index.md: lists non-page file '{rel_target.as_posix()}'"
                )
                continue
            if resolved in seen_in_index:
                errors.append(
                    f"index.md: duplicate listing for '{rel_target.as_posix()}'"
                )
            seen_in_index.add(resolved)
            indexed_pages.add(resolved)
            inbound_links[resolved].add(index_path.resolve())

    # 2. Check links in log.md if present.
    log_path = wiki_root / "log.md"
    if log_path.is_file():
        log_text = _strip_code(log_path.read_text(encoding="utf-8"))
        for _label, target in _MD_LINK_RE.findall(log_text):
            if _is_external_or_anchor(target):
                continue
            if _resolve_wiki_link(target, log_path, wiki_root) is None:
                errors.append(f"log.md: broken link target '{target}'")

    # 3. Validate each content page: frontmatter, links, citations.
    for page in content_pages:
        rel_path = page.relative_to(wiki_root).as_posix()
        text = page.read_text(encoding="utf-8")
        fm, body, fm_err = parse_frontmatter(text)
        if fm_err is not None or fm is None:
            errors.append(f"{rel_path}: {fm_err}")
        else:
            errors.extend(_validate_frontmatter(fm, rel_path))

            # Validate frontmatter sources against chunk store.
            sources = fm.get("sources")
            if isinstance(sources, list):
                for src in sources:
                    if not isinstance(src, str) or not src.strip():
                        continue
                    norm = normalize_para_path(src)
                    if norm not in valid_para_paths:
                        errors.append(
                            f"{rel_path}: frontmatter source '{src}' "
                            f"(normalized '{norm}') not found in chunk store"
                        )

            # Validate frontmatter related links.
            related = fm.get("related")
            if isinstance(related, list):
                for entry in related:
                    if not isinstance(entry, str) or not entry.strip():
                        continue
                    target = _extract_related_target(entry)
                    if _is_external_or_anchor(target):
                        errors.append(
                            f"{rel_path}: related link '{entry}' must point to a local wiki page"
                        )
                        continue
                    resolved = _resolve_wiki_link(
                        target, page, wiki_root, allow_wiki_root_fallback=True
                    )
                    if resolved is None:
                        errors.append(
                            f"{rel_path}: broken related link '{entry}'"
                        )
                    elif resolved in content_page_set and resolved != page.resolve():
                        inbound_links[resolved].add(page.resolve())

        # Scan body (excluding code spans/fences) for Markdown links and Para citations.
        clean_body = _strip_code(body)
        for _label, target in _MD_LINK_RE.findall(clean_body):
            if _is_external_or_anchor(target):
                continue
            resolved = _resolve_wiki_link(target, page, wiki_root)
            if resolved is None:
                errors.append(f"{rel_path}: broken link target '{target}'")
            elif resolved in content_page_set and resolved != page.resolve():
                inbound_links[resolved].add(page.resolve())

        for cited_ref in _INLINE_CITATION_RE.findall(clean_body):
            norm = normalize_para_path(cited_ref)
            if norm not in valid_para_paths:
                errors.append(
                    f"{rel_path}: cited Para path '{cited_ref.strip()}' "
                    f"(normalized '{norm}') not found in chunk store"
                )

        for bare_ref in _BARE_PARA_CITATION_RE.findall(clean_body):
            norm = normalize_para_path(bare_ref)
            if norm not in valid_para_paths:
                errors.append(
                    f"{rel_path}: cited Para path '{bare_ref.strip()}' "
                    f"(normalized '{norm}') not found in chunk store"
                )

    # 4. Check index completeness (every content page must be listed in index.md).
    if index_path.is_file():
        missing_from_index = sorted(content_page_set - indexed_pages)
        for page in missing_from_index:
            rel_path = page.relative_to(wiki_root).as_posix()
            errors.append(f"index.md: missing listing for page '{rel_path}'")

    # 5. Check for orphan pages (no inbound links from index.md or any other page).
    for page in sorted(content_page_set):
        if not inbound_links[page]:
            rel_path = page.relative_to(wiki_root).as_posix()
            errors.append(f"{rel_path}: orphan page (no inbound links)")

    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for linting the wiki."""
    parser = argparse.ArgumentParser(
        description="Lint wiki pages, links, citations, and index.md consistency."
    )
    parser.add_argument(
        "--wiki",
        type=Path,
        default=DEFAULT_WIKI_DIR,
        help=f"Path to wiki directory (default: {DEFAULT_WIKI_DIR})",
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=DEFAULT_CHUNKS_PATH,
        help=f"Path to chunks.jsonl (default: {DEFAULT_CHUNKS_PATH})",
    )
    args = parser.parse_args(argv)

    errors = lint_wiki(wiki_dir=args.wiki, chunks_path=args.chunks)
    if errors:
        print(f"Wiki lint failed with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        return 1

    page_count = len(_discover_content_pages(args.wiki))
    print(f"Wiki lint passed ({page_count} page(s) checked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
