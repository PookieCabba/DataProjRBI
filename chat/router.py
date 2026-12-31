"""Intent router for dispatching user messages to rules, data, both, smalltalk, or out_of_scope."""

import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

from config import Config, load_config
from db.schema import get_schema_text
from llm.client import generate
from llm.models import for_task
from rag.answerer import classify_llm_error

VALID_ROUTES: frozenset[str] = frozenset(
    {"rules", "data", "both", "smalltalk", "ack", "out_of_scope"}
)
VALID_FOLLOWUP_TYPES: frozenset[str] = frozenset(
    {"new_query", "refine_sql", "transform_result", "explain_result"}
)
MAX_HISTORY_TURNS = 6
MAX_SUB_QUESTIONS = 3

_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)
_ACK_RE = re.compile(
    r"^(?:yes+|yep|yeah|ok|okay|hmm+|uh+huh|sure|alright|got\s+it|thanks?|thank\s+you|ty|cool|nice)[.!?\s]*$",
    re.IGNORECASE,
)
_SAMPLES_SUFFIX_RE = re.compile(r"\s*\|\s*Samples:.*$", re.MULTILINE)
_DATA_WORDS_RE = re.compile(
    r"\b(?:customers?|count|how many|list|show|top|pincode|gender|minor|"
    r"senior|ucic|mobile|dob|age|sort|creation|table|rows?|average|chart|trend|breakdown)\b",
    re.IGNORECASE,
)

_ROUTER_SYSTEM_PROMPT_TEMPLATE = """Intent router for a banking KYC & customer analytics assistant. Classify into 1 of 6 routes and rewrite follow-ups using compact context.

Routes:
- "rules": RBI KYC Directions 2025 (thresholds, timelines, definitions, procedures, compliance), including their rules on demand drafts, cheques, wire transfers, debit holds, secrecy, and staff.
- "data": Counts, lists, filters, aggregations, or trends from the local customer DB.
- "both": Applies an RBI KYC rule/threshold/timeline to query the customer DB.
- "smalltalk": Greetings or pleasantries.
- "ack": Short confirmations/fillers ("yes", "ok", "hmm", "thanks", "got it").
- "out_of_scope": Anything unrelated to KYC/AML Directions or customer DB, including other RBI topics such as repo rate or CRR.

Database Schema (tables & columns):
{schema_no_samples}

Instructions:
- Use compact context (Topic State, Recent Turns, Older Summary) to rewrite follow-ups into a self-contained "standalone_question"; copy self-contained messages verbatim.
- Keep topic_state.subject and qualifiers; resolve pronouns ("it", "that", "someone") to topic_state.subject without inventing unmentioned concepts.
- Set "is_new_topic": true if no prior context or topic switches; false if continuing/refining topic_state.subject.
- Short follow-ups (<8 words, or starting with "and"/"what about"/"how about"/"also", or "that"/"those"/"them"/"it"): keep last_route unless clearly switching topics, restating the earlier topic in full.
- Choose "both" only when a Directions rule/threshold/timeline defines what to query; a plain count, list, or breakdown of our customers or database (even mentioning minors, seniors, or risk) is "data".
- For "rules"/"both", set "sub_questions" to <=3 short keyword queries in Directions vocabulary (For compound questions, 1 per distinct part); else [].
- If previous assistant turn had [route=data] and current route is "data", set "followup_type" to "refine_sql" (filters/grouping/columns/range), "transform_result" (sorts/limits/filters/adds %/charts shown rows), "explain_result" (asks about shown numbers), or "new_query" (unrelated DB query); else null.
- Return ONLY JSON: {{"route": "rules"|"data"|"both"|"smalltalk"|"ack"|"out_of_scope", "standalone_question": "...", "sub_questions": ["..."], "reason": "...", "is_new_topic": true|false, "followup_type": "new_query"|"refine_sql"|"transform_result"|"explain_result"|null}}

Examples:
1. Message: "What are the RBI rules for closing a dormant bank account?"
   Output: {{"route": "rules", "standalone_question": "What are the RBI rules for closing a dormant bank account?", "sub_questions": ["dormant account closure"], "reason": "Asks about RBI KYC rules.", "is_new_topic": true, "followup_type": null}}
2. Message: "Show customer counts by gender and pincode."
   Output: {{"route": "data", "standalone_question": "Show customer counts by gender and pincode.", "sub_questions": [], "reason": "DB aggregation.", "is_new_topic": true, "followup_type": null}}
3. Message: "Which dormant accounts in our table need reactivation under the Directions?"
   Output: {{"route": "both", "standalone_question": "Which dormant accounts in our table need reactivation under the Directions?", "sub_questions": ["dormant account reactivation"], "reason": "Applies Directions rule to DB.", "is_new_topic": true, "followup_type": null}}
4. Message: "Hello there, nice to meet you!"
   Output: {{"route": "smalltalk", "standalone_question": "Hello there, nice to meet you!", "sub_questions": [], "reason": "Greeting.", "is_new_topic": true, "followup_type": null}}
5. Message: "ok thanks"
   Output: {{"route": "ack", "standalone_question": "ok thanks", "sub_questions": [], "reason": "Acknowledgement.", "is_new_topic": false, "followup_type": null}}
6. Message: "What is the train schedule from Pune to Goa?"
   Output: {{"route": "out_of_scope", "standalone_question": "What is the train schedule from Pune to Goa?", "sub_questions": [], "reason": "Unrelated to KYC rules or customer data.", "is_new_topic": true, "followup_type": null}}
7. Topic State: subject: Video KYC verification for NRI customers | anchor_paras: [18] | last_route: rules
   Message: "what if someone cannot complete it?"
   Output: {{"route": "rules", "standalone_question": "What if an NRI customer cannot complete Video KYC verification?", "sub_questions": ["Video KYC NRI unable to complete"], "reason": "Follow-up on Video KYC.", "is_new_topic": false, "followup_type": null}}
8. History: user: Show account counts by branch. | assistant: [route=data] Returned 12 branches.
   Message: "sort that by age"
   Output: {{"route": "data", "standalone_question": "Sort the branch account results by age.", "sub_questions": [], "reason": "Sorts previous data result.", "is_new_topic": false, "followup_type": "transform_result"}}"""


def _strip_samples(schema_text: str) -> str:
    """Remove sample values from get_schema_text() output."""
    return _SAMPLES_SUFFIX_RE.sub("", schema_text).strip()


def _compact_schema(schema_text: str) -> str:
    """Return compact schema with table name and column names only."""
    tables: list[tuple[str, list[str]]] = []
    current_table: str | None = None
    current_cols: list[str] = []

    for line in schema_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("Table:"):
            if current_table is not None:
                tables.append((current_table, current_cols))
            current_table = stripped.split("Table:", 1)[1].strip()
            current_cols = []
        elif stripped.startswith("- ") and current_table is not None:
            col_part = stripped[2:].split("(", 1)[0].split(":", 1)[0].strip()
            if col_part:
                current_cols.append(col_part)

    if current_table is not None:
        tables.append((current_table, current_cols))

    if not tables:
        return _strip_samples(schema_text)
    return "\n".join(f"Table: {tbl} ({', '.join(cols)})" for tbl, cols in tables)


def _build_user_prompt(
    message: str,
    history: list[dict[str, Any]],
    compact_context: str | None = None,
) -> str:
    """Format the compact conversation context (or fallback history) and current message."""
    if compact_context is not None:
        ctx_block = f"{compact_context}\n\n" if compact_context.strip() else ""
        return f"{ctx_block}Current Message: {message.strip()}\nJSON:"

    trimmed = history[-MAX_HISTORY_TURNS:]
    if trimmed:
        hist_lines: list[str] = []
        for turn in trimmed:
            role = str(turn.get("role", "user"))
            content = str(turn.get("content", "")).strip()
            route = turn.get("route")
            if role == "assistant" and route:
                hist_lines.append(f"assistant: [route={route}] {content}")
            else:
                hist_lines.append(f"{role}: {content}")
        hist_block = "Conversation History (last turns):\n" + "\n".join(hist_lines) + "\n\n"
    else:
        hist_block = ""
    return f"{hist_block}Current Message: {message.strip()}\nJSON:"


def _previous_turn_was_data(
    history: list[dict[str, Any]],
    prev_route: str | None = None,
) -> bool:
    """Return True if the most recent assistant turn had ``route == 'data'``."""
    if prev_route is not None:
        return prev_route == "data"
    for turn in reversed(history):
        if turn.get("role") == "assistant":
            return turn.get("route") == "data"
    return False


def _fallback_result(message: str, prev_was_data: bool = False) -> dict[str, Any]:
    """Deterministic fallback when LLM call or JSON parsing fails."""
    cleaned = message.strip()
    route = "data" if _DATA_WORDS_RE.search(cleaned) else "rules"
    followup_type = "new_query" if (route == "data" and prev_was_data) else None
    return {
        "route": route,
        "standalone_question": cleaned,
        "sub_questions": [],
        "reason": "fallback",
        "is_new_topic": True,
        "followup_type": followup_type,
    }


def _parse_router_json(
    raw: str,
    original_message: str,
    prev_was_data: bool = False,
) -> dict[str, Any]:
    """Safely parse router JSON, returning a valid dict or deterministic fallback."""
    cleaned = raw.strip()
    fence_match = _FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return _fallback_result(original_message, prev_was_data=prev_was_data)

    if not isinstance(parsed, dict):
        return _fallback_result(original_message, prev_was_data=prev_was_data)

    route = str(parsed.get("route", "")).strip().lower()
    if route not in VALID_ROUTES:
        return _fallback_result(original_message, prev_was_data=prev_was_data)

    standalone = str(parsed.get("standalone_question", "")).strip() or original_message.strip()
    reason = str(parsed.get("reason", "")).strip() or "classified"
    is_new_topic = bool(parsed.get("is_new_topic", False))

    raw_subs = parsed.get("sub_questions", [])
    if route in ("rules", "both") and isinstance(raw_subs, list):
        sub_questions = [
            str(item).strip()
            for item in raw_subs
            if str(item).strip()
        ][:MAX_SUB_QUESTIONS]
    else:
        sub_questions = []

    followup_type: str | None = None
    if route == "data" and prev_was_data:
        raw_followup = str(parsed.get("followup_type") or "").strip().lower()
        followup_type = raw_followup if raw_followup in VALID_FOLLOWUP_TYPES else "new_query"

    return {
        "route": route,
        "standalone_question": standalone,
        "sub_questions": sub_questions,
        "reason": reason,
        "is_new_topic": is_new_topic,
        "followup_type": followup_type,
    }


def route_question(
    message: str,
    history: list[dict[str, Any]] | None = None,
    config: Config | None = None,
    compact_context: str | None = None,
    prev_route: str | None = None,
) -> dict[str, Any]:
    """Route a user message using one LLM call with safe fallback."""
    cleaned_msg = message.strip()
    if not cleaned_msg:
        return {
            "route": "smalltalk",
            "standalone_question": "",
            "sub_questions": [],
            "reason": "empty message",
            "is_new_topic": True,
            "followup_type": None,
        }

    if _ACK_RE.match(cleaned_msg):
        return {
            "route": "ack",
            "standalone_question": cleaned_msg,
            "sub_questions": [],
            "reason": "short confirmation or filler",
            "is_new_topic": False,
            "followup_type": None,
        }

    hist = history or []
    prev_was_data = _previous_turn_was_data(hist, prev_route=prev_route)

    try:
        cfg = config or load_config()
        schema_no_samples = _compact_schema(get_schema_text(cfg.db_path))
        system_prompt = _ROUTER_SYSTEM_PROMPT_TEMPLATE.format(
            schema_no_samples=schema_no_samples
        )
        user_prompt = _build_user_prompt(cleaned_msg, hist, compact_context=compact_context)
        raw = generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.0,
            config=for_task(cfg, "sort"),
        )
        return _parse_router_json(raw, cleaned_msg, prev_was_data=prev_was_data)
    except Exception as exc:
        if getattr(exc, "daily_limit_reached", False):
            raise
        if classify_llm_error(exc) == "config_error":
            logger.error("LLM configuration error during routing: %s", exc)
            raise
        logger.warning("Router LLM/parsing failed; using fallback: %s", exc)
        return _fallback_result(cleaned_msg, prev_was_data=prev_was_data)

