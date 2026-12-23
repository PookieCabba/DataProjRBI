"""Format circular paragraphs for display: full text, without the PDF's line wrapping."""

import re

# A line starting with one of these begins a new clause, so its line break is kept.
_NEW_CLAUSE_RE = re.compile(
    r"^(?:\((?:\d{1,2}[A-Z]?|[ivxl]+|[a-zA-Z]{1,2})\)\s|[•▪●–-]\s|Explanation\b|Provided\b|Note\b|FPI )"
)


def format_source_text(text: str) -> str:
    """Return the whole paragraph with wrapped lines joined and clause breaks kept."""
    paragraphs: list[str] = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        if not paragraphs or _NEW_CLAUSE_RE.match(line) or paragraphs[-1].endswith((":", ";")):
            paragraphs.append(line)
        else:
            paragraphs[-1] = f"{paragraphs[-1]} {line}"
    return "\n".join(paragraphs)
