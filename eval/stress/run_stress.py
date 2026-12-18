"""Stress test runner replaying scripted conversations through chat.orchestrator.handle.

Usage:
    ./venv/bin/python eval/stress/run_stress.py
    ./venv/bin/python eval/stress/run_stress.py --provider groq --limit 10 --pace-seconds 2
    ./venv/bin/python eval/stress/run_stress.py --sessions 10 --turns-a 40 --turns-b 15
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import chat.orchestrator as orchestrator
from chat import sessions
from chat.context import CONTEXT_MAX_TOKENS, estimate_tokens
import chat.router as chat_router
from config import Config, load_config
import llm.client as llm_client
from llm.client import LLMConfigError
import pipeline.charts as pipeline_charts
import pipeline.explainer as pipeline_explainer
import pipeline.sql_generator as pipeline_sql_generator
import rag.answerer as rag_answerer
from rag.retriever import search as rag_search

REPORT_DIR = Path("eval/stress")
DEFAULT_TPM_LIMIT = 6000

_THREAD_STATE = threading.local()

_TOPIC_RE = re.compile(r"^\s*subject:\s*(.+)$", re.MULTILINE)
_LAST_ROUTE_RE = re.compile(r"^\s*last_route:\s*(\S+)", re.MULTILINE)
_CURRENT_MSG_RE = re.compile(r"Current Message:\s*(.+?)\nJSON:\s*$", re.DOTALL)
_PARA_TAG_RE = re.compile(r"\[Para\s+([^,\]]+),\s*pp?\.\s*([^\]]+)\]")


@dataclass(frozen=True)
class ScriptTurn:
    """Single scripted turn in a stress-test conversation."""

    message: str
    earlier_topic_keywords: tuple[str, ...] = ()
    expected_route: str | None = None
    is_late_followup: bool = False


@dataclass
class LLMCallRecord:
    """Per-LLM-call token breakdown across prompt parts using ``estimate_tokens``."""

    session: str
    turn: int
    call_type: str
    system_instructions_tokens: int
    few_shot_examples_tokens: int
    schema_tokens: int
    retrieved_chunks_tokens: int
    history_tokens: int
    user_message_tokens: int
    total_tokens: int


@dataclass
class TurnRecord:
    """Logged metrics for one executed turn."""

    session: str
    turn: int
    route: str
    context_tokens: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    retrieved_chunk_count: int
    latency_ms: float
    cache_hit: bool
    error: str
    reason: str = "ok"
    standalone_question: str = ""
    message: str = ""
    earlier_topic_keywords: tuple[str, ...] = ()
    expected_route: str | None = None
    is_late_followup: bool = False
    router_failed: bool = False
    call_records: tuple[LLMCallRecord, ...] = ()

    @property
    def total_prompt_tokens(self) -> int:
        """Backwards-compatible alias for prompt_tokens."""
        return self.prompt_tokens


# ---------------------------------------------------------------------------
# Scripted scenarios
# ---------------------------------------------------------------------------


def build_scenario_a_turns(num_turns: int = 40) -> list[ScriptTurn]:
    """Build 40-turn mixed conversation with late follow-ups for topic-resolution checks."""
    turns: list[ScriptTurn] = [
        # 1-5: Rules + follow-ups
        ScriptTurn("What are the periodic KYC updation intervals for customers?"),
        ScriptTurn("and for minors?", earlier_topic_keywords=("periodic", "updation")),
        ScriptTurn("what about high-risk customers?", earlier_topic_keywords=("periodic", "updation")),
        ScriptTurn("Hi there!"),
        ScriptTurn("How many customers are there by gender?"),
        # 6-10: Data + follow-ups + smalltalk
        ScriptTurn("only the top 5"),
        ScriptTurn("and for minors?", earlier_topic_keywords=("customer", "gender")),
        ScriptTurn("What is the weather in Mumbai today?"),
        ScriptTurn("What are the V-CIP requirements for customer onboarding?"),
        ScriptTurn("what documents are needed for that?", earlier_topic_keywords=("v-cip", "onboarding")),
        # 11-15: Data + age sorting + out-of-scope
        ScriptTurn("List customers with their date of birth and age."),
        ScriptTurn("sort that by age", expected_route="data"),
        ScriptTurn("Thanks, that helps!"),
        ScriptTurn("What is the current RBI repo rate?"),
        ScriptTurn("Count senior citizens by gender."),
        # 16-20: Rules + follow-ups + data
        ScriptTurn("and for minors?", earlier_topic_keywords=("senior", "gender")),
        ScriptTurn("What are the beneficial owner thresholds for companies?"),
        ScriptTurn("what about trusts?", earlier_topic_keywords=("beneficial", "owner")),
        ScriptTurn("Show customer counts by pincode."),
        ScriptTurn("only the top 5"),
        # 21-25: Mixed rules, smalltalk, data
        ScriptTurn("Good morning!"),
        ScriptTurn("What is simplified due diligence under the RBI KYC Directions?"),
        ScriptTurn("when does it apply?", earlier_topic_keywords=("simplified", "diligence")),
        ScriptTurn("How many customers were created each year?"),
        ScriptTurn("show as a bar chart"),
        # 26-30: Out-of-scope, rules, data
        ScriptTurn("Write a Python quicksort function."),
        ScriptTurn("What are the rules for dormant or inoperative accounts?"),
        ScriptTurn("how can they be reactivated?", earlier_topic_keywords=("dormant", "inoperative", "account")),
        ScriptTurn("Show customer counts by pincode."),
        ScriptTurn("only females"),
        # 31-34: Late-session rules & data switches
        ScriptTurn("What are the enhanced due diligence rules for Politically Exposed Persons?"),
        ScriptTurn("and for their close relatives?", earlier_topic_keywords=("politically", "exposed", "due diligence")),
        ScriptTurn("How many customers are there by gender?"),
        ScriptTurn("What are the wire transfer originator information rules?"),
        # 35-40: Late follow-ups specifically evaluated in summary
        ScriptTurn(
            "and for cross-border transfers?",
            earlier_topic_keywords=("wire", "originator"),
            expected_route="rules",
            is_late_followup=True,
        ),
        ScriptTurn("List customers with their date of birth and age."),
        ScriptTurn(
            "sort that by age",
            earlier_topic_keywords=("customer", "birth", "dob"),
            expected_route="data",
            is_late_followup=True,
        ),
        ScriptTurn(
            "and for minors?",
            earlier_topic_keywords=("customer", "age", "birth", "dob"),
            expected_route="data",
            is_late_followup=True,
        ),
        ScriptTurn("What is the train schedule from Pune to Goa?"),
        ScriptTurn("Thanks!"),
    ]
    if num_turns <= len(turns):
        return turns[:num_turns]
    extended = list(turns)
    while len(extended) < num_turns:
        extended.append(turns[len(extended) % len(turns)])
    return extended[:num_turns]


def build_scenario_b_turns(num_turns: int = 15) -> list[ScriptTurn]:
    """Build 15-turn mixed conversation for parallel sessions."""
    base = [
        ScriptTurn("What are the periodic KYC updation intervals for customers?"),
        ScriptTurn("and for minors?"),
        ScriptTurn("How many customers are there by gender?"),
        ScriptTurn("only the top 5"),
        ScriptTurn("Hi!"),
        ScriptTurn("What are the V-CIP requirements for customer onboarding?"),
        ScriptTurn("what documents are needed for that?"),
        ScriptTurn("List customers with their date of birth and age."),
        ScriptTurn("sort that by age"),
        ScriptTurn("What is the weather in Delhi today?"),
        ScriptTurn("Count senior citizens by gender."),
        ScriptTurn("and for minors?"),
        ScriptTurn("Show customer counts by pincode."),
        ScriptTurn("Thanks!"),
        ScriptTurn("What are the rules for dormant or inoperative accounts?"),
    ]
    if num_turns <= len(base):
        return base[:num_turns]
    extended = list(base)
    while len(extended) < num_turns:
        extended.append(base[len(extended) % len(base)])
    return extended[:num_turns]


def build_scenario_c_message(word_count: int = 3000) -> str:
    """Build a very long message of ``word_count`` words."""
    prefix = "Please explain the RBI KYC Directions rules for"
    prefix_words = len(prefix.split())
    filler_count = max(1, word_count - prefix_words)
    return prefix + " " + " ".join(["customers"] * filler_count)


# ---------------------------------------------------------------------------
# Deterministic Mock LLM (exercise full orchestrator/RAG/NL2SQL path)
# ---------------------------------------------------------------------------


def _mock_router_response(user_prompt: str) -> str:
    msg_match = _CURRENT_MSG_RE.search(user_prompt)
    msg = msg_match.group(1).strip() if msg_match else user_prompt.strip()
    lower = msg.lower()

    subj_match = _TOPIC_RE.search(user_prompt)
    subject = subj_match.group(1).strip() if subj_match else ""
    route_match = _LAST_ROUTE_RE.search(user_prompt)
    last_route = route_match.group(1).strip() if route_match else ""

    if any(w in lower for w in ("hi!", "hi there", "good morning", "thanks", "thank you")):
        return json.dumps(
            {
                "route": "smalltalk",
                "standalone_question": msg,
                "sub_questions": [],
                "reason": "Greeting or thanks.",
                "is_new_topic": True,
            }
        )

    if any(w in lower for w in ("weather", "repo rate", "quicksort", "train schedule")):
        return json.dumps(
            {
                "route": "out_of_scope",
                "standalone_question": msg,
                "sub_questions": [],
                "reason": "Out of scope.",
                "is_new_topic": True,
            }
        )

    is_followup = (
        lower.startswith(("and ", "what about", "when ", "how can", "only "))
        or "sort that" in lower
        or "bar chart" in lower
        or "for that" in lower
    )
    if is_followup and last_route in ("rules", "data"):
        qualifier = msg.rstrip("?!. ")
        standalone = f"{subject.rstrip('?!. ')} ({qualifier})?" if subject else msg
        if last_route == "data":
            if any(w in lower for w in ("sort that", "top ", "bar chart")):
                ftype = "transform_result"
            else:
                ftype = "refine_sql"
            return json.dumps(
                {
                    "route": "data",
                    "standalone_question": standalone,
                    "sub_questions": [],
                    "reason": "Follow-up on previous data query.",
                    "is_new_topic": False,
                    "followup_type": ftype,
                }
            )
        return json.dumps(
            {
                "route": "rules",
                "standalone_question": standalone,
                "sub_questions": [standalone],
                "reason": "Follow-up on previous rules topic.",
                "is_new_topic": False,
            }
        )

    if any(
        w in lower
        for w in (
            "how many",
            "count ",
            "list customers",
            "show customer",
            "pincode",
            "by gender",
            "date of birth",
            "sort that by age",
        )
    ):
        return json.dumps(
            {
                "route": "data",
                "standalone_question": msg,
                "sub_questions": [],
                "reason": "Customer database query.",
                "is_new_topic": True,
                "followup_type": "new_query" if last_route == "data" else None,
            }
        )

    return json.dumps(
        {
            "route": "rules",
            "standalone_question": msg,
            "sub_questions": [msg],
            "reason": "RBI KYC Directions question.",
            "is_new_topic": True,
        }
    )


def _mock_rag_response(user_prompt: str) -> str:
    tags = _PARA_TAG_RE.findall(user_prompt)
    if tags:
        para_path, pages = tags[0]
        cite_tag = f"[Para {para_path}, p. {pages}]"
        cited = [para_path]
    else:
        cite_tag = "[Para 1, p. 1]"
        cited = ["1"]

    ans = (
        "According to the Updated as on November 27, 2026 Directions, regulated entities "
        f"must comply with the prescribed KYC requirements {cite_tag}."
    )
    return json.dumps(
        {
            "parts": [
                {
                    "question_part": "KYC requirement",
                    "covered": True,
                    "answer": ans,
                }
            ],
            "answer": ans,
            "cited_paras": cited,
            "coverage": "full",
        }
    )


def _mock_sql_response(user_prompt: str) -> str:
    lower = user_prompt.lower()
    if "age" in lower or "date of birth" in lower or "dob" in lower:
        if "minor" in lower:
            return (
                "SELECT UCIC, CUSTOMER_NAME, CUST_GENDER, DOB_DOI, "
                "CAST((julianday('now') - julianday(DOB_DOI)) / 365.25 AS INTEGER) AS age "
                "FROM customer WHERE MINOR_FLAG = 'Y' ORDER BY DOB_DOI DESC LIMIT 20"
            )
        return (
            "SELECT UCIC, CUSTOMER_NAME, CUST_GENDER, DOB_DOI, "
            "CAST((julianday('now') - julianday(DOB_DOI)) / 365.25 AS INTEGER) AS age "
            "FROM customer ORDER BY DOB_DOI DESC LIMIT 20"
        )
    if "minor" in lower:
        return (
            "SELECT CUST_GENDER, COUNT(*) AS customer_count "
            "FROM customer WHERE MINOR_FLAG = 'Y' GROUP BY CUST_GENDER ORDER BY customer_count DESC"
        )
    if "senior" in lower:
        return (
            "SELECT CUST_GENDER, COUNT(*) AS senior_count "
            "FROM customer WHERE SENIOR_CITIZEN_FLAG IN ('S', 'SS') "
            "GROUP BY CUST_GENDER ORDER BY senior_count DESC"
        )
    if "pincode" in lower:
        if "female" in lower:
            return (
                "SELECT COM_AREA_PINCODE, COUNT(*) AS customer_count "
                "FROM customer WHERE CUST_GENDER = 'F' "
                "GROUP BY COM_AREA_PINCODE ORDER BY customer_count DESC LIMIT 10"
            )
        return (
            "SELECT COM_AREA_PINCODE, COUNT(*) AS customer_count "
            "FROM customer GROUP BY COM_AREA_PINCODE ORDER BY customer_count DESC LIMIT 10"
        )
    if "each year" in lower or "creation" in lower:
        return (
            "SELECT strftime('%Y', CUSTOMER_CREATION_DATE) AS creation_year, "
            "COUNT(*) AS customer_count FROM customer GROUP BY creation_year ORDER BY creation_year"
        )
    return (
        "SELECT CUST_GENDER, COUNT(*) AS customer_count "
        "FROM customer GROUP BY CUST_GENDER ORDER BY customer_count DESC"
    )


def _mock_transform_response(user_prompt: str) -> str:
    lower = user_prompt.lower()
    if "sort" in lower and "age" in lower:
        return json.dumps([{"op": "sort", "column": "age", "ascending": True}])
    if "top 5" in lower or "top" in lower:
        return json.dumps([{"op": "limit", "n": 5}])
    if "bar chart" in lower or "chart" in lower:
        return json.dumps(
            [
                {
                    "op": "chart",
                    "type": "bar",
                    "x": "creation_year",
                    "y": "customer_count",
                    "title": "Customers by Year",
                }
            ]
        )
    return "[]"


def _mock_generate(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.0,
    config: Config | None = None,
    log_path: Path = llm_client.DEFAULT_LOG_PATH,
    max_output_tokens: int | None = None,
) -> str:
    if "intent router" in system_prompt.lower():
        reply = _mock_router_response(user_prompt)
    elif "Know Your Customer Directions" in system_prompt:
        reply = _mock_rag_response(user_prompt)
    elif "JSON list of pandas operations" in system_prompt:
        reply = _mock_transform_response(user_prompt)
    elif "SQLite analyst" in system_prompt or "SQLite SELECT" in system_prompt:
        reply = _mock_sql_response(user_prompt)
    elif "chart" in system_prompt.lower():
        reply = '{"chart": "none"}'
    else:
        reply = "Query completed against the customer database."

    p_tok = estimate_tokens(system_prompt) + estimate_tokens(user_prompt)
    c_tok = estimate_tokens(reply)
    llm_client.record_usage(p_tok, c_tok, p_tok + c_tok)
    return reply


# ---------------------------------------------------------------------------
# Instrumentation wrappers (thread-safe per-turn metrics)
# ---------------------------------------------------------------------------


def _classify_call_type(system_prompt: str) -> str:
    """Identify LLM call type: 'router', 'sql', 'answer', 'explain', or 'other'."""
    if "intent router" in system_prompt.lower():
        return "router"
    if "Know Your Customer Directions" in system_prompt:
        return "answer"
    if "SQLite analyst" in system_prompt or "SQLite SELECT" in system_prompt:
        return "sql"
    if "banking data analyst explaining" in system_prompt:
        return "explain"
    if "JSON list of pandas operations" in system_prompt:
        return "transform"
    if "data visualization assistant" in system_prompt:
        return "chart"
    return "other"


def analyze_prompt_tokens(system_prompt: str, user_prompt: str) -> dict[str, Any]:
    """Decompose ``system_prompt`` and ``user_prompt`` into prompt-part token counts."""
    call_type = _classify_call_type(system_prompt)
    sys_inst_text = ""
    examples_text = ""
    schema_text = ""
    chunks_text = ""
    history_text = ""
    user_msg_text = ""

    if call_type == "router":
        schema_idx = system_prompt.find("Database Schema")
        inst_idx = system_prompt.find("Instructions:")
        ex_idx = system_prompt.find("Examples:")
        if schema_idx != -1 and inst_idx != -1 and inst_idx > schema_idx:
            sys_inst_before = system_prompt[:schema_idx]
            schema_text = system_prompt[schema_idx:inst_idx]
            if ex_idx != -1 and ex_idx > inst_idx:
                sys_inst_text = sys_inst_before + system_prompt[inst_idx:ex_idx]
                examples_text = system_prompt[ex_idx:]
            else:
                sys_inst_text = sys_inst_before + system_prompt[inst_idx:]
        else:
            sys_inst_text = system_prompt

        cur_idx = user_prompt.find("Current Message:")
        if cur_idx != -1:
            history_text = user_prompt[:cur_idx]
            user_msg_text = user_prompt[cur_idx:]
        else:
            user_msg_text = user_prompt

    elif call_type == "sql":
        ex_idx = system_prompt.find("Examples:")
        if ex_idx != -1:
            sys_inst_text = system_prompt[:ex_idx]
            examples_text = system_prompt[ex_idx:]
        else:
            sys_inst_text = system_prompt

        q_idx = user_prompt.find("\n\nQuestion:")
        if user_prompt.startswith("Database Schema:") and q_idx != -1:
            schema_text = user_prompt[:q_idx]
            user_msg_text = user_prompt[q_idx:]
        else:
            user_msg_text = user_prompt

    elif call_type == "answer":
        sys_inst_text = system_prompt
        q_idx = user_prompt.find("\n\nQuestion:")
        if (
            user_prompt.startswith("Excerpts:")
            or "<EXCERPTS_DATA>" in user_prompt
        ) and q_idx != -1:
            chunks_text = user_prompt[:q_idx]
            user_msg_text = user_prompt[q_idx:]
        else:
            user_msg_text = user_prompt

    else:
        # explain, transform, chart, other
        sys_inst_text = system_prompt
        user_msg_text = user_prompt

    sys_t = estimate_tokens(sys_inst_text)
    ex_t = estimate_tokens(examples_text)
    sch_t = estimate_tokens(schema_text)
    chk_t = estimate_tokens(chunks_text)
    hist_t = estimate_tokens(history_text)
    usr_t = estimate_tokens(user_msg_text)

    return {
        "call_type": call_type,
        "system_instructions_tokens": sys_t,
        "few_shot_examples_tokens": ex_t,
        "schema_tokens": sch_t,
        "retrieved_chunks_tokens": chk_t,
        "history_tokens": hist_t,
        "user_message_tokens": usr_t,
        "total_tokens": sys_t + ex_t + sch_t + chk_t + hist_t + usr_t,
    }


def _reset_turn_metrics(session_id: str = "", turn_idx: int = 0) -> None:
    _THREAD_STATE.session_id = session_id
    _THREAD_STATE.turn_idx = turn_idx
    _THREAD_STATE.prompt_tokens = 0
    _THREAD_STATE.completion_tokens = 0
    _THREAD_STATE.total_tokens = 0
    _THREAD_STATE.retrieved_chunks = 0
    _THREAD_STATE.router_failed = False
    _THREAD_STATE.call_records = []


def _install_instrumentation(provider: str) -> Any:
    """Wrap LLM generate(), route_question(), and rag_answer() for thread-safe per-turn metrics."""
    orig_generate = llm_client.generate
    orig_rag_answer = orchestrator.rag_answer
    orig_route_question = orchestrator.route_question

    target_modules = [
        llm_client,
        chat_router,
        orchestrator,
        rag_answerer,
        pipeline_sql_generator,
        pipeline_explainer,
        pipeline_charts,
    ]
    saved_generates = {mod: getattr(mod, "generate") for mod in target_modules}

    def wrapped_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
        log_path: Path = llm_client.DEFAULT_LOG_PATH,
        max_output_tokens: int | None = None,
    ) -> str:
        llm_client.clear_last_usage()
        breakdown = analyze_prompt_tokens(system_prompt, user_prompt)
        call_rec = LLMCallRecord(
            session=str(getattr(_THREAD_STATE, "session_id", "")),
            turn=int(getattr(_THREAD_STATE, "turn_idx", 0)),
            call_type=breakdown["call_type"],
            system_instructions_tokens=breakdown["system_instructions_tokens"],
            few_shot_examples_tokens=breakdown["few_shot_examples_tokens"],
            schema_tokens=breakdown["schema_tokens"],
            retrieved_chunks_tokens=breakdown["retrieved_chunks_tokens"],
            history_tokens=breakdown["history_tokens"],
            user_message_tokens=breakdown["user_message_tokens"],
            total_tokens=breakdown["total_tokens"],
        )
        records_list = getattr(_THREAD_STATE, "call_records", None)
        if isinstance(records_list, list):
            records_list.append(call_rec)

        if provider == "mock":
            reply = _mock_generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                config=config,
                log_path=log_path,
                max_output_tokens=max_output_tokens,
            )
        else:
            reply = orig_generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                config=config,
                log_path=log_path,
                max_output_tokens=max_output_tokens,
            )

        usage = llm_client.get_last_usage()
        if usage is not None:
            _THREAD_STATE.prompt_tokens = getattr(_THREAD_STATE, "prompt_tokens", 0) + int(
                usage.get("prompt_tokens", 0)
            )
            _THREAD_STATE.completion_tokens = getattr(_THREAD_STATE, "completion_tokens", 0) + int(
                usage.get("completion_tokens", 0)
            )
            _THREAD_STATE.total_tokens = getattr(_THREAD_STATE, "total_tokens", 0) + int(
                usage.get("total_tokens", 0)
            )
        return reply

    def wrapped_route_question(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            res = orig_route_question(*args, **kwargs)
        except Exception:
            _THREAD_STATE.router_failed = True
            raise
        if str(res.get("reason") or "") == "fallback":
            _THREAD_STATE.router_failed = True
        return res

    def wrapped_rag_answer(*args: Any, **kwargs: Any) -> dict[str, Any]:
        res = orig_rag_answer(*args, **kwargs)
        chunks = res.get("chunks_used") or []
        _THREAD_STATE.retrieved_chunks = len(chunks)
        return res

    for mod in target_modules:
        setattr(mod, "generate", wrapped_generate)
    orchestrator.route_question = wrapped_route_question
    orchestrator.rag_answer = wrapped_rag_answer

    def restore() -> None:
        for mod, fn in saved_generates.items():
            setattr(mod, "generate", fn)
        orchestrator.route_question = orig_route_question
        orchestrator.rag_answer = orig_rag_answer

    return restore


# ---------------------------------------------------------------------------
# Late follow-up evaluation
# ---------------------------------------------------------------------------


def evaluate_late_followup(record: TurnRecord) -> str:
    """Return 'PASS', 'FAIL', or 'SKIPPED' for a late follow-up turn.

    Rules:
      - Mark SKIPPED when the router call failed (router_failed or route == 'error').
      - Pass only if standalone_question differs from the raw message and names the earlier topic.
      - Enforce expected_route when specified (e.g., 'sort that by age' must route to 'data').
    """
    if record.router_failed or record.route == "error":
        return "SKIPPED"

    norm_sq = " ".join(record.standalone_question.strip().lower().split()).rstrip("?.! ")
    norm_msg = " ".join(record.message.strip().lower().split()).rstrip("?.! ")
    if not norm_sq or norm_sq == norm_msg:
        return "FAIL"

    if record.expected_route and record.route != record.expected_route:
        return "FAIL"

    if record.earlier_topic_keywords and not any(
        kw.lower() in norm_sq for kw in record.earlier_topic_keywords
    ):
        return "FAIL"

    return "PASS"


# ---------------------------------------------------------------------------
# Execution & reporting
# ---------------------------------------------------------------------------


def _run_turn(
    session_id: str,
    turn_idx: int,
    script_turn: ScriptTurn,
    cfg: Config,
) -> TurnRecord:
    _reset_turn_metrics(session_id=session_id, turn_idx=turn_idx)
    t0 = time.perf_counter()
    try:
        resp = orchestrator.handle(session_id=session_id, message=script_turn.message, config=cfg)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        cache_hit = bool(resp.cache and any(v == "hit" for v in resp.cache.values()))
        router_failed = bool(
            getattr(_THREAD_STATE, "router_failed", False) or resp.reason == "router_fallback"
        )
        daily_hit = llm_client.was_daily_limit_reached()
        error_text = "daily limit reached" if daily_hit else (resp.error or "")
        reason_text = "daily_limit_reached" if daily_hit else resp.reason
        return TurnRecord(
            session=session_id,
            turn=turn_idx,
            route=resp.route,
            context_tokens=resp.context_tokens,
            prompt_tokens=getattr(_THREAD_STATE, "prompt_tokens", 0),
            completion_tokens=getattr(_THREAD_STATE, "completion_tokens", 0),
            total_tokens=getattr(_THREAD_STATE, "total_tokens", 0),
            retrieved_chunk_count=getattr(_THREAD_STATE, "retrieved_chunks", 0),
            latency_ms=latency_ms,
            cache_hit=cache_hit,
            error=error_text,
            reason=reason_text,
            standalone_question=resp.standalone_question,
            message=script_turn.message,
            earlier_topic_keywords=script_turn.earlier_topic_keywords,
            expected_route=script_turn.expected_route,
            is_late_followup=script_turn.is_late_followup,
            router_failed=router_failed,
            call_records=tuple(getattr(_THREAD_STATE, "call_records", [])),
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        daily_hit = bool(getattr(exc, "daily_limit_reached", False)) or llm_client.was_daily_limit_reached()
        reason = "daily_limit_reached" if daily_hit else rag_answerer.classify_llm_error(exc)
        error_text = "daily limit reached" if daily_hit else str(exc)
        return TurnRecord(
            session=session_id,
            turn=turn_idx,
            route="error",
            context_tokens=0,
            prompt_tokens=getattr(_THREAD_STATE, "prompt_tokens", 0),
            completion_tokens=getattr(_THREAD_STATE, "completion_tokens", 0),
            total_tokens=getattr(_THREAD_STATE, "total_tokens", 0),
            retrieved_chunk_count=getattr(_THREAD_STATE, "retrieved_chunks", 0),
            latency_ms=latency_ms,
            cache_hit=False,
            error=error_text,
            reason=reason,
            standalone_question="",
            message=script_turn.message,
            earlier_topic_keywords=script_turn.earlier_topic_keywords,
            expected_route=script_turn.expected_route,
            is_late_followup=script_turn.is_late_followup,
            router_failed=True,
            call_records=tuple(getattr(_THREAD_STATE, "call_records", [])),
        )


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return float(ordered[idx])


def _write_csv(records: list[TurnRecord], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "session",
        "turn",
        "route",
        "context_tokens",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "retrieved_chunk_count",
        "latency_ms",
        "cache_hit",
        "error",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow(
                {
                    "session": rec.session,
                    "turn": rec.turn,
                    "route": rec.route,
                    "context_tokens": rec.context_tokens,
                    "prompt_tokens": rec.prompt_tokens,
                    "completion_tokens": rec.completion_tokens,
                    "total_tokens": rec.total_tokens,
                    "retrieved_chunk_count": rec.retrieved_chunk_count,
                    "latency_ms": rec.latency_ms,
                    "cache_hit": rec.cache_hit,
                    "error": rec.error,
                }
            )


def _write_token_breakdown_csv(records: list[TurnRecord], out_path: Path) -> None:
    """Write per-LLM-call prompt-part token counts to CSV."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "session",
        "turn",
        "call_type",
        "system_instructions",
        "few_shot_examples",
        "schema",
        "retrieved_chunks",
        "history",
        "user_message",
        "total_tokens",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            for call in rec.call_records:
                writer.writerow(
                    {
                        "session": call.session,
                        "turn": call.turn,
                        "call_type": call.call_type,
                        "system_instructions": call.system_instructions_tokens,
                        "few_shot_examples": call.few_shot_examples_tokens,
                        "schema": call.schema_tokens,
                        "retrieved_chunks": call.retrieved_chunks_tokens,
                        "history": call.history_tokens,
                        "user_message": call.user_message_tokens,
                        "total_tokens": call.total_tokens,
                    }
                )


def _build_config(provider: str, model_override: str | None) -> Config:
    load_dotenv()
    if provider == "groq":
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise LLMConfigError(
                "Missing GROQ_API_KEY. Set GROQ_API_KEY in .env or environment before running --provider groq."
            )

    if provider == "mock":
        try:
            base = load_config()
            return Config(
                gemini_api_key=base.gemini_api_key or "mock-key",
                llm_provider="mock",
                llm_model=model_override or base.llm_model or "mock-model",
                db_path=base.db_path,
                max_rows=base.max_rows,
                query_timeout_seconds=base.query_timeout_seconds,
                embed_model=base.embed_model,
                chroma_dir=base.chroma_dir,
                rag_top_k=base.rag_top_k,
                rag_min_score=base.rag_min_score,
                rag_candidates=base.rag_candidates,
                rag_max_per_para=base.rag_max_per_para,
                rag_hybrid=base.rag_hybrid,
                rag_rrf_dense_weight=base.rag_rrf_dense_weight,
                rag_expand=base.rag_expand,
                rag_expand_max_words=base.rag_expand_max_words,
                rag_expand_min_score=base.rag_expand_min_score,
                cache_enabled=base.cache_enabled,
                cache_max_entries=base.cache_max_entries,
                cache_ttl_seconds=base.cache_ttl_seconds,
                cache_backend="memory",
                llm_reasoning_effort=base.llm_reasoning_effort,
            )
        except ValueError:
            return Config(
                gemini_api_key="mock-key",
                llm_provider="mock",
                llm_model=model_override or "mock-model",
                db_path=Path("data/nl2sql.db"),
                max_rows=500,
                query_timeout_seconds=10,
            )

    # For real providers (e.g. groq), use LLM_MODEL from config like the rest of the app.
    prev_provider = os.environ.get("LLM_PROVIDER")
    try:
        os.environ["LLM_PROVIDER"] = provider
        base = load_config()
    except ValueError as exc:
        raise LLMConfigError(str(exc)) from exc
    finally:
        if prev_provider is None:
            os.environ.pop("LLM_PROVIDER", None)
        else:
            os.environ["LLM_PROVIDER"] = prev_provider

    chosen_model = model_override or base.llm_model
    if not chosen_model:
        raise LLMConfigError("Missing LLM_MODEL in configuration.")

    return Config(
        gemini_api_key=base.gemini_api_key,
        llm_provider=provider,
        llm_model=chosen_model,
        db_path=base.db_path,
        max_rows=base.max_rows,
        query_timeout_seconds=base.query_timeout_seconds,
        embed_model=base.embed_model,
        chroma_dir=base.chroma_dir,
        rag_top_k=base.rag_top_k,
        rag_min_score=base.rag_min_score,
        rag_candidates=base.rag_candidates,
        rag_max_per_para=base.rag_max_per_para,
        rag_hybrid=base.rag_hybrid,
        rag_rrf_dense_weight=base.rag_rrf_dense_weight,
        rag_expand=base.rag_expand,
        rag_expand_max_words=base.rag_expand_max_words,
        rag_expand_min_score=base.rag_expand_min_score,
        cache_enabled=base.cache_enabled,
        cache_max_entries=base.cache_max_entries,
        cache_ttl_seconds=base.cache_ttl_seconds,
        cache_backend=base.cache_backend,
        llm_reasoning_effort=base.llm_reasoning_effort,
    )


def run_stress(
    provider: str = "mock",
    limit: int | None = None,
    num_sessions: int = 10,
    turns_a: int = 40,
    turns_b: int = 15,
    pace_seconds: float = 0.0,
    delay: float | None = None,
    model_override: str | None = None,
    scenarios: set[str] | None = None,
    report_path: Path | None = None,
) -> tuple[list[TurnRecord], Path]:
    """Execute stress scenarios and write CSV report. Stops after the first configuration error."""
    effective_pace = pace_seconds if pace_seconds > 0 else (delay or 0.0)
    active_scenarios = scenarios or {"a", "b", "c"}
    sessions.clear_all()
    cfg = _build_config(provider=provider, model_override=model_override)
    restore = _install_instrumentation(provider=provider)

    records: list[TurnRecord] = []
    remaining = limit
    abort_on_config_error = threading.Event()
    pace_lock = threading.Lock()
    started_turns = 0

    def _pace_before_turn() -> None:
        nonlocal started_turns
        with pace_lock:
            started_turns += 1
            should_sleep = started_turns > 1 and effective_pace > 0
        if should_sleep and not abort_on_config_error.is_set():
            time.sleep(effective_pace)

    try:
        if "b" in active_scenarios:
            rag_search("periodic KYC updation", k=1, config=cfg)

        if (
            "a" in active_scenarios
            and not abort_on_config_error.is_set()
            and (remaining is None or remaining > 0)
        ):
            a_turns = build_scenario_a_turns(turns_a)
            if remaining is not None:
                a_turns = a_turns[:remaining]
            executed_a = 0
            for idx, st in enumerate(a_turns, start=1):
                if abort_on_config_error.is_set():
                    break
                _pace_before_turn()
                rec = _run_turn("stress_long_1", idx, st, cfg)
                records.append(rec)
                executed_a += 1
                if rec.reason in {"config_error", "daily_limit_reached"}:
                    abort_on_config_error.set()
                    break
            if remaining is not None:
                remaining -= executed_a

        if (
            "b" in active_scenarios
            and not abort_on_config_error.is_set()
            and (remaining is None or remaining > 0)
        ):
            b_template = build_scenario_b_turns(turns_b)
            session_plans: list[tuple[str, list[ScriptTurn]]] = []
            for s_idx in range(1, num_sessions + 1):
                if remaining is not None and remaining <= 0:
                    break
                take = len(b_template) if remaining is None else min(len(b_template), remaining)
                session_plans.append((f"stress_par_{s_idx:02d}", b_template[:take]))
                if remaining is not None:
                    remaining -= take

            def run_one_session(sid: str, plan: list[ScriptTurn]) -> list[TurnRecord]:
                out: list[TurnRecord] = []
                for idx, st in enumerate(plan, start=1):
                    if abort_on_config_error.is_set():
                        break
                    _pace_before_turn()
                    if abort_on_config_error.is_set():
                        break
                    rec = _run_turn(sid, idx, st, cfg)
                    out.append(rec)
                    if rec.reason in {"config_error", "daily_limit_reached"}:
                        abort_on_config_error.set()
                        break
                return out

            with ThreadPoolExecutor(max_workers=max(1, len(session_plans))) as pool:
                futures = [pool.submit(run_one_session, sid, plan) for sid, plan in session_plans]
                for fut in as_completed(futures):
                    records.extend(fut.result())

        if (
            "c" in active_scenarios
            and not abort_on_config_error.is_set()
            and (remaining is None or remaining > 0)
        ):
            _pace_before_turn()
            long_msg = build_scenario_c_message(3000)
            rec = _run_turn("stress_oversized", 1, ScriptTurn(long_msg), cfg)
            records.append(rec)
            if rec.reason in {"config_error", "daily_limit_reached"}:
                abort_on_config_error.set()
    finally:
        restore()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = report_path or (REPORT_DIR / f"report_{timestamp}.csv")
    _write_csv(records, out_path)
    breakdown_path = out_path.with_name(
        out_path.name.replace("report_", "token_breakdown_")
        if out_path.name.startswith("report_")
        else f"{out_path.stem}_token_breakdown.csv"
    )
    _write_token_breakdown_csv(records, breakdown_path)
    return records, out_path


def summarize_records(
    records: list[TurnRecord],
    tpm_limit: int | None = None,
) -> dict[str, Any]:
    """Compute structured summary metrics across ``records``."""
    ctx_tokens = [float(r.context_tokens) for r in records]
    latencies = [r.latency_ms for r in records]
    max_ctx = int(max(ctx_tokens)) if ctx_tokens else 0
    p95_ctx = round(_percentile(ctx_tokens, 95), 2)
    over_budget = [r for r in records if r.context_tokens > CONTEXT_MAX_TOKENS]
    p50_lat = round(_percentile(latencies, 50), 2)
    p95_lat = round(_percentile(latencies, 95), 2)
    errors = [r for r in records if r.error]

    avg_prompt = round(sum(r.prompt_tokens for r in records) / len(records), 2) if records else 0.0
    avg_completion = (
        round(sum(r.completion_tokens for r in records) / len(records), 2) if records else 0.0
    )
    avg_total = round(sum(r.total_tokens for r in records) / len(records), 2) if records else 0.0

    effective_tpm = (
        tpm_limit
        or llm_client.get_observed_tpm_limit()
        or int(os.getenv("LLM_TPM_LIMIT", str(DEFAULT_TPM_LIMIT)))
    )
    est_turns_per_min = round(effective_tpm / avg_total, 2) if avg_total > 0 else 0.0

    late_followups = [r for r in records if r.is_late_followup]
    late_statuses = [(r, evaluate_late_followup(r)) for r in late_followups]
    if not late_statuses:
        late_overall = "N/A"
    elif any(st == "FAIL" for _, st in late_statuses):
        late_overall = "NO"
    elif all(st == "SKIPPED" for _, st in late_statuses):
        late_overall = "SKIPPED"
    elif any(st == "SKIPPED" for _, st in late_statuses):
        late_overall = "PARTIAL (some SKIPPED)"
    else:
        late_overall = "YES"

    all_calls: list[LLMCallRecord] = [c for r in records for c in r.call_records]
    part_fields = (
        ("system_instructions", "system_instructions_tokens"),
        ("few_shot_examples", "few_shot_examples_tokens"),
        ("schema", "schema_tokens"),
        ("retrieved_chunks", "retrieved_chunks_tokens"),
        ("history", "history_tokens"),
        ("user_message", "user_message_tokens"),
    )

    by_call_type: dict[str, dict[str, float | int]] = {}
    grouped: dict[str, list[LLMCallRecord]] = {}
    for call in all_calls:
        grouped.setdefault(call.call_type, []).append(call)
    for ctype, items in sorted(grouped.items()):
        n = len(items)
        entry: dict[str, float | int] = {
            "calls": n,
            "avg_total_tokens": round(sum(c.total_tokens for c in items) / n, 1),
        }
        for label, attr in part_fields:
            entry[label] = round(sum(getattr(c, attr) for c in items) / n, 1)
        by_call_type[ctype] = entry

    avg_by_prompt_part: dict[str, float] = {}
    if all_calls:
        n_all = len(all_calls)
        for label, attr in part_fields:
            avg_by_prompt_part[label] = round(sum(getattr(c, attr) for c in all_calls) / n_all, 1)
    else:
        for label, _ in part_fields:
            avg_by_prompt_part[label] = 0.0

    return {
        "total_turns": len(records),
        "max_context_tokens": max_ctx,
        "p95_context_tokens": p95_ctx,
        "over_budget_count": len(over_budget),
        "p50_latency_ms": p50_lat,
        "p95_latency_ms": p95_lat,
        "error_count": len(errors),
        "errors": errors,
        "avg_prompt_tokens": avg_prompt,
        "avg_completion_tokens": avg_completion,
        "avg_total_tokens": avg_total,
        "tpm_limit": effective_tpm,
        "estimated_turns_per_minute": est_turns_per_min,
        "late_overall": late_overall,
        "late_statuses": late_statuses,
        "total_llm_calls": len(all_calls),
        "avg_tokens_by_call_type": by_call_type,
        "avg_tokens_by_prompt_part": avg_by_prompt_part,
        "daily_limit_reached": any(r.reason == "daily_limit_reached" for r in records),
    }


def print_summary(
    records: list[TurnRecord],
    report_path: Path,
    tpm_limit: int | None = None,
) -> dict[str, Any]:
    """Print stress test summary metrics to stdout and return summary dict."""
    summary = summarize_records(records, tpm_limit=tpm_limit)

    print("\n=== Stress Test Summary ===")
    print(f"Total turns executed : {summary['total_turns']}")
    print(f"Context tokens max   : {summary['max_context_tokens']} (budget={CONTEXT_MAX_TOKENS})")
    print(f"Context tokens p95   : {summary['p95_context_tokens']}")
    print(
        f"Over 700 budget      : {'YES' if summary['over_budget_count'] else 'NO'} "
        f"({summary['over_budget_count']} turns)"
    )
    print(f"Latency p50 / p95 ms : {summary['p50_latency_ms']} ms / {summary['p95_latency_ms']} ms")
    print(
        f"Avg tokens / turn    : {summary['avg_total_tokens']} "
        f"(prompt={summary['avg_prompt_tokens']}, completion={summary['avg_completion_tokens']})"
    )
    print(
        f"Est. turns / minute  : {summary['estimated_turns_per_minute']} "
        f"(at {summary['tpm_limit']} TPM limit)"
    )
    print(f"Error count          : {summary['error_count']}")
    if summary.get("daily_limit_reached"):
        print("Status               : daily limit reached")
    for err in summary["errors"][:5]:
        print(f"  - {err.session} turn {err.turn}: {err.error}")
    if summary["late_statuses"]:
        print(f"Late follow-ups OK   : {summary['late_overall']}")
        for r, status in summary["late_statuses"]:
            print(
                f"  - [{status}] turn {r.turn} ({r.message!r}) -> "
                f"route={r.route}, standalone={r.standalone_question!r}"
            )

    if summary["avg_tokens_by_call_type"]:
        print("\n=== Token Breakdown (Avg Tokens per Call Type & Prompt Part) ===")
        header = (
            f"{'Call Type':<11} {'Calls':>5} {'Total':>7} {'SysInst':>8} "
            f"{'FewShot':>8} {'Schema':>7} {'Chunks':>7} {'History':>8} {'UserMsg':>8}"
        )
        print(header)
        print("-" * len(header))
        for ctype, stats in summary["avg_tokens_by_call_type"].items():
            print(
                f"{ctype:<11} {stats['calls']:>5} {stats['avg_total_tokens']:>7.1f} "
                f"{stats['system_instructions']:>8.1f} {stats['few_shot_examples']:>8.1f} "
                f"{stats['schema']:>7.1f} {stats['retrieved_chunks']:>7.1f} "
                f"{stats['history']:>8.1f} {stats['user_message']:>8.1f}"
            )
        part_avgs = summary["avg_tokens_by_prompt_part"]
        print("\nAverage tokens per prompt part (across all LLM calls):")
        for part_name, val in part_avgs.items():
            print(f"  - {part_name:<20}: {val:.1f}")

    print(f"\nCSV report written   : {report_path}")
    return summary


def main() -> None:
    """CLI entrypoint for stress testing."""
    parser = argparse.ArgumentParser(description="Replay scripted stress conversations through orchestrator.")
    parser.add_argument("--provider", choices=["mock", "groq"], default="mock", help="LLM provider (default: mock)")
    parser.add_argument("--limit", type=int, default=None, help="Max total turns to execute")
    parser.add_argument("--sessions", type=int, default=10, help="Parallel sessions for scenario (b)")
    parser.add_argument("--turns-a", type=int, default=40, help="Turns for scenario (a)")
    parser.add_argument("--turns-b", type=int, default=15, help="Turns per session for scenario (b)")
    parser.add_argument("--pace-seconds", type=float, default=0.0, help="Sleep N seconds between turns")
    parser.add_argument("--delay", type=float, default=None, help="Alias for --pace-seconds")
    parser.add_argument("--tpm-limit", type=int, default=None, help="Account TPM limit for capacity estimate")
    parser.add_argument("--model", type=str, default=None, help="Override LLM model name")
    parser.add_argument("--scenarios", type=str, default="a,b,c", help="Comma-separated scenarios: a,b,c")
    args = parser.parse_args()

    selected = {s.strip().lower() for s in args.scenarios.split(",") if s.strip()}
    try:
        records, out_path = run_stress(
            provider=args.provider,
            limit=args.limit,
            num_sessions=args.sessions,
            turns_a=args.turns_a,
            turns_b=args.turns_b,
            pace_seconds=args.pace_seconds,
            delay=args.delay,
            model_override=args.model,
            scenarios=selected,
        )
    except LLMConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(2)

    print_summary(records, out_path, tpm_limit=args.tpm_limit)


if __name__ == "__main__":
    main()
