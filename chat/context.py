"""Compact per-turn conversation context with hard token budget."""

from dataclasses import dataclass, field
import math
import os
import re
from typing import Any

CONTEXT_TURNS = int(os.getenv("CONTEXT_TURNS", "3"))
CONTEXT_MAX_TOKENS = int(os.getenv("CONTEXT_MAX_TOKENS", "700"))
MAX_GIST_CHARS = 200
MAX_SUBJECT_WORDS = 15
MAX_OLDER_SUMMARY_WORDS = 80

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_PARA_NUM_RE = re.compile(r"(\d+)")


def estimate_tokens(text: str) -> int:
    """Estimate token count using ``ceil(len(text) / 4)``."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def extract_answer_gist(answer_text: str, max_chars: int = MAX_GIST_CHARS) -> str:
    """Return the first sentence of ``answer_text`` capped at ``max_chars``."""
    cleaned = " ".join(answer_text.strip().split())
    if not cleaned:
        return ""
    parts = _SENTENCE_SPLIT_RE.split(cleaned, maxsplit=1)
    first_sentence = parts[0].strip()
    if len(first_sentence) <= max_chars:
        return first_sentence
    return first_sentence[: max_chars - 3].rstrip() + "..."


def extract_top_level_para(para_path: str) -> str:
    """Extract the top-level paragraph number from a para_path (e.g. '42(1)' -> '42')."""
    match = _PARA_NUM_RE.search(str(para_path))
    return match.group(1) if match else ""


@dataclass
class SessionContext:
    """Compact conversation state for a single chat session."""

    recent_turns: list[dict[str, Any]] = field(default_factory=list)
    topic_state: dict[str, Any] = field(
        default_factory=lambda: {
            "subject": "",
            "anchor_paras": [],
            "last_route": None,
            "last_sql_ref": None,
        }
    )
    older_summary_items: list[str] = field(default_factory=list)
    older_summary: str = ""

    def copy(self) -> "SessionContext":
        """Return a deep-enough copy for safe read-only use outside the lock."""
        return SessionContext(
            recent_turns=[dict(t) for t in self.recent_turns],
            topic_state={
                "subject": self.topic_state.get("subject", ""),
                "anchor_paras": list(self.topic_state.get("anchor_paras", [])),
                "last_route": self.topic_state.get("last_route"),
                "last_sql_ref": self.topic_state.get("last_sql_ref"),
            },
            older_summary_items=list(self.older_summary_items),
            older_summary=self.older_summary,
        )


def _fold_older_summary(items: list[str], max_words: int = MAX_OLDER_SUMMARY_WORDS) -> str:
    """Drop oldest items until total word count is <= ``max_words``."""
    while items:
        joined = " ; ".join(items)
        words = joined.split()
        if len(words) <= max_words:
            return joined
        if len(items) == 1:
            return " ".join(words[:max_words])
        items.pop(0)
    return ""


def _collect_anchor_paras(turns: list[dict[str, Any]], is_new_topic: bool) -> list[str]:
    """Collect unique top-level paragraph numbers from the last 2 turns (or last 1 if new topic)."""
    window = turns[-1:] if is_new_topic else turns[-2:]
    anchors: list[str] = []
    for turn in window:
        for raw_para in turn.get("cited_paras", []):
            top = extract_top_level_para(raw_para)
            if top and top not in anchors:
                anchors.append(top)
    return anchors


def update_session_context(
    ctx: SessionContext,
    user_message: str,
    standalone_question: str,
    route: str,
    answer_text: str,
    cited_paras: list[str] | None = None,
    coverage: str = "full",
    sql: str | None = None,
    is_new_topic: bool = False,
    max_turns: int = CONTEXT_TURNS,
) -> SessionContext:
    """Update ``ctx`` in place after a completed turn and return it."""
    turn = {
        "user_message": " ".join(user_message.strip().split()),
        "standalone_question": " ".join(standalone_question.strip().split()),
        "route": route,
        "answer_gist": extract_answer_gist(answer_text, max_chars=MAX_GIST_CHARS),
        "cited_paras": list(cited_paras or []),
        "coverage": coverage,
    }
    ctx.recent_turns.append(turn)

    while len(ctx.recent_turns) > max_turns:
        evicted = ctx.recent_turns.pop(0)
        evicted_q = str(evicted.get("standalone_question", "")).strip()
        if evicted_q:
            ctx.older_summary_items.append(evicted_q)
            ctx.older_summary = _fold_older_summary(
                ctx.older_summary_items, max_words=MAX_OLDER_SUMMARY_WORDS
            )

    subject_words = turn["standalone_question"].split()[:MAX_SUBJECT_WORDS]
    subject = " ".join(subject_words)
    anchors = _collect_anchor_paras(ctx.recent_turns, is_new_topic=is_new_topic)

    ctx.topic_state = {
        "subject": subject,
        "anchor_paras": anchors,
        "last_route": route,
        "last_sql_ref": sql if route == "data" and sql else None,
    }
    return ctx


def _format_turn_line(label: str, turn: dict[str, Any]) -> str:
    """Format a single compact turn without full answer text."""
    paras = ", ".join(turn.get("cited_paras", [])) or "none"
    return (
        f"- {label} [route={turn.get('route')}, coverage={turn.get('coverage')}, paras={paras}]: "
        f"user={turn.get('user_message')} | standalone={turn.get('standalone_question')} | "
        f"gist={turn.get('answer_gist')}"
    )


def render_compact_context(
    ctx: SessionContext,
    max_tokens: int = CONTEXT_MAX_TOKENS,
) -> tuple[str, int]:
    """Render compact context within ``max_tokens`` in priority order.

    Priority order:
      1. ``topic_state``
      2. last turn
      3. earlier turns (newest first)
      4. ``older_summary``
    """
    max_chars = max(0, max_tokens * 4)
    if max_chars == 0:
        return "", 0

    if not ctx.recent_turns and not ctx.older_summary and not ctx.topic_state.get("subject"):
        return "", 0

    ts = ctx.topic_state
    anchors_str = ", ".join(ts.get("anchor_paras", [])) or "none"
    sql_ref = ts.get("last_sql_ref") or "none"
    topic_block = (
        "Topic State:\n"
        f"  subject: {ts.get('subject', '')}\n"
        f"  anchor_paras: [{anchors_str}]\n"
        f"  last_route: {ts.get('last_route')}\n"
        f"  last_sql_ref: {sql_ref}"
    )

    blocks: list[str] = [topic_block]

    if ctx.recent_turns:
        blocks.append("Recent Turns:\n" + _format_turn_line("last_turn", ctx.recent_turns[-1]))
        earlier = list(reversed(ctx.recent_turns[:-1]))
        for idx, turn in enumerate(earlier, start=1):
            blocks.append(_format_turn_line(f"earlier_{idx}", turn))

    if ctx.older_summary:
        blocks.append(f"Older Summary:\n  {ctx.older_summary}")

    accepted: list[str] = []
    for block in blocks:
        candidate = "\n".join([*accepted, block]) if accepted else block
        if len(candidate) <= max_chars:
            accepted.append(block)
        else:
            remaining = max_chars - (len("\n".join(accepted)) + (1 if accepted else 0))
            if remaining > 24 and not accepted:
                accepted.append(block[:remaining].rstrip())
            elif remaining > 24 and block.startswith("Older Summary:"):
                accepted.append(block[:remaining].rstrip())
            break

    rendered = "\n".join(accepted)
    if len(rendered) > max_chars:
        rendered = rendered[:max_chars].rstrip()
    return rendered, estimate_tokens(rendered)

