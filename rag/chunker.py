"""Structure-aware chunker for the RBI KYC Directions 2025 circular."""

from bisect import bisect_right
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Any

DEFAULT_PAGES_PATH = Path("data/circular/pages.jsonl")
DEFAULT_CHUNKS_PATH = Path("data/circular/chunks.jsonl")
WORD_SPLIT_THRESHOLD = 330

_CHAPTER_RE = re.compile(r"^Chapter\s+[IVX]+\s*[–-]\s*(.+)$", re.IGNORECASE)
_SECTION_RE = re.compile(r"^([A-Z](?:\.\d+)?)\.\s+(.+)$|^([A-Z]\.\d+)\s+(.+)$")
_TOP_PARA_RE = re.compile(r"^(\d{1,2})\.(?!\d)\s*(.+)$")
_CLAUSE_NUM_RE = re.compile(r"^\((\d+[A-Z]?)\)\s*(.*)$")
_SUBCLAUSE_ROMAN_RE = re.compile(
    r"^\(([ivxlcdm]+(?:[a-z])?)\)\s*(.*)$", re.IGNORECASE
)
_SUBCLAUSE_ALPHA_RE = re.compile(r"^\(([a-z])\)\s*(.*)$")
_ANNEX_HEADER_RE = re.compile(
    r"^(\d+\.\d+(?:\.\d+)?|\d+[A-Z]|\d+)\.?(?!\d)\s+(.+)$"
)
_FOOTNOTE_START_RE = re.compile(
    r"^\d+\s+(?:Inserted|Substituted|Deleted|Amended|Bank may review)\b",
    re.IGNORECASE,
)
_REF_RE = re.compile(r"\bparagraphs?\s+(\d+[A-Z]?)\b", re.IGNORECASE)
_ROMAN_CHECK_RE = re.compile(r"^(?:[ivx]+[a-z]?)$", re.IGNORECASE)


@dataclass(frozen=True)
class Chunk:
    """A single structure-aware chunk ready for indexing."""

    id: str
    para_path: str
    chapter: str
    section: str
    page_start: int
    page_end: int
    annex: str | None
    defined_term: str | None
    refs: list[str]
    text: str
    embed_text: str
    body_text: str = ""


@dataclass
class _LineItem:
    page: int
    text: str


class DocumentPageIndex:
    """Full document body text built from pages.jsonl with page-boundary offsets."""

    def __init__(self, pages: list[dict[str, Any]], min_page: int = 3) -> None:
        self._page_nums: list[int] = []
        self._page_starts: list[int] = []
        self._page_ends: list[int] = []
        parts: list[str] = []
        pos = 0

        for rec in pages:
            page_num = int(rec["page"])
            if page_num < min_page:
                continue
            body_lines, _ = _split_page_footnotes(rec["clean_text"])
            norm = re.sub(
                r"\s+",
                " ",
                " ".join(line.strip() for line in body_lines if line.strip()),
            ).strip()
            start = pos
            end = pos + len(norm)
            self._page_nums.append(page_num)
            self._page_starts.append(start)
            self._page_ends.append(end)
            parts.append(norm)
            pos = end + 1

        self.full_text = " ".join(parts)
        self._cursor = 0

    def page_at_offset(self, char_offset: int) -> int:
        """Return the 1-indexed PDF page number containing ``char_offset``."""
        idx = bisect_right(self._page_starts, char_offset) - 1
        idx = max(0, min(idx, len(self._page_nums) - 1))
        return self._page_nums[idx]

    def locate_span(self, body_text: str, fallback_page: int) -> tuple[int, int]:
        """Locate ``body_text`` in ``full_text`` and return ``(page_start, page_end)``."""
        norm_body = re.sub(r"\s+", " ", body_text).strip()
        if not norm_body:
            return fallback_page, fallback_page

        pos = self.full_text.find(norm_body, self._cursor)
        if pos == -1:
            pos = self.full_text.find(norm_body)
        if pos == -1:
            # Fallback if a section/chapter heading interrupted an unsplit block:
            # match first 60 chars and last 60 chars of body_text.
            head = norm_body[:60]
            tail = norm_body[-60:]
            start_pos = self.full_text.find(head, self._cursor)
            if start_pos == -1:
                start_pos = self.full_text.find(head)
            if start_pos == -1:
                return fallback_page, fallback_page
            end_pos = self.full_text.find(tail, start_pos)
            if end_pos == -1:
                end_pos = start_pos + len(head) - 1
            else:
                end_pos = end_pos + len(tail) - 1
            self._cursor = start_pos + 1
            return self.page_at_offset(start_pos), self.page_at_offset(end_pos)

        end_pos = pos + len(norm_body) - 1
        self._cursor = pos + 1
        return self.page_at_offset(pos), self.page_at_offset(end_pos)


def _word_count(text: str) -> int:
    return len(text.split())


def _extract_refs(text: str) -> list[str]:
    """Return unique paragraph references (e.g. '28') in appearance order."""
    seen: set[str] = set()
    refs: list[str] = []
    for match in _REF_RE.finditer(text):
        ref = match.group(1)
        if ref not in seen:
            seen.add(ref)
            refs.append(ref)
    return refs


def _build_embed_text(chapter: str, section: str, para_path: str, text: str) -> str:
    sec_part = section if section else "General"
    return f"RBI KYC Directions 2025 | {chapter} | {sec_part} | Para {para_path}\n{text}"


def _make_chunk(
    index: int,
    para_path: str,
    chapter: str,
    section: str,
    page_start: int,
    page_end: int,
    annex: str | None,
    defined_term: str | None,
    text: str,
    body_text: str | None = None,
) -> Chunk:
    cleaned = text.strip()
    own_body = (body_text if body_text is not None else cleaned).strip()
    return Chunk(
        id=f"chunk_{index:04d}",
        para_path=para_path,
        chapter=chapter,
        section=section,
        page_start=page_start,
        page_end=page_end,
        annex=annex,
        defined_term=defined_term,
        refs=_extract_refs(cleaned),
        text=cleaned,
        embed_text=_build_embed_text(chapter, section, para_path, cleaned),
        body_text=own_body,
    )


def _split_page_footnotes(clean_text: str) -> tuple[list[str], list[str]]:
    """Separate body lines from bottom-of-page amendment footnote lines."""
    lines = clean_text.splitlines()
    footnote_start_idx: int | None = None
    for idx, line in enumerate(lines):
        if _FOOTNOTE_START_RE.match(line.strip()):
            if idx >= max(0, len(lines) - 10):
                footnote_start_idx = idx
                break

    if footnote_start_idx is None:
        return lines, []

    return lines[:footnote_start_idx], [
        l.strip() for l in lines[footnote_start_idx:] if l.strip()
    ]


def _extract_defined_term(first_line: str) -> str:
    """Extract the defined term name from a Para 5 definition line."""
    body = re.sub(r"^\([ivxlcdm]+[a-z]?\)\s*", "", first_line.strip(), flags=re.IGNORECASE)
    body = re.sub(r"^\d+(?=[‘'\"A-Za-z])", "", body).strip()

    quoted = re.match(r"^[‘']([^’']+)[’']", body)
    if quoted:
        return quoted.group(1).strip()

    before_delim = re.split(r"\s*(?:[:–-]|\b(?:shall|means?|refers?)\b)", body, maxsplit=1)[0]
    return before_delim.strip(" .‘’'\"")


def _split_by_regex(
    lines: list[_LineItem],
    pattern: re.Pattern[str],
    roman_only: bool = False,
) -> tuple[list[_LineItem], list[tuple[str, list[_LineItem]]]]:
    """Split ``lines`` into (lead_in_lines, [(label, clause_lines), ...])."""
    lead_in: list[_LineItem] = []
    groups: list[tuple[str, list[_LineItem]]] = []
    current_label: str | None = None
    current_lines: list[_LineItem] = []
    in_alpha_sublist = False

    for item in lines:
        stripped = item.text.strip()
        if roman_only and current_label is not None:
            alpha_m = _SUBCLAUSE_ALPHA_RE.match(stripped)
            if alpha_m and alpha_m.group(1) == "h":
                in_alpha_sublist = True

        m = pattern.match(stripped)
        if m:
            label = m.group(1)
            is_valid = not roman_only or _ROMAN_CHECK_RE.match(label) is not None
            if roman_only and in_alpha_sublist and label.lower() == "i":
                # "(i)" immediately following "(a)".."(h)" is alphabetical, not Roman.
                is_valid = False
                in_alpha_sublist = False

            if is_valid:
                if current_label is not None:
                    groups.append((current_label, current_lines))
                current_label = label
                current_lines = [item]
                in_alpha_sublist = False
                continue

        if current_label is None:
            lead_in.append(item)
        else:
            current_lines.append(item)

    if current_label is not None:
        groups.append((current_label, current_lines))

    return lead_in, groups


def _join_lines(items: list[_LineItem]) -> str:
    return "\n".join(item.text for item in items if item.text.strip()).strip()


def _chunk_para5(
    para_lines: list[_LineItem],
    chapter: str,
    section: str,
    start_index: int,
    doc_index: DocumentPageIndex,
) -> list[Chunk]:
    """Chunk Paragraph 5 (Definitions) into one chunk per defined term."""
    chunks: list[Chunk] = []
    idx = start_index
    para_lead, top_clauses = _split_by_regex(para_lines, _CLAUSE_NUM_RE)
    para_lead_text = _join_lines(para_lead)

    for clause_label, clause_lines in top_clauses:
        clause_lead, term_groups = _split_by_regex(
            clause_lines, _SUBCLAUSE_ROMAN_RE, roman_only=True
        )
        if not term_groups:
            own_body = _join_lines(clause_lines)
            full_text = f"{para_lead_text}\n{own_body}".strip()
            p_start, p_end = doc_index.locate_span(own_body, clause_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    f"5({clause_label})",
                    chapter,
                    section,
                    p_start,
                    p_end,
                    None,
                    None,
                    full_text,
                    body_text=own_body,
                )
            )
            idx += 1
            continue

        clause_lead_text = _join_lines(clause_lead)
        prefix = "\n".join(part for part in (para_lead_text, clause_lead_text) if part)
        for term_label, term_lines in term_groups:
            term_name = _extract_defined_term(term_lines[0].text)
            own_body = _join_lines(term_lines)
            full_text = f"{prefix}\n{own_body}".strip()
            p_start, p_end = doc_index.locate_span(own_body, term_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    f"5({clause_label})({term_label})",
                    chapter,
                    section,
                    p_start,
                    p_end,
                    None,
                    term_name or None,
                    full_text,
                    body_text=own_body,
                )
            )
            idx += 1

    return chunks


def _chunk_standard_paragraph(
    para_num: int,
    para_lines: list[_LineItem],
    chapter: str,
    section: str,
    start_index: int,
    doc_index: DocumentPageIndex,
) -> list[Chunk]:
    """Chunk a standard numbered paragraph, splitting at (1) then (i)/(a) if > ~330 words."""
    full_text = _join_lines(para_lines)
    fallback_page = para_lines[0].page

    if _word_count(full_text) <= WORD_SPLIT_THRESHOLD:
        p_start, p_end = doc_index.locate_span(full_text, fallback_page)
        return [
            _make_chunk(
                start_index,
                str(para_num),
                chapter,
                section,
                p_start,
                p_end,
                None,
                None,
                full_text,
                body_text=full_text,
            )
        ]

    para_lead, clauses = _split_by_regex(para_lines, _CLAUSE_NUM_RE)
    if not clauses:
        p_start, p_end = doc_index.locate_span(full_text, fallback_page)
        return [
            _make_chunk(
                start_index,
                str(para_num),
                chapter,
                section,
                p_start,
                p_end,
                None,
                None,
                full_text,
                body_text=full_text,
            )
        ]

    chunks: list[Chunk] = []
    idx = start_index
    para_lead_text = _join_lines(para_lead)

    for c_label, c_lines in clauses:
        c_body = _join_lines(c_lines)
        c_full = f"{para_lead_text}\n{c_body}".strip() if para_lead_text else c_body

        if _word_count(c_full) <= WORD_SPLIT_THRESHOLD:
            c_start, c_end = doc_index.locate_span(c_body, c_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    f"{para_num}({c_label})",
                    chapter,
                    section,
                    c_start,
                    c_end,
                    None,
                    None,
                    c_full,
                    body_text=c_body,
                )
            )
            idx += 1
            continue

        c_lead, subclauses = _split_by_regex(c_lines, _SUBCLAUSE_ROMAN_RE, roman_only=True)
        if not subclauses:
            c_lead, subclauses = _split_by_regex(c_lines, _SUBCLAUSE_ALPHA_RE)

        if not subclauses:
            c_start, c_end = doc_index.locate_span(c_body, c_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    f"{para_num}({c_label})",
                    chapter,
                    section,
                    c_start,
                    c_end,
                    None,
                    None,
                    c_full,
                    body_text=c_body,
                )
            )
            idx += 1
            continue

        c_lead_text = _join_lines(c_lead)
        prefix = "\n".join(part for part in (para_lead_text, c_lead_text) if part)
        for s_label, s_lines in subclauses:
            s_body = _join_lines(s_lines)
            s_full = f"{prefix}\n{s_body}".strip()
            s_start, s_end = doc_index.locate_span(s_body, s_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    f"{para_num}({c_label})({s_label})",
                    chapter,
                    section,
                    s_start,
                    s_end,
                    None,
                    None,
                    s_full,
                    body_text=s_body,
                )
            )
            idx += 1

    return chunks


def _chunk_annex(
    pages: list[dict[str, Any]],
    annex_name: str,
    start_index: int,
    doc_index: DocumentPageIndex,
) -> list[Chunk]:
    """Chunk Annex-I or Annex-II using decimal/alphanumeric section numbering."""
    sections: list[tuple[str, list[_LineItem]]] = []
    current_label = "Header"
    current_lines: list[_LineItem] = []

    for rec in pages:
        page_num = int(rec["page"])
        body_lines, _ = _split_page_footnotes(rec["clean_text"])
        for raw_line in body_lines:
            stripped = raw_line.strip()
            if not stripped:
                continue
            m = _ANNEX_HEADER_RE.match(stripped)
            if (m and "." in m.group(1)) or (m and m.group(1).endswith("A")):
                if current_lines:
                    sections.append((current_label, current_lines))
                current_label = m.group(1)
                current_lines = [_LineItem(page=page_num, text=raw_line)]
            elif re.match(r"^(\d{1,2})\.\s+[A-Z]", stripped) and len(stripped) > 15:
                if current_lines:
                    sections.append((current_label, current_lines))
                current_label = stripped.split(".", 1)[0]
                current_lines = [_LineItem(page=page_num, text=raw_line)]
            else:
                current_lines.append(_LineItem(page=page_num, text=raw_line))

    if current_lines:
        sections.append((current_label, current_lines))

    chunks: list[Chunk] = []
    idx = start_index
    for label, sec_lines in sections:
        full_text = _join_lines(sec_lines)
        para_path = f"{annex_name} {label}"

        if _word_count(full_text) <= WORD_SPLIT_THRESHOLD:
            p_start, p_end = doc_index.locate_span(full_text, sec_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    para_path,
                    annex_name,
                    "",
                    p_start,
                    p_end,
                    annex_name,
                    None,
                    full_text,
                    body_text=full_text,
                )
            )
            idx += 1
            continue

        lead, subclauses = _split_by_regex(sec_lines, _SUBCLAUSE_ROMAN_RE, roman_only=True)
        if not subclauses:
            p_start, p_end = doc_index.locate_span(full_text, sec_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    para_path,
                    annex_name,
                    "",
                    p_start,
                    p_end,
                    annex_name,
                    None,
                    full_text,
                    body_text=full_text,
                )
            )
            idx += 1
            continue

        lead_text = _join_lines(lead)
        for s_label, s_lines in subclauses:
            s_body = _join_lines(s_lines)
            s_text = f"{lead_text}\n{s_body}".strip() if lead_text else s_body
            s_start, s_end = doc_index.locate_span(s_body, s_lines[0].page)
            chunks.append(
                _make_chunk(
                    idx,
                    f"{para_path}({s_label})",
                    annex_name,
                    "",
                    s_start,
                    s_end,
                    annex_name,
                    None,
                    s_text,
                    body_text=s_body,
                )
            )
            idx += 1

    return chunks


def _attach_footnotes(chunks: list[Chunk], page_footnotes: dict[int, list[str]]) -> list[Chunk]:
    """Append each page's bottom amendment footnotes to the last chunk covering that page."""
    if not page_footnotes:
        return chunks

    updated = list(chunks)
    for page_num, notes in sorted(page_footnotes.items()):
        if not notes:
            continue
        target_idx: int | None = None
        for idx, chunk in enumerate(updated):
            if chunk.page_start <= page_num <= chunk.page_end:
                target_idx = idx
        if target_idx is None:
            continue
        c = updated[target_idx]
        footnote_block = "\n".join(notes)
        new_text = f"{c.text}\n{footnote_block}"
        updated[target_idx] = Chunk(
            id=c.id,
            para_path=c.para_path,
            chapter=c.chapter,
            section=c.section,
            page_start=c.page_start,
            page_end=c.page_end,
            annex=c.annex,
            defined_term=c.defined_term,
            refs=_extract_refs(new_text),
            text=new_text,
            embed_text=_build_embed_text(c.chapter, c.section, c.para_path, new_text),
            body_text=c.body_text,
        )
    return updated


def build_chunks(
    pages_path: Path | str = DEFAULT_PAGES_PATH,
    output_path: Path | str = DEFAULT_CHUNKS_PATH,
) -> tuple[list[Chunk], list[int]]:
    """Read ``pages.jsonl``, parse structure, validate 1..83, and write ``chunks.jsonl``."""
    pages: list[dict[str, Any]] = []
    with Path(pages_path).open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                pages.append(json.loads(line))

    doc_index = DocumentPageIndex(pages, min_page=3)
    chunks: list[Chunk] = []
    page_footnotes: dict[int, list[str]] = {}
    idx = 1

    # Page 3: Introduction
    intro_pages = [p for p in pages if p["page"] == 3]
    if intro_pages:
        intro_text = intro_pages[0]["clean_text"].strip()
        p_start, p_end = doc_index.locate_span(intro_text, 3)
        chunks.append(
            _make_chunk(
                idx,
                "Introduction",
                "Introduction",
                "",
                p_start,
                p_end,
                None,
                None,
                intro_text,
                body_text=intro_text,
            )
        )
        idx += 1

    # Pages 4-76: Chapters I-XI (Paragraphs 1..83)
    chapter = "Chapter I – Preliminary"
    section = ""
    parsed_paras: list[tuple[int, str, str, list[_LineItem]]] = []
    current_para_num: int | None = None
    current_chapter = chapter
    current_section = section
    current_lines: list[_LineItem] = []

    for rec in pages:
        page_num = int(rec["page"])
        if not (4 <= page_num <= 76):
            continue

        body_lines, footnotes = _split_page_footnotes(rec["clean_text"])
        if footnotes:
            page_footnotes[page_num] = footnotes

        idx_line = 0
        while idx_line < len(body_lines):
            raw_line = body_lines[idx_line]
            idx_line += 1
            stripped = raw_line.strip()
            if not stripped:
                continue

            if _CHAPTER_RE.match(stripped):
                if stripped.endswith(("-", "–")) and idx_line < len(body_lines):
                    next_stripped = body_lines[idx_line].strip()
                    if (
                        next_stripped
                        and not _TOP_PARA_RE.match(next_stripped)
                        and not _SECTION_RE.match(next_stripped)
                    ):
                        stripped = f"{stripped} {next_stripped}"
                        idx_line += 1
                chapter = stripped
                section = ""
                continue

            sec_match = _SECTION_RE.match(stripped)
            if sec_match and not _TOP_PARA_RE.match(stripped):
                section = stripped
                continue

            para_match = _TOP_PARA_RE.match(stripped)
            if para_match:
                if current_para_num is not None:
                    parsed_paras.append(
                        (current_para_num, current_chapter, current_section, current_lines)
                    )
                current_para_num = int(para_match.group(1))
                current_chapter = chapter
                current_section = section
                current_lines = [_LineItem(page=page_num, text=raw_line)]
                continue

            if current_para_num is not None:
                current_lines.append(_LineItem(page=page_num, text=raw_line))

    if current_para_num is not None:
        parsed_paras.append((current_para_num, current_chapter, current_section, current_lines))

    found_numbers = [p[0] for p in parsed_paras]
    if found_numbers != list(range(1, 84)):
        raise ValueError(
            f"Expected paragraphs 1..83 in order, got {len(found_numbers)} items: {found_numbers[:15]}..."
        )

    for para_num, para_chap, para_sec, para_lines in parsed_paras:
        if para_num == 5:
            para_chunks = _chunk_para5(para_lines, para_chap, para_sec, idx, doc_index)
        else:
            para_chunks = _chunk_standard_paragraph(
                para_num, para_lines, para_chap, para_sec, idx, doc_index
            )
        chunks.extend(para_chunks)
        idx += len(para_chunks)

    # Pages 77-90: Annex-I, Pages 91-103: Annex-II
    annex1_pages = [p for p in pages if 77 <= p["page"] <= 90]
    annex1_chunks = _chunk_annex(annex1_pages, "Annex-I", idx, doc_index)
    chunks.extend(annex1_chunks)
    idx += len(annex1_chunks)

    annex2_pages = [p for p in pages if 91 <= p["page"] <= 103]
    annex2_chunks = _chunk_annex(annex2_pages, "Annex-II", idx, doc_index)
    chunks.extend(annex2_chunks)

    chunks = _attach_footnotes(chunks, page_footnotes)

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("w", encoding="utf-8") as fh:
        for chunk in chunks:
            fh.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")

    return chunks, found_numbers


if __name__ == "__main__":
    all_chunks, seq = build_chunks()
    word_counts = [_word_count(c.text) for c in all_chunks]
    over_500 = [(c.para_path, _word_count(c.text)) for c in all_chunks if _word_count(c.text) > 500]

    print(f"Total chunks: {len(all_chunks)}")
    print(f"Paragraph sequence check (1..83): {'PASS' if seq == list(range(1, 84)) else 'FAIL'}")
    print(
        "Word-count distribution: "
        f"min={min(word_counts)}, median={sorted(word_counts)[len(word_counts)//2]}, "
        f"max={max(word_counts)}"
    )
    print(f"Chunks over 500 words ({len(over_500)}): {over_500}")
