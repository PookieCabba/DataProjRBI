"""Intent router for dispatching user messages to rules, data, both, smalltalk, or out_of_scope."""

import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

from config import Config, load_config
from db.schema import get_schema_text
from llm.client import generate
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

_ROUTER_SYSTEM_PROMPT_TEMPLATE = """You are an intent router for a banking KYC & customer analytics assistant.
Classify the user's message into one of 5 routes and rewrite follow-up questions using recent conversation history.

Routes:
- "rules": Questions about what the RBI KYC Directions 2025 say (thresholds, timelines, definitions, procedures, compliance rules).
- "data": Questions asking for counts, lists, filters, aggregations, or trends from the local customer database.
- "both": Questions that require applying a rule from the RBI KYC Directions to the customer database (e.g. finding which customers are overdue for periodic KYC updation or eligible for senior-citizen/minor rules).
- "smalltalk": Greetings or conversational pleasantries.
- "ack": Short confirmations or fillers ("yes", "yess", "ok", "hmm", "thanks", "got it").
- "out_of_scope": Anything unrelated to banking KYC rules or the customer database (e.g. weather, general coding, stock prices).

Database Schema (columns only, no sample rows):
{schema_no_samples}

Instructions:
- Use the provided compact conversation context (Topic State, Recent Turns, Older Summary) to resolve follow-ups into a self-contained "standalone_question". If the message is already self-contained, copy it verbatim into "standalone_question".
- For a follow-up, "standalone_question" must keep the subject and qualifiers from topic_state (for example "high-risk customers", "periodic updation"); pronouns such as "it", "that", "someone" refer to topic_state.subject; never add concepts the user did not mention (no "alternative procedures", "guidelines").
- Set "is_new_topic" (boolean): true when there is no prior context or the user switches to a new topic unrelated to topic_state.subject; false when the message is a follow-up or refinement on the current topic_state.subject.
- If the message is a short follow-up (fewer than 8 words, or starts with "and", "what about", "how about", "also", or refers back with "that"/"those"/"them"/"it"), keep the previous turn's route (shown in Topic State last_route or [route=...]) unless the new message clearly asks about something else; "standalone_question" must restate the earlier topic in full.
- Anything not about the KYC/AML Directions or the customer table, including other RBI topics such as repo rate, other circulars, or general banking, is "out_of_scope".
- Choose "both" only when the question needs a rule, threshold, or timeline from the Directions to define what to look for in the data; a plain count, list, or breakdown of our customers or database with no reference to a rule or the Directions is "data", even if it mentions senior citizens, minors, or risk.
- For "rules" and "both", set "sub_questions" to at most 3 short keyword-style search queries (one per distinct topic) for retrieving relevant circular paragraphs. For compound questions (joined by "or", "and", "versus", "when", "who ... and ..."), produce ONE "sub_question" per distinct part (max 3), each phrased with the vocabulary the Directions would use, so that each part is searched separately. For all other routes, set "sub_questions" to [].
- When the previous assistant turn had [route=data] AND the current route is "data", also include "followup_type" as one of:
  * "refine_sql": changes filters, grouping, columns, or time range of the previous query (e.g. "only seniors", "by month instead", "also add gender").
  * "transform_result": sorts, limits to top N, filters, adds percentage, charts, or exports the rows already shown (e.g. "sort by count", "show as a bar chart", "only the first 3").
  * "explain_result": asks about the numbers already shown (e.g. "why is the first one so high?"), answered only from the stored result.
  * "new_query": asks a brand-new database question unrelated to modifying or explaining the previous result.
  Otherwise omit "followup_type" or set it to null.
- Return ONLY a single valid JSON object with these exact keys:
  {{"route": "rules"|"data"|"both"|"smalltalk"|"ack"|"out_of_scope", "standalone_question": "...", "sub_questions": ["..."], "reason": "...", "is_new_topic": true|false, "followup_type": "new_query"|"refine_sql"|"transform_result"|"explain_result"|null}}

Examples:
1. Message: "What are the RBI rules for closing a dormant or inoperative bank account?"
   Output: {{"route": "rules", "standalone_question": "What are the RBI rules for closing a dormant or inoperative bank account?", "sub_questions": ["dormant inoperative account closure"], "reason": "Asks about RBI KYC/account closure rules."}}

2. Message: "Show the distribution of customer counts by gender and pincode."
   Output: {{"route": "data", "standalone_question": "Show the distribution of customer counts by gender and pincode.", "sub_questions": [], "reason": "Asks for a count grouped by CUST_GENDER and COM_AREA_PINCODE in the customer table."}}

3. Message: "Which dormant accounts in our database need customer re-activation under the Directions?"
   Output: {{"route": "both", "standalone_question": "Which dormant accounts in our database need customer re-activation under the Directions?", "sub_questions": ["dormant inoperative account reactivation"], "reason": "Needs dormant-account reactivation rules applied to customer records."}}

4. History: [{{"role": "user", "content": "How many accounts were opened in Bengaluru?"}}, {{"role": "assistant", "content": "There are 42 accounts in Bengaluru.", "route": "data"}}]
   Message: "and in Chennai?"
   Output: {{"route": "data", "standalone_question": "How many accounts were opened in Chennai?", "sub_questions": [], "reason": "Follow-up about customer count in Chennai in the database."}}

5. Message: "Explain nominee registration rules and joint account operation guidelines."
   Output: {{"route": "rules", "standalone_question": "Explain nominee registration rules and joint account operation guidelines.", "sub_questions": ["nominee registration rules", "joint account operation guidelines"], "reason": "Two-part question about RBI rules."}}

6. Message: "Find joint accounts opened before 2015 that require fresh nominee verification."
   Output: {{"route": "both", "standalone_question": "Find joint accounts opened before 2015 that require fresh nominee verification.", "sub_questions": ["joint account nominee verification"], "reason": "Combines nominee/joint-account rule with customer table query."}}

7. Message: "Hi, thanks for the help!"
   Output: {{"route": "smalltalk", "standalone_question": "Hi, thanks for the help!", "sub_questions": [], "reason": "Conversational greeting/thanks."}}

8. Message: "What is the train schedule from Pune to Goa?"
   Output: {{"route": "out_of_scope", "standalone_question": "What is the train schedule from Pune to Goa?", "sub_questions": [], "reason": "Unrelated to KYC rules or customer data."}}

9. History: user: How many accounts were opened in January 2024? | assistant: [route=data] There are 24 accounts opened in January 2024.
   Message: "what about February 2024?"
   Output: {{"route": "data", "standalone_question": "How many accounts were opened in February 2024?", "sub_questions": [], "reason": "Short follow-up keeping the previous data route for February 2024."}}

10. History: user: What are the nominee rules for individual accounts? | assistant: [route=rules] Individual accounts may register one nominee.
    Message: "what about joint accounts?"
    Output: {{"route": "rules", "standalone_question": "What are the nominee rules for joint accounts?", "sub_questions": ["nominee rules joint accounts"], "reason": "Short follow-up keeping the previous rules route for joint accounts."}}

11. History: user: What is the procedure for closing a joint account? | assistant: [route=rules] Joint account closure requires consent as per the operating mandate.
    Message: "how many accounts were created per month in 2024?"
    Output: {{"route": "data", "standalone_question": "How many accounts were created per month in 2024?", "sub_questions": [], "reason": "Follow-up clearly switches to a customer database monthly count."}}

12. History: user: How many corporate accounts are in the database? | assistant: [route=data] There are 102 corporate accounts in the database.
    Message: "what does the circular say about account closure for those entities?"
    Output: {{"route": "rules", "standalone_question": "What do the RBI KYC Directions say about account closure for corporate entities?", "sub_questions": ["account closure corporate entities"], "reason": "Follow-up clearly switches to RBI KYC rules for corporate account closure."}}

13. Message: "Show the top 3 pincodes by count of senior citizen accounts."
    Output: {{"route": "data", "standalone_question": "Show the top 3 pincodes by count of senior citizen accounts.", "sub_questions": [], "reason": "Plain database aggregation on SENIOR_CITIZEN_FLAG and COM_AREA_PINCODE with no KYC rule needed."}}

14. Message: "List the UCICs of all minor customers registered in 2023."
    Output: {{"route": "data", "standalone_question": "List the UCICs of all minor customers registered in 2023.", "sub_questions": [], "reason": "Plain database filter on MINOR_FLAG and CUSTOMER_CREATION_DATE with no KYC rule needed."}}

15. Message: "What is the current Cash Reserve Ratio (CRR) mandated by RBI?"
    Output: {{"route": "out_of_scope", "standalone_question": "What is the current Cash Reserve Ratio (CRR) mandated by RBI?", "sub_questions": [], "reason": "Monetary policy / CRR is an RBI topic outside the KYC/AML Directions and customer table."}}

16. Message: "Which corporate accounts in our table may need beneficial-owner threshold verification under the Directions?"
    Output: {{"route": "both", "standalone_question": "Which corporate accounts in our table may need beneficial-owner threshold verification under the Directions?", "sub_questions": ["beneficial owner threshold corporate"], "reason": "Needs the beneficial-owner rule/threshold from the Directions applied to non-individual customer rows."}}

17. Message: "What are the enhanced due diligence requirements for Politically Exposed Persons and correspondent banking relationships?"
    Output: {{"route": "rules", "standalone_question": "What are the enhanced due diligence requirements for Politically Exposed Persons and correspondent banking relationships?", "sub_questions": ["Politically Exposed Persons PEP enhanced due diligence", "correspondent banking relationship approval"], "reason": "Compound question covering two distinct RBI KYC rules."}}

18. Message: "How do domestic wire transfer originator rules differ versus cross-border wire transfers?"
    Output: {{"route": "rules", "standalone_question": "How do domestic wire transfer originator rules differ versus cross-border wire transfers?", "sub_questions": ["domestic wire transfer originator information", "cross-border wire transfer originator beneficiary"], "reason": "Compound question comparing two distinct wire transfer rules."}}

19. History: user: How many accounts were opened in Pune? | assistant: [route=data] There are 65 accounts opened in Pune.
    Message: "also break it down by account status"
    Output: {{"route": "data", "standalone_question": "How many accounts were opened in Pune broken down by account status?", "sub_questions": [], "followup_type": "refine_sql", "reason": "Adds a grouping column to the previous SQL query."}}

20. History: user: Show account counts by branch. | assistant: [route=data] Returned 12 branches with account counts.
    Message: "sort by count descending and show only the first 3"
    Output: {{"route": "data", "standalone_question": "Sort the branch account counts descending and show only the first 3.", "sub_questions": [], "followup_type": "transform_result", "reason": "Sorts and limits the rows already shown."}}

21. History: user: Show customer counts by occupation type. | assistant: [route=data] Returned counts across 6 occupation types.
    Message: "why is the first one so high?"
    Output: {{"route": "data", "standalone_question": "Why is the first occupation type count so high in the shown result?", "sub_questions": [], "followup_type": "explain_result", "reason": "Asks to explain the numbers already shown in the previous data result."}}

22. History: user: How many accounts were opened in Pune? | assistant: [route=data] There are 65 accounts opened in Pune.
    Message: "which branches have corporate accounts with missing email?"
    Output: {{"route": "data", "standalone_question": "Which branches have corporate accounts with missing email?", "sub_questions": [], "is_new_topic": true, "followup_type": "new_query", "reason": "Asks a new database question unrelated to the Pune count."}}

23. Topic State: subject: Video KYC verification for non-resident Indian customers | anchor_paras: [18] | last_route: rules
    Message: "what if someone cannot complete it?"
    Output: {{"route": "rules", "standalone_question": "What if a non-resident Indian customer cannot complete Video KYC verification?", "sub_questions": ["Video KYC non-resident Indian unable to complete"], "is_new_topic": false, "followup_type": null, "reason": "Follow-up keeping subject and qualifiers from topic_state without adding unmentioned concepts."}}

24. Topic State: subject: Video KYC verification for non-resident Indian customers | anchor_paras: [18] | last_route: rules
    Message: "what are the rules for wire transfer originator details?"
    Output: {{"route": "rules", "standalone_question": "What are the rules for wire transfer originator details?", "sub_questions": ["wire transfer originator details"], "is_new_topic": true, "followup_type": null, "reason": "Switches to a new topic unrelated to Video KYC."}}

25. Message: "yess"
    Output: {{"route": "ack", "standalone_question": "yess", "sub_questions": [], "is_new_topic": false, "followup_type": null, "reason": "Short confirmation/filler."}}

26. Message: "ok thanks"
    Output: {{"route": "ack", "standalone_question": "ok thanks", "sub_questions": [], "is_new_topic": false, "followup_type": null, "reason": "Short acknowledgement."}}"""


def _strip_samples(schema_text: str) -> str:
    """Remove sample values from get_schema_text() output."""
    return _SAMPLES_SUFFIX_RE.sub("", schema_text).strip()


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
        schema_no_samples = _strip_samples(get_schema_text(cfg.db_path))
        system_prompt = _ROUTER_SYSTEM_PROMPT_TEMPLATE.format(
            schema_no_samples=schema_no_samples
        )
        user_prompt = _build_user_prompt(cleaned_msg, hist, compact_context=compact_context)
        raw = generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.0,
            config=cfg,
        )
        return _parse_router_json(raw, cleaned_msg, prev_was_data=prev_was_data)
    except Exception as exc:
        if classify_llm_error(exc) == "config_error":
            logger.error("LLM configuration error during routing: %s", exc)
            raise
        logger.warning("Router LLM/parsing failed; using fallback: %s", exc)
        return _fallback_result(cleaned_msg, prev_was_data=prev_was_data)

