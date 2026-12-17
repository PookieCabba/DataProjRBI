"""Leakage test ensuring router few-shot examples do not overlap eval/router_questions.json."""

import json
from pathlib import Path
import re

from chat.router import _ROUTER_SYSTEM_PROMPT_TEMPLATE

_STOP_WORDS = frozenset(
    {
        "a", "an", "the", "is", "are", "was", "were", "in", "on", "at", "for", "of", "to",
        "and", "or", "by", "with", "from", "what", "which", "how", "many", "do", "does",
        "did", "can", "we", "our", "be", "that", "this", "these", "those", "it", "them",
        "they", "about", "say", "there",
    }
)
_MSG_RE = re.compile(r'Message:\s*"([^"]+)"')


def _normalize_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return {tok for tok in cleaned.split() if tok and tok not in _STOP_WORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def test_no_few_shot_leakage_into_router_eval() -> None:
    """No few-shot example message has Jaccard >= 0.5 with any eval message or history turn."""
    few_shot_msgs = _MSG_RE.findall(_ROUTER_SYSTEM_PROMPT_TEMPLATE)
    assert 1 <= len(few_shot_msgs) <= 8

    eval_data = json.loads(Path("eval/router_questions.json").read_text(encoding="utf-8"))
    eval_texts: list[str] = []
    for item in eval_data:
        eval_texts.append(item["message"])
        for turn in item.get("history", []):
            eval_texts.append(turn["content"])

    collisions: list[tuple[str, str, float]] = []
    for fs_msg in few_shot_msgs:
        fs_toks = _normalize_tokens(fs_msg)
        for ev_msg in eval_texts:
            sim = _jaccard(fs_toks, _normalize_tokens(ev_msg))
            if sim >= 0.5:
                collisions.append((fs_msg, ev_msg, round(sim, 3)))

    assert not collisions, f"Few-shot leakage detected: {collisions}"

