"""Chat orchestrator dispatching routed questions to RAG, NL2SQL, or fixed replies."""

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
import json
import math
from typing import Any

import pandas as pd

from chat import sessions
from chat.router import route_question
from config import Config, load_config
from pipeline.run import answer_question
from rag.answerer import answer as rag_answer

DISCLAIMER = "AI-generated; verify against the source Directions"
MAX_MESSAGE_CHARS = 500
MAX_EXCERPT_CHARS = 300

_SMALLTALK_REPLY = (
    "Hello! I can help you with questions about the RBI KYC Directions 2025 "
    "or run analytics queries on the local customer database."
)
_OUT_OF_SCOPE_REPLY = (
    "I can only answer questions about the RBI KYC Directions 2025 "
    "(rules, thresholds, definitions, and procedures) or query the local customer database "
    "(counts, breakdowns, and trends). Please ask a question on one of those topics."
)
_HYBRID_PENDING_ERROR = (
    "Hybrid questions combining RBI rules and customer data arrive in step 2D."
)


@dataclass
class ChatResponse:
    """Structured response returned by ``orchestrator.handle`` and ``POST /api/chat``."""

    route: str
    standalone_question: str
    answer: str
    coverage: str
    reason: str
    citations: list[dict[str, str]] = field(default_factory=list)
    sql: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    row_count: int = 0
    chart: dict[str, Any] | None = None
    attempts: list[str] = field(default_factory=list)
    error: str | None = None
    disclaimer: str = DISCLAIMER

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict representation."""
        return asdict(self)


def _to_json_value(value: Any) -> Any:
    """Convert numpy/pandas/date values into JSON-safe Python primitives."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def _serialize_dataframe(df: pd.DataFrame, max_rows: int) -> tuple[list[str], list[list[Any]], int]:
    """Serialize a DataFrame into (columns, rows, row_count) capped at max_rows."""
    if df.empty:
        return [str(c) for c in df.columns], [], 0

    capped = df.head(max_rows)
    columns = [str(col) for col in capped.columns]
    rows = [
        [_to_json_value(cell) for cell in row]
        for row in capped.itertuples(index=False, name=None)
    ]
    return columns, rows, len(rows)


def _build_citation_excerpts(
    citations: list[dict[str, str]],
    chunks_used: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Attach a 300-char chunk excerpt to each verified citation."""
    chunk_by_para = {
        str(c.get("para_path", "")): str(c.get("text", ""))
        for c in chunks_used
    }
    enriched: list[dict[str, str]] = []
    for cite in citations:
        para_path = str(cite.get("para_path", ""))
        pages = str(cite.get("pages", ""))
        text = chunk_by_para.get(para_path, "")
        enriched.append(
            {
                "para_path": para_path,
                "pages": pages,
                "excerpt": text[:MAX_EXCERPT_CHARS],
            }
        )
    return enriched


def handle(
    session_id: str,
    message: str,
    config: Config | None = None,
) -> ChatResponse:
    """Validate input, route the question, execute the target handler, and save turn."""
    cleaned_sid = session_id.strip()
    if not cleaned_sid:
        raise ValueError("session_id must not be empty.")

    cleaned_msg = message.strip()
    if not cleaned_msg or len(cleaned_msg) > MAX_MESSAGE_CHARS:
        raise ValueError(f"message must be between 1 and {MAX_MESSAGE_CHARS} characters.")

    cfg = config or load_config()
    history = sessions.get_history(cleaned_sid)
    route_res = route_question(cleaned_msg, history=history, config=cfg)

    route = str(route_res["route"])
    standalone = str(route_res.get("standalone_question") or cleaned_msg)
    sub_questions = list(route_res.get("sub_questions") or [])
    router_reason = str(route_res.get("reason") or "ok")
    is_router_fallback = router_reason == "fallback"

    if route == "rules":
        rag_res = rag_answer(
            standalone,
            sub_questions=sub_questions or None,
            config=cfg,
        )
        ans_text = str(rag_res.get("answer") or "")
        cov = str(rag_res.get("coverage") or "none")
        if cov == "none" and standalone.strip() != cleaned_msg:
            ans_text = (
                f'{ans_text.rstrip()} I searched for: "{standalone}". '
                "If you meant something different, please ask it in full."
            ).strip()
        res_reason = "router_fallback" if is_router_fallback else str(rag_res.get("reason") or "ok")
        citations = _build_citation_excerpts(
            list(rag_res.get("citations") or []),
            list(rag_res.get("chunks_used") or []),
        )
        err = ans_text if cov == "error" else None
        response = ChatResponse(
            route=route,
            standalone_question=standalone,
            answer=ans_text,
            coverage=cov,
            reason=res_reason,
            citations=citations,
            error=err,
        )
    elif route == "data":
        pipe_res = answer_question(standalone, config=cfg)
        columns, rows, row_count = _serialize_dataframe(pipe_res.dataframe, max_rows=cfg.max_rows)
        chart_payload: dict[str, Any] | None = None
        if pipe_res.figure is not None:
            chart_payload = {
                "spec": pipe_res.chart_spec,
                "figure": json.loads(pipe_res.figure.to_json()),
            }
        attempt_errors = [
            str(attempt["error"])
            for attempt in pipe_res.attempts
            if isinstance(attempt, dict) and attempt.get("error")
        ]
        ans_text = pipe_res.explanation or ""
        res_reason = "router_fallback" if is_router_fallback else ("error" if pipe_res.error else "ok")
        response = ChatResponse(
            route=route,
            standalone_question=standalone,
            answer=ans_text,
            coverage="none" if pipe_res.error else "full",
            reason=res_reason,
            sql=pipe_res.sql or None,
            columns=columns,
            rows=rows,
            row_count=row_count,
            chart=chart_payload,
            attempts=attempt_errors,
            error=pipe_res.error,
        )
    elif route == "both":
        response = ChatResponse(
            route=route,
            standalone_question=standalone,
            answer="",
            coverage="none",
            reason="router_fallback" if is_router_fallback else router_reason,
            error=_HYBRID_PENDING_ERROR,
        )
    elif route == "smalltalk":
        response = ChatResponse(
            route=route,
            standalone_question=standalone,
            answer=_SMALLTALK_REPLY,
            coverage="full",
            reason="router_fallback" if is_router_fallback else router_reason,
        )
    else:
        response = ChatResponse(
            route="out_of_scope",
            standalone_question=standalone,
            answer=_OUT_OF_SCOPE_REPLY,
            coverage="none",
            reason="router_fallback" if is_router_fallback else router_reason,
        )

    sessions.append_turn(
        session_id=cleaned_sid,
        user_message=cleaned_msg,
        route=response.route,
        answer_text=response.answer,
    )
    return response

