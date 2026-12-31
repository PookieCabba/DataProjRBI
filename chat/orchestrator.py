"""Chat orchestrator dispatching routed questions to RAG, NL2SQL, or fixed replies."""

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
import json
import logging
import math
import re
from typing import Any

import pandas as pd

from cache.sql_cache import get_cached_explanation, set_cached_explanation
from chat import sessions
from chat.context import CONTEXT_MAX_TOKENS, render_compact_context
from chat.hybrid import run_hybrid
from chat.router import route_question
from chat.state import DataSessionState, build_data_state
from chat.wiki_answerer import get_rules_answer
from config import NOTEBOOK_MODES, Config, load_config
from db.schema import get_schema_text
from llm.client import generate
from llm.models import for_task
from pipeline.charts import build_figure, suggest_chart
from pipeline.executor import SQLExecutionError, execute_sql
from pipeline.explainer import explain
from pipeline.run import MAX_ATTEMPTS, _get_allowed_tables, answer_question
from pipeline.sql_generator import generate_sql
from pipeline.validator import validate_sql
from rag.answerer import (
    AI_BUSY_MESSAGE,
    AI_NOT_CONFIGURED_MESSAGE,
    answer as rag_answer,
    call_with_single_retry,
    classify_llm_error,
    log_llm_failure,
    user_message_for_error_reason,
)
from rag.source_text import format_source_text

logger = logging.getLogger(__name__)
_last_related_sections: dict[str, list[dict[str, str]]] = {}

DISCLAIMER = "AI-generated; verify against the source Directions"
MAX_MESSAGE_CHARS = 500
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_SMALLTALK_REPLY = (
    "Hello! I can help you with questions about the RBI KYC Directions 2025 "
    "or run analytics queries on the local customer database."
)
_OUT_OF_SCOPE_REPLY = (
    "I can only answer questions about the RBI KYC Directions 2025 "
    "(rules, thresholds, definitions, and procedures) or query the local customer database "
    "(counts, breakdowns, and trends). Please ask a question on one of those topics."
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
    followup_type: str | None = None
    source: str | None = None
    cache: dict[str, str] | None = None
    context_tokens: int = 0
    related_sections: list[dict[str, str]] = field(default_factory=list)
    rules: list[dict[str, Any]] = field(default_factory=list)
    data_question: str | None = None
    assumptions: list[str] = field(default_factory=list)
    missing_data: list[str] = field(default_factory=list)
    can_save_to_wiki: bool = False
    steps: list[dict[str, str]] = field(default_factory=list)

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
    """Attach the full source paragraph to each verified citation."""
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
                "excerpt": format_source_text(text),
            }
        )
    return enriched


_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)
_VALID_FILTER_OPS: frozenset[str] = frozenset({"==", "!=", ">", ">=", "<", "<=", "contains"})
_VALID_CHART_TYPES: frozenset[str] = frozenset({"bar", "line", "pie"})

_TRANSFORM_SYSTEM_PROMPT = """You translate a user's follow-up request about an existing query result into a JSON list of pandas operations.
Only use the provided columns. Do NOT invent columns.
Allowed operations:
- {"op": "sort", "column": "<col>", "ascending": true|false}
- {"op": "limit", "n": <positive integer>}
- {"op": "filter", "column": "<col>", "operator": "==|!=|>|>=|<|<=|contains", "value": <value>}
- {"op": "add_percentage", "column": "<numeric_col>", "name": "<optional_col_name>"}
- {"op": "chart", "type": "bar|line|pie", "x": "<col>", "y": "<numeric_col>", "title": "<optional_title>"}

Return ONLY a valid JSON array of operation objects (e.g. [{"op": "sort", "column": "count", "ascending": false}, {"op": "limit", "n": 3}]).
If the request cannot be satisfied using only the stored columns and allowed operations, return []."""


def _parse_transform_ops(raw: str) -> list[dict[str, Any]] | None:
    """Parse a JSON list of transform operations, or return None if invalid."""
    cleaned = raw.strip()
    fence_match = _JSON_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return None

    if isinstance(parsed, dict) and isinstance(parsed.get("ops"), list):
        parsed = parsed["ops"]

    if not isinstance(parsed, list) or not parsed:
        return None

    if not all(isinstance(item, dict) and isinstance(item.get("op"), str) for item in parsed):
        return None

    return parsed


def _apply_transform_ops(
    df: pd.DataFrame,
    ops: list[dict[str, Any]],
    standalone: str,
) -> tuple[pd.DataFrame, dict[str, Any] | None]:
    """Validate and apply transform ops on ``df``. Raises ValueError if any op is impossible."""
    result_df = df.copy()
    chart_spec: dict[str, Any] | None = None

    for item in ops:
        op = str(item.get("op", "")).strip().lower()
        if op == "sort":
            col = item.get("column")
            if not isinstance(col, str) or col not in result_df.columns:
                raise ValueError(f"Unknown sort column: {col}")
            ascending = bool(item.get("ascending", True))
            result_df = result_df.sort_values(
                by=col, ascending=ascending, kind="mergesort"
            ).reset_index(drop=True)

        elif op == "limit":
            n = item.get("n")
            if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
                raise ValueError(f"Invalid limit n: {n}")
            result_df = result_df.head(n).reset_index(drop=True)

        elif op == "filter":
            col = item.get("column")
            operator = item.get("operator")
            if not isinstance(col, str) or col not in result_df.columns:
                raise ValueError(f"Unknown filter column: {col}")
            if not isinstance(operator, str) or operator not in _VALID_FILTER_OPS:
                raise ValueError(f"Unsupported filter operator: {operator}")
            if "value" not in item:
                raise ValueError("Filter op missing 'value'")
            val = item["value"]

            series = result_df[col]
            if operator == "contains":
                mask = series.astype(str).str.contains(str(val), case=False, na=False)
            elif operator in {">", ">=", "<", "<="}:
                if not pd.api.types.is_numeric_dtype(series):
                    raise ValueError(f"Numeric comparison on non-numeric column: {col}")
                try:
                    num_val = float(val)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Non-numeric filter value: {val}") from exc
                if operator == ">":
                    mask = series > num_val
                elif operator == ">=":
                    mask = series >= num_val
                elif operator == "<":
                    mask = series < num_val
                else:
                    mask = series <= num_val
            else:
                if pd.api.types.is_numeric_dtype(series):
                    try:
                        cmp_val: Any = float(val)
                    except (TypeError, ValueError):
                        cmp_val = val
                else:
                    cmp_val = val
                mask = (series == cmp_val) if operator == "==" else (series != cmp_val)

            result_df = result_df.loc[mask].reset_index(drop=True)

        elif op == "add_percentage":
            col = item.get("column")
            if not isinstance(col, str) or col not in result_df.columns:
                raise ValueError(f"Unknown percentage column: {col}")
            if not pd.api.types.is_numeric_dtype(result_df[col]):
                raise ValueError(f"Percentage column is not numeric: {col}")
            raw_name = item.get("name")
            pct_col = raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else f"{col}_pct"
            total = result_df[col].sum()
            if pd.isna(total) or total == 0:
                result_df[pct_col] = 0.0
            else:
                result_df[pct_col] = (result_df[col] / total * 100.0).round(2)

        elif op == "chart":
            chart_type = str(item.get("type", "")).strip().lower()
            x_col = item.get("x")
            y_col = item.get("y")
            if chart_type not in _VALID_CHART_TYPES:
                raise ValueError(f"Invalid chart type: {chart_type}")
            if not isinstance(x_col, str) or x_col not in result_df.columns:
                raise ValueError(f"Invalid chart x column: {x_col}")
            if not isinstance(y_col, str) or y_col not in result_df.columns:
                raise ValueError(f"Invalid chart y column: {y_col}")
            if not pd.api.types.is_numeric_dtype(result_df[y_col]):
                raise ValueError(f"Chart y column is not numeric: {y_col}")
            title = item.get("title")
            chart_spec = {
                "chart": chart_type,
                "x": x_col,
                "y": y_col,
                "title": title.strip() if isinstance(title, str) and title.strip() else standalone,
            }
        else:
            raise ValueError(f"Unsupported transform op: {op}")

    return result_df, chart_spec


def _explain_with_cache(
    question: str,
    sql: str,
    df: pd.DataFrame,
    cfg: Config,
) -> tuple[str, str]:
    """Return ``(explanation, cache_status)`` using the explanation cache when enabled."""
    if cfg.cache_enabled:
        cached = get_cached_explanation(
            sql,
            question,
            max_entries=cfg.cache_max_entries,
            ttl_seconds=cfg.cache_ttl_seconds,
            config=cfg,
        )
        if cached is not None:
            return cached, "hit"

    explanation = explain(question=question, sql=sql, df=df, config=cfg)
    if cfg.cache_enabled:
        set_cached_explanation(
            sql,
            question,
            explanation,
            max_entries=cfg.cache_max_entries,
            ttl_seconds=cfg.cache_ttl_seconds,
            config=cfg,
        )
    return explanation, "miss"


def _run_refine_sql(
    last_data: DataSessionState,
    followup_message: str,
    standalone: str,
    cfg: Config,
) -> tuple[str, pd.DataFrame, list[str], str | None, str, dict[str, Any] | None, dict[str, str]]:
    """Modify previous SQL via SQL generator, then validate, execute, retry, and explain."""
    schema_text = get_schema_text(cfg.db_path)
    allowed_tables = _get_allowed_tables(cfg)
    cache_meta = {"sql": "miss", "result": "miss", "explanation": "miss"}

    refine_prompt = (
        f"Previous question: {last_data.standalone_question}\n"
        f"Previous SQL:\n{last_data.sql}\n"
        f"Follow-up request: {followup_message}\n"
        "Instruction: modify the previous SQL to satisfy the new request; keep everything else."
    )

    attempts: list[dict[str, Any]] = []
    last_sql: str | None = None
    last_error: str | None = None
    final_sql = ""
    df = pd.DataFrame()
    error: str | None = None

    for attempt_num in range(1, MAX_ATTEMPTS + 1):
        sql = generate_sql(
            question=refine_prompt,
            schema_text=schema_text,
            config=cfg,
            failed_sql=last_sql,
            error_message=last_error,
        )
        if sql == "CANNOT_ANSWER":
            err = "This question cannot be answered from the available database schema."
            attempts.append({"attempt": attempt_num, "sql": sql, "error": err})
            final_sql, error = sql, err
            break

        is_valid, reason = validate_sql(sql, allowed_tables)
        if not is_valid:
            attempts.append({"attempt": attempt_num, "sql": sql, "error": reason})
            last_sql, last_error = sql, reason
            continue

        try:
            df = execute_sql(sql, config=cfg, cache_meta=cache_meta)
            attempts.append({"attempt": attempt_num, "sql": sql, "error": None})
            final_sql = sql
            error = None
            break
        except SQLExecutionError as exc:
            err = str(exc)
            attempts.append({"attempt": attempt_num, "sql": sql, "error": err})
            last_sql, last_error = sql, err
    else:
        final_sql = last_sql or ""
        error = f"Query failed after {MAX_ATTEMPTS} attempts. Last error: {last_error}"

    attempt_errors = [
        str(a["error"]) for a in attempts if isinstance(a, dict) and a.get("error")
    ]
    if error:
        return final_sql, df, attempt_errors, error, "", None, cache_meta

    explanation, expl_status = _explain_with_cache(
        question=standalone, sql=final_sql, df=df, cfg=cfg
    )
    cache_meta["explanation"] = expl_status
    chart_spec = suggest_chart(question=standalone, df=df, config=cfg)
    figure = build_figure(chart_spec, df)
    chart_payload: dict[str, Any] | None = None
    if figure is not None:
        chart_payload = {"spec": chart_spec, "figure": json.loads(figure.to_json())}

    return final_sql, df, attempt_errors, None, explanation, chart_payload, cache_meta


def _handle_data_route(
    session_id: str,
    cleaned_msg: str,
    standalone: str,
    followup_type: str | None,
    is_router_fallback: bool,
    cfg: Config,
) -> ChatResponse:
    """Dispatch a ``data`` route turn across new_query, refine_sql, transform_result, explain_result."""
    last_data = sessions.get_last_data_state(session_id)
    effective_followup = followup_type

    if effective_followup == "explain_result" and last_data is not None:
        try:
            explanation, expl_status = call_with_single_retry(
                _explain_with_cache,
                question=cleaned_msg,
                sql=last_data.sql,
                df=last_data.dataframe,
                cfg=cfg,
            )
        except Exception as exc:
            reason = classify_llm_error(exc)
            log_llm_failure(reason, exc)
            msg = user_message_for_error_reason(reason)
            return ChatResponse(
                route="data",
                standalone_question=standalone,
                answer=msg,
                coverage="error",
                reason=reason,
                error=msg,
                followup_type=effective_followup,
                source="previous_result",
            )
        columns, rows, row_count = _serialize_dataframe(
            last_data.dataframe, max_rows=cfg.max_rows
        )
        return ChatResponse(
            route="data",
            standalone_question=standalone,
            answer=explanation,
            coverage="full",
            reason="router_fallback" if is_router_fallback else "ok",
            sql=last_data.sql or None,
            columns=columns,
            rows=rows,
            row_count=row_count,
            followup_type=effective_followup,
            source="previous_result",
            cache={"sql": "hit", "result": "hit", "explanation": expl_status},
        )

    if (
        effective_followup == "transform_result"
        and last_data is not None
        and len(last_data.dataframe) >= cfg.max_rows
    ):
        logger.info(
            "transform_result on a capped result (%d rows >= MAX_ROWS %d); using refine_sql instead",
            len(last_data.dataframe),
            cfg.max_rows,
        )
        effective_followup = "refine_sql"

    if effective_followup == "transform_result" and last_data is not None:
        try:
            user_prompt = (
                f"Columns and dtypes: {last_data.summary_stats.get('dtypes')}\n"
                f"Row count: {last_data.row_count}\n"
                f"Follow-up request: {cleaned_msg}\nJSON:"
            )
            raw_ops = generate(
                system_prompt=_TRANSFORM_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                temperature=0.0,
                config=for_task(cfg, "sql"),
            )
            ops = _parse_transform_ops(raw_ops)
            if not ops:
                raise ValueError("No valid transform operations returned.")

            transformed_df, chart_spec = _apply_transform_ops(
                last_data.dataframe, ops, standalone=standalone
            )
            chart_payload: dict[str, Any] | None = None
            if chart_spec is not None:
                figure = build_figure(chart_spec, transformed_df)
                if figure is None:
                    raise ValueError("Chart figure could not be built for transformed DataFrame.")
                chart_payload = {"spec": chart_spec, "figure": json.loads(figure.to_json())}

            explanation, expl_status = _explain_with_cache(
                question=cleaned_msg,
                sql=last_data.sql,
                df=transformed_df,
                cfg=cfg,
            )
            sessions.set_last_data_state(
                session_id,
                build_data_state(
                    question=cleaned_msg,
                    standalone_question=standalone,
                    sql=last_data.sql,
                    dataframe=transformed_df,
                ),
            )
            columns, rows, row_count = _serialize_dataframe(
                transformed_df, max_rows=cfg.max_rows
            )
            return ChatResponse(
                route="data",
                standalone_question=standalone,
                answer=explanation,
                coverage="full",
                reason="router_fallback" if is_router_fallback else "ok",
                sql=last_data.sql or None,
                columns=columns,
                rows=rows,
                row_count=row_count,
                chart=chart_payload,
                followup_type="transform_result",
                source="previous_result",
                cache={"sql": "hit", "result": "hit", "explanation": expl_status},
            )
        except Exception as exc:
            if classify_llm_error(exc) == "config_error":
                log_llm_failure("config_error", exc)
                return ChatResponse(
                    route="data",
                    standalone_question=standalone,
                    answer=AI_NOT_CONFIGURED_MESSAGE,
                    coverage="error",
                    reason="config_error",
                    error=AI_NOT_CONFIGURED_MESSAGE,
                    followup_type="transform_result",
                    source="previous_result",
                )
            logger.info("transform_result impossible (%s); falling back to refine_sql", exc)
            effective_followup = "refine_sql"

    if effective_followup == "refine_sql" and last_data is not None:
        try:
            sql, df, attempt_errors, error, explanation, chart_payload, cache_meta = (
                call_with_single_retry(
                    _run_refine_sql,
                    last_data=last_data,
                    followup_message=cleaned_msg,
                    standalone=standalone,
                    cfg=cfg,
                )
            )
        except Exception as exc:
            reason = classify_llm_error(exc)
            log_llm_failure(reason, exc)
            msg = user_message_for_error_reason(reason)
            return ChatResponse(
                route="data",
                standalone_question=standalone,
                answer=msg,
                coverage="error",
                reason=reason,
                error=msg,
                followup_type="refine_sql",
                source="db",
            )
        if not error:
            sessions.set_last_data_state(
                session_id,
                build_data_state(
                    question=cleaned_msg,
                    standalone_question=standalone,
                    sql=sql,
                    dataframe=df,
                ),
            )
        columns, rows, row_count = _serialize_dataframe(df, max_rows=cfg.max_rows)
        res_reason = "router_fallback" if is_router_fallback else ("error" if error else "ok")
        return ChatResponse(
            route="data",
            standalone_question=standalone,
            answer=explanation,
            coverage="none" if error else "full",
            reason=res_reason,
            sql=sql or None,
            columns=columns,
            rows=rows,
            row_count=row_count,
            chart=chart_payload,
            attempts=attempt_errors,
            error=error,
            followup_type="refine_sql",
            source="db",
            cache=cache_meta,
        )

    try:
        pipe_res = call_with_single_retry(answer_question, standalone, config=cfg)
    except Exception as exc:
        reason = classify_llm_error(exc)
        log_llm_failure(reason, exc)
        msg = user_message_for_error_reason(reason)
        return ChatResponse(
            route="data",
            standalone_question=standalone,
            answer=msg,
            coverage="error",
            reason=reason,
            error=msg,
            followup_type=effective_followup,
            source="db",
        )
    if pipe_res.error and (
        pipe_res.error.startswith("Failed to generate or run SQL:")
        or pipe_res.error.startswith("Configuration error:")
    ):
        wrapped_exc = RuntimeError(pipe_res.error)
        reason = classify_llm_error(wrapped_exc)
        log_llm_failure(reason, wrapped_exc)
        msg = user_message_for_error_reason(reason)
        return ChatResponse(
            route="data",
            standalone_question=standalone,
            answer=msg,
            coverage="error",
            reason=reason,
            error=msg,
            followup_type=effective_followup,
            source="db",
        )
    if not pipe_res.error:
        sessions.set_last_data_state(
            session_id,
            build_data_state(
                question=cleaned_msg,
                standalone_question=standalone,
                sql=pipe_res.sql,
                dataframe=pipe_res.dataframe,
            ),
        )
    columns, rows, row_count = _serialize_dataframe(pipe_res.dataframe, max_rows=cfg.max_rows)
    chart_payload = None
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
    return ChatResponse(
        route="data",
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
        followup_type=effective_followup,
        source="db",
        cache=pipe_res.cache,
    )


def handle(
    session_id: str,
    message: str,
    config: Config | None = None,
) -> ChatResponse:
    """Validate input, route the question, execute the target handler, and save turn."""
    cleaned_sid = _CONTROL_CHARS_RE.sub("", session_id).strip()
    if not cleaned_sid:
        raise ValueError("session_id must not be empty.")

    cleaned_msg = _CONTROL_CHARS_RE.sub("", message).strip()
    if not cleaned_msg or len(cleaned_msg) > MAX_MESSAGE_CHARS:
        raise ValueError(f"message must be between 1 and {MAX_MESSAGE_CHARS} characters.")

    cfg = config or load_config()
    history = sessions.get_history(cleaned_sid)
    ctx = sessions.get_context(cleaned_sid)
    compact_context_str, context_tokens = render_compact_context(
        ctx, max_tokens=CONTEXT_MAX_TOKENS
    )
    prev_route = ctx.topic_state.get("last_route")
    try:
        route_res = route_question(
            cleaned_msg,
            history=history,
            config=cfg,
            compact_context=compact_context_str,
            prev_route=prev_route,
        )
    except Exception as exc:
        reason = classify_llm_error(exc)
        log_llm_failure(reason, exc)
        msg = user_message_for_error_reason(reason)
        return ChatResponse(
            route="error",
            standalone_question=cleaned_msg,
            answer=msg,
            coverage="error",
            reason=reason,
            error=msg,
            context_tokens=context_tokens,
        )

    route = str(route_res["route"])
    standalone = str(route_res.get("standalone_question") or cleaned_msg)
    sub_questions = list(route_res.get("sub_questions") or [])
    router_reason = str(route_res.get("reason") or "ok")
    is_router_fallback = router_reason == "fallback"

    if route == "rules":
        is_followup_with_anchors = (
            not bool(route_res.get("is_new_topic", False))
            and bool(ctx.topic_state.get("anchor_paras"))
        )
        anchor_paras = (
            list(ctx.topic_state["anchor_paras"]) if is_followup_with_anchors else None
        )
        try:
            rag_res = call_with_single_retry(
                get_rules_answer,
                standalone,
                sub_questions=sub_questions or None,
                anchor_paras=anchor_paras,
                config=cfg,
                rag_fn=rag_answer,
            )
        except Exception as exc:
            reason = classify_llm_error(exc)
            log_llm_failure(reason, exc)
            rag_res = {
                "answer": user_message_for_error_reason(reason),
                "citations": [],
                "related_sections": [],
                "coverage": "error",
                "reason": reason,
                "chunks_used": [],
            }
        cov = str(rag_res.get("coverage") or "none")
        if cov == "error":
            raw_reason = str(rag_res.get("reason") or "llm_error")
            reason = (
                raw_reason
                if raw_reason in {"config_error", "rate_limited", "service_busy", "timeout", "llm_error"}
                else classify_llm_error(RuntimeError(raw_reason))
            )
            msg = user_message_for_error_reason(reason)
            response = ChatResponse(
                route=route,
                standalone_question=standalone,
                answer=msg,
                coverage="error",
                reason=reason,
                citations=[],
                error=msg,
                related_sections=[],
            )
        else:
            ans_text = str(rag_res.get("answer") or "")
            res_reason = (
                "router_fallback" if is_router_fallback else str(rag_res.get("reason") or "ok")
            )
            citations = _build_citation_excerpts(
                list(rag_res.get("citations") or []),
                list(rag_res.get("chunks_used") or []),
            )
            related_sections = list(rag_res.get("related_sections") or [])
            _last_related_sections[cleaned_sid] = related_sections
            response = ChatResponse(
                route=route,
                standalone_question=standalone,
                answer=ans_text,
                coverage=cov,
                reason=res_reason,
                citations=citations,
                error=None,
                related_sections=related_sections,
                steps=list(rag_res.get("steps") or []),
            )
            if (
                cov == "full"
                and citations
                and not rag_res.get("unverified_citations")
                and cfg.rules_mode not in NOTEBOOK_MODES  # Keep NotebookLM's answers out of the wiki.
            ):
                sessions.add_savable_answer(
                    cleaned_sid,
                    standalone,
                    {
                        "answer": ans_text,
                        "cited_paras": [c["para_path"] for c in citations],
                        "related_pages": list(rag_res.get("wiki_pages") or []),
                    },
                )
                response.can_save_to_wiki = True
    elif route == "data":
        response = _handle_data_route(
            session_id=cleaned_sid,
            cleaned_msg=cleaned_msg,
            standalone=standalone,
            followup_type=route_res.get("followup_type"),
            is_router_fallback=is_router_fallback,
            cfg=cfg,
        )
    elif route == "both":
        is_followup_with_anchors = (
            not bool(route_res.get("is_new_topic", False))
            and bool(ctx.topic_state.get("anchor_paras"))
        )
        anchor_paras = (
            list(ctx.topic_state["anchor_paras"]) if is_followup_with_anchors else None
        )
        hybrid_res = run_hybrid(
            standalone_question=standalone,
            sub_questions=sub_questions or None,
            anchor_paras=anchor_paras,
            config=cfg,
        )
        if hybrid_res.coverage == "error":
            response = ChatResponse(
                route=route,
                standalone_question=standalone,
                answer=hybrid_res.answer,
                coverage="error",
                reason=hybrid_res.reason,
                citations=hybrid_res.citations,
                error=hybrid_res.error,
                source="hybrid",
                rules=hybrid_res.rules,
                data_question=hybrid_res.data_question,
                assumptions=hybrid_res.assumptions,
                missing_data=hybrid_res.missing_data,
            )
        else:
            if hybrid_res.sql and not hybrid_res.error:
                sessions.set_last_data_state(
                    cleaned_sid,
                    build_data_state(
                        question=cleaned_msg,
                        standalone_question=hybrid_res.data_question or standalone,
                        sql=hybrid_res.sql,
                        dataframe=hybrid_res.dataframe,
                    ),
                )
            columns, rows, row_count = _serialize_dataframe(
                hybrid_res.dataframe, max_rows=cfg.max_rows
            )
            chart_payload = None
            if hybrid_res.figure is not None:
                chart_payload = {
                    "spec": hybrid_res.chart_spec,
                    "figure": json.loads(hybrid_res.figure.to_json()),
                }
            if hybrid_res.related_sections:
                _last_related_sections[cleaned_sid] = hybrid_res.related_sections
            res_reason = "router_fallback" if is_router_fallback else hybrid_res.reason
            response = ChatResponse(
                route=route,
                standalone_question=standalone,
                answer=hybrid_res.answer,
                coverage=hybrid_res.coverage,
                reason=res_reason,
                citations=hybrid_res.citations,
                sql=hybrid_res.sql,
                columns=columns,
                rows=rows,
                row_count=row_count,
                chart=chart_payload,
                attempts=hybrid_res.attempts,
                error=hybrid_res.error,
                source="hybrid",
                cache=hybrid_res.cache,
                related_sections=hybrid_res.related_sections,
                rules=hybrid_res.rules,
                data_question=hybrid_res.data_question,
                assumptions=hybrid_res.assumptions,
                missing_data=hybrid_res.missing_data,
                steps=hybrid_res.steps,
            )
    elif route == "ack":
        last_topic = str(ctx.topic_state.get("subject") or "").strip() or "your previous question"
        last_related = _last_related_sections.get(cleaned_sid, [])
        if last_related:
            steps = [
                f"Ask about Para {sec.get('para_path', '')} (p. {sec.get('pages', '')})"
                + (f" — {sec['section_title']}" if sec.get("section_title") else "")
                for sec in last_related[:3]
            ]
            steps_text = "; ".join(steps)
        else:
            steps_text = (
                f"ask a follow-up about {last_topic}; "
                "ask for specific thresholds or timelines; "
                "or ask a new KYC or customer data question"
            )
        response = ChatResponse(
            route=route,
            standalone_question=standalone,
            answer=f"Got it — continuing from \"{last_topic}\". Next, you can: {steps_text}.",
            coverage="full",
            reason="router_fallback" if is_router_fallback else router_reason,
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

    response.context_tokens = context_tokens
    if response.coverage == "error":
        return response

    sessions.append_turn(
        session_id=cleaned_sid,
        user_message=cleaned_msg,
        route=response.route,
        answer_text=response.answer,
    )
    sessions.update_context(
        session_id=cleaned_sid,
        user_message=cleaned_msg,
        standalone_question=standalone,
        route=response.route,
        answer_text=response.answer,
        cited_paras=[str(c.get("para_path", "")) for c in response.citations if c.get("para_path")],
        coverage=response.coverage,
        sql=response.sql,
        is_new_topic=bool(route_res.get("is_new_topic", False)),
    )
    return response

