"""Intent router for dispatching user messages to rules, data, both, smalltalk, or out_of_scope."""

import json
import re
from typing import Any

from config import Config, load_config
from db.schema import get_schema_text
from llm.client import generate

VALID_ROUTES: frozenset[str] = frozenset(
    {"rules", "data", "both", "smalltalk", "out_of_scope"}
)
MAX_HISTORY_TURNS = 6
MAX_SUB_QUESTIONS = 3

_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)
_SAMPLES_SUFFIX_RE = re.compile(r"\s*\|\s*Samples:.*$", re.MULTILINE)
_DATA_WORDS_RE = re.compile(
    r"\b(?:customers?|count|how many|list|show|top|pincode|gender|minor|"
    r"senior|ucic|mobile|dob|creation|table|rows?|average|chart|trend|breakdown)\b",
    re.IGNORECASE,
)

_ROUTER_SYSTEM_PROMPT_TEMPLATE = """You are an intent router for a banking KYC & customer analytics assistant.
Classify the user's message into one of 5 routes and rewrite follow-up questions using recent conversation history.

Routes:
- "rules": Questions about what the RBI KYC Directions 2025 say (thresholds, timelines, definitions, procedures, compliance rules).
- "data": Questions asking for counts, lists, filters, aggregations, or trends from the local customer database.
- "both": Questions that require applying a rule from the RBI KYC Directions to the customer database (e.g. finding which customers are overdue for periodic KYC updation or eligible for senior-citizen/minor rules).
- "smalltalk": Greetings, thanks, or brief conversational pleasantries.
- "out_of_scope": Anything unrelated to banking KYC rules or the customer database (e.g. weather, general coding, stock prices).

Database Schema (columns only, no sample rows):
{schema_no_samples}

Instructions:
- Use at most the last 6 turns of conversation history to resolve follow-ups (e.g. "and for minors?") into a self-contained "standalone_question". If the message is already self-contained, copy it verbatim into "standalone_question".
- If the message is a short follow-up (fewer than 8 words, or starts with "and", "what about", "how about", "also", or refers back with "that"/"those"/"them"), keep the previous turn's route (shown as [route=...] on assistant turns) unless the new message clearly asks about something else; "standalone_question" must restate the earlier topic in full.
- Anything not about the KYC/AML Directions or the customer table, including other RBI topics such as repo rate, other circulars, or general banking, is "out_of_scope".
- Choose "both" only when the question needs a rule, threshold, or timeline from the Directions to define what to look for in the data; a plain count, list, or breakdown of our customers or database with no reference to a rule or the Directions is "data", even if it mentions senior citizens, minors, or risk.
- For "rules" and "both", set "sub_questions" to at most 3 short keyword-style search queries (one per distinct topic) for retrieving relevant circular paragraphs. For compound questions (joined by "or", "and", "versus", "when", "who ... and ..."), produce ONE "sub_question" per distinct part (max 3), each phrased with the vocabulary the Directions would use, so that each part is searched separately. For all other routes, set "sub_questions" to [].
- Return ONLY a single valid JSON object with these exact keys:
  {{"route": "rules"|"data"|"both"|"smalltalk"|"out_of_scope", "standalone_question": "...", "sub_questions": ["..."], "reason": "..."}}

Examples:
1. Message: "What are the periodic KYC updation intervals for high-risk customers?"
   Output: {{"route": "rules", "standalone_question": "What are the periodic KYC updation intervals for high-risk customers?", "sub_questions": ["periodic KYC updation intervals high risk"], "reason": "Asks about RBI KYC policy intervals."}}

2. Message: "How many customers are there by gender?"
   Output: {{"route": "data", "standalone_question": "How many customers are there by gender?", "sub_questions": [], "reason": "Asks for a count grouped by CUST_GENDER in the customer table."}}

3. Message: "Which customers in our database are overdue for periodic KYC updation?"
   Output: {{"route": "both", "standalone_question": "Which customers in our database are overdue for periodic KYC updation?", "sub_questions": ["periodic KYC updation intervals"], "reason": "Needs KYC updation rule intervals applied to CUSTOMER_CREATION_DATE."}}

4. History: [{{"role": "user", "content": "How many senior citizens are in Mumbai?"}}, {{"role": "assistant", "content": "There are 42 senior citizens."}}]
   Message: "and for minors?"
   Output: {{"route": "data", "standalone_question": "How many minors are in Mumbai?", "sub_questions": [], "reason": "Follow-up about minor customer count in the database."}}

5. Message: "Explain V-CIP infrastructure rules and CKYCR upload deadlines."
   Output: {{"route": "rules", "standalone_question": "Explain V-CIP infrastructure rules and CKYCR upload deadlines.", "sub_questions": ["V-CIP infrastructure standards", "CKYCR upload deadline"], "reason": "Two-part question about RBI KYC rules."}}

6. Message: "Find non-individual customers created after April 1, 2021 who need LE CKYCR templates."
   Output: {{"route": "both", "standalone_question": "Find non-individual customers created after April 1, 2021 who need LE CKYCR templates.", "sub_questions": ["Legal Entity CKYCR upload April 1 2021"], "reason": "Combines CKYCR LE rule with customer table query."}}

7. Message: "Hi, thanks for the help!"
   Output: {{"route": "smalltalk", "standalone_question": "Hi, thanks for the help!", "sub_questions": [], "reason": "Conversational greeting/thanks."}}

8. Message: "What is the weather in Mumbai today?"
   Output: {{"route": "out_of_scope", "standalone_question": "What is the weather in Mumbai today?", "sub_questions": [], "reason": "Unrelated to KYC rules or customer data."}}

9. History: user: How many minors are in Mumbai? | assistant: [route=data] There are 24 minors in Mumbai.
   Message: "what about senior citizens?"
   Output: {{"route": "data", "standalone_question": "How many senior citizens are in Mumbai?", "sub_questions": [], "reason": "Short follow-up keeping the previous data route for senior citizens in Mumbai."}}

10. History: user: What PAN relaxations exist for minors? | assistant: [route=rules] Paragraph 43/44 specifies guardian and Form 60 rules for minors.
    Message: "what about senior citizens?"
    Output: {{"route": "rules", "standalone_question": "What PAN relaxations exist for senior citizens?", "sub_questions": ["PAN relaxation senior citizens"], "reason": "Short follow-up keeping the previous rules route for senior citizens."}}

11. History: user: What is the periodic KYC updation interval for low-risk customers? | assistant: [route=rules] Low-risk customers require periodic KYC updation every 10 years.
    Message: "how many low-risk customers do we have in the database?"
    Output: {{"route": "data", "standalone_question": "How many low-risk customers are in the customer database?", "sub_questions": [], "reason": "Follow-up clearly switches to a customer database count."}}

12. History: user: How many non-individual customers are in the database? | assistant: [route=data] There are 102 non-individual customers in the database.
    Message: "what does the RBI circular say about CKYCR upload for them?"
    Output: {{"route": "rules", "standalone_question": "What do the RBI KYC Directions say about CKYCR upload for non-individual customers?", "sub_questions": ["CKYCR upload non-individual legal entity"], "reason": "Follow-up clearly switches to RBI KYC rules for non-individual customers."}}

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
    Output: {{"route": "rules", "standalone_question": "How do domestic wire transfer originator rules differ versus cross-border wire transfers?", "sub_questions": ["domestic wire transfer originator information", "cross-border wire transfer originator beneficiary"], "reason": "Compound question comparing two distinct wire transfer rules."}}"""


def _strip_samples(schema_text: str) -> str:
    """Remove sample values from get_schema_text() output."""
    return _SAMPLES_SUFFIX_RE.sub("", schema_text).strip()


def _build_user_prompt(message: str, history: list[dict[str, Any]]) -> str:
    """Format the trimmed conversation history and current message."""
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


def _fallback_result(message: str) -> dict[str, Any]:
    """Deterministic fallback when LLM call or JSON parsing fails."""
    cleaned = message.strip()
    route = "data" if _DATA_WORDS_RE.search(cleaned) else "rules"
    return {
        "route": route,
        "standalone_question": cleaned,
        "sub_questions": [],
        "reason": "fallback",
    }


def _parse_router_json(raw: str, original_message: str) -> dict[str, Any]:
    """Safely parse router JSON, returning a valid dict or deterministic fallback."""
    cleaned = raw.strip()
    fence_match = _FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return _fallback_result(original_message)

    if not isinstance(parsed, dict):
        return _fallback_result(original_message)

    route = str(parsed.get("route", "")).strip().lower()
    if route not in VALID_ROUTES:
        return _fallback_result(original_message)

    standalone = str(parsed.get("standalone_question", "")).strip() or original_message.strip()
    reason = str(parsed.get("reason", "")).strip() or "classified"

    raw_subs = parsed.get("sub_questions", [])
    if route in ("rules", "both") and isinstance(raw_subs, list):
        sub_questions = [
            str(item).strip()
            for item in raw_subs
            if str(item).strip()
        ][:MAX_SUB_QUESTIONS]
    else:
        sub_questions = []

    return {
        "route": route,
        "standalone_question": standalone,
        "sub_questions": sub_questions,
        "reason": reason,
    }


def route_question(
    message: str,
    history: list[dict[str, Any]] | None = None,
    config: Config | None = None,
) -> dict[str, Any]:
    """Route a user message using one LLM call with safe fallback."""
    cleaned_msg = message.strip()
    if not cleaned_msg:
        return {
            "route": "smalltalk",
            "standalone_question": "",
            "sub_questions": [],
            "reason": "empty message",
        }

    try:
        cfg = config or load_config()
        schema_no_samples = _strip_samples(get_schema_text(cfg.db_path))
        system_prompt = _ROUTER_SYSTEM_PROMPT_TEMPLATE.format(
            schema_no_samples=schema_no_samples
        )
        user_prompt = _build_user_prompt(cleaned_msg, history or [])
        raw = generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.0,
            config=cfg,
        )
        return _parse_router_json(raw, cleaned_msg)
    except Exception:
        return _fallback_result(cleaned_msg)

