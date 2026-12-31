"""FastAPI HTTP API exposing the nl2sql pipeline."""

from collections import defaultdict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date, datetime
import json
import logging
import math
import re
import threading
import time
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import pandas as pd
from pydantic import BaseModel, Field, field_validator

from cache import clear_all_caches, get_all_cache_stats
from chat import orchestrator, sessions
from chat.wiki_fileback import WikiSaveError, save_answer_page
from config import Config, load_config
from db.schema import get_schema_text
from llm import models, usage_meter
from llm.switcher import services_to_try, set_switching
from pipeline.run import Result, answer_question

MAX_REQUEST_BYTES = 16_384
RATE_LIMIT_MAX_REQUESTS = 30
RATE_LIMIT_WINDOW_SECONDS = 60.0

logger = logging.getLogger(__name__)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_text_input(value: str) -> str:
    """Strip ASCII control characters (preserving tabs/newlines) and outer whitespace."""
    return _CONTROL_CHARS_RE.sub("", value).strip()


_rate_lock = threading.Lock()
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    """Clear in-memory rate limit buckets (for tests)."""
    with _rate_lock:
        _rate_buckets.clear()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Let the web app switch AI services by itself while it is running."""
    set_switching(True)
    yield
    set_switching(False)


app = FastAPI(title="nl2sql API", lifespan=lifespan)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Never expose Python stack traces or internal exception details to API clients."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
    )


@app.middleware("http")
async def request_guards_middleware(request: Request, call_next: Any) -> Any:
    """Enforce max request body size and per-IP rate limit (30 req/min)."""
    content_len = request.headers.get("content-length")
    if content_len is not None:
        try:
            if int(content_len) > MAX_REQUEST_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request payload too large."},
                )
        except ValueError:
            pass

    if request.url.path in ("/api/usage", "/api/models"):  # Only read saved values, so not counted.
        return await call_next(request)

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _rate_lock:
        bucket = _rate_buckets[client_ip]
        cutoff = now - RATE_LIMIT_WINDOW_SECONDS
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_MAX_REQUESTS:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded (30 requests per minute)."},
            )
        bucket.append(now)

    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _check_model(name: str) -> str:
    """Return the model name if the app knows it."""
    if name != "auto" and name not in models.MODELS:
        raise ValueError("Unknown model.")
    return name


class AskRequest(BaseModel):
    """Request body for POST /api/ask."""

    question: str = Field(..., min_length=1, max_length=500)
    model: str = "auto"  # "auto", or a name from GET /api/models.

    @field_validator("model")
    @classmethod
    def _must_be_known(cls, value: str) -> str:
        return _check_model(value)

    @field_validator("question")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        cleaned = sanitize_text_input(value)
        if not cleaned:
            raise ValueError("Question must not be empty.")
        return cleaned


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    session_id: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=500)
    model: str = "auto"  # "auto", or a name from GET /api/models.

    @field_validator("model")
    @classmethod
    def _must_be_known(cls, value: str) -> str:
        return _check_model(value)

    @field_validator("session_id", "message")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        cleaned = sanitize_text_input(value)
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class ResetChatRequest(BaseModel):
    """Request body for POST /api/chat/reset."""

    session_id: str = Field(..., min_length=1, max_length=100)

    @field_validator("session_id")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        cleaned = sanitize_text_input(value)
        if not cleaned:
            raise ValueError("session_id must not be empty.")
        return cleaned


class SaveToWikiRequest(BaseModel):
    """Request body for POST /api/wiki/save."""

    session_id: str = Field(..., min_length=1, max_length=100)
    question: str = Field(..., min_length=1, max_length=2000)

    @field_validator("session_id", "question")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        cleaned = sanitize_text_input(value)
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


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


def _serialize_result(result: Result, max_rows: int) -> dict[str, Any]:
    """Convert a pipeline Result into the JSON response shape for /api/ask."""
    columns, rows, row_count = _serialize_dataframe(result.dataframe, max_rows=max_rows)

    chart_payload: dict[str, Any] | None = None
    if result.figure is not None:
        chart_payload = {
            "spec": result.chart_spec,
            "figure": json.loads(result.figure.to_json()),
        }

    attempt_errors = [
        str(attempt["error"])
        for attempt in result.attempts
        if isinstance(attempt, dict) and attempt.get("error")
    ]

    return {
        "question": result.question,
        "sql": result.sql or None,
        "columns": columns,
        "rows": rows,
        "row_count": row_count,
        "explanation": result.explanation or None,
        "chart": chart_payload,
        "attempts": attempt_errors,
        "error": result.error,
        "cache": result.cache,
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}


@app.get("/api/usage")
def usage() -> dict[str, Any]:
    """Return the calls and tokens left and used for each AI service, main service first."""
    cfg = load_config()
    in_use = services_to_try(cfg)[0].llm_provider
    names = [name for name in (cfg.llm_provider, cfg.llm_backup_provider) if name]
    if cfg.llm_smart_models:
        in_use = usage_meter.last_used()
        names = [m.provider for m in models.available()]
    return {
        "services": [
            {"name": name, "in_use": name == in_use, **usage_meter.summary(name)} for name in names
        ]
    }


@app.get("/api/models")
def model_list() -> dict[str, Any]:
    """Return the models the user can pick. The list is empty when LLM_SMART_MODELS is off."""
    usable = models.available() if load_config().llm_smart_models else []
    return {"models": [{"name": m.provider, "label": m.label} for m in usable]}


def _config_for(model: str) -> Config:
    """Return the settings for one question and start its list of models used."""
    usage_meter.start_question()
    cfg = load_config()
    if model == "auto" or not cfg.llm_smart_models:
        return cfg
    # Saved SQL may come from another model, so a picked model always answers afresh.
    return replace(cfg, llm_choice=model, cache_enabled=False)


def _models_used() -> list[str]:
    """Return the labels of the models that answered the current question."""
    used = usage_meter.services_used()
    return [models.MODELS[name].label if name in models.MODELS else name for name in used]


@app.get("/api/schema")
def schema() -> dict[str, str]:
    """Return the prompt-ready database schema text."""
    cfg = load_config()
    return {"schema_text": get_schema_text(cfg.db_path)}


@app.post("/api/ask")
def ask(payload: AskRequest) -> dict[str, Any]:
    """Run the nl2sql pipeline for a user question and return JSON-safe results."""
    cfg = _config_for(payload.model)
    result = answer_question(payload.question, config=cfg)
    return {**_serialize_result(result, max_rows=cfg.max_rows), "models_used": _models_used()}


@app.post("/api/chat")
def chat(payload: ChatRequest) -> dict[str, Any]:
    """Route and execute a chat turn, returning a JSON-safe ChatResponse."""
    cfg = _config_for(payload.model)
    result = orchestrator.handle(
        session_id=payload.session_id,
        message=payload.message,
        config=cfg,
    )
    return {**result.to_dict(), "models_used": _models_used()}


@app.post("/api/chat/reset")
def chat_reset(payload: ResetChatRequest) -> dict[str, Any]:
    """Clear in-memory conversation history for ``session_id``."""
    cleared = sessions.reset_session(payload.session_id)
    return {"status": "ok", "session_id": payload.session_id, "cleared": cleared}


@app.post("/api/wiki/save")
def wiki_save(payload: SaveToWikiRequest) -> dict[str, str]:
    """File a rules answer this server gave earlier in the session as a wiki answers/ page."""
    record = sessions.get_savable_answer(payload.session_id, payload.question)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail="This answer is no longer available. Please ask the question again.",
        )
    try:
        return save_answer_page(
            question=payload.question,
            answer=str(record["answer"]),
            cited_paras=list(record["cited_paras"]),
            related_pages=list(record["related_pages"]),
        )
    except WikiSaveError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/cache/stats")
def cache_stats() -> dict[str, Any]:
    """Return in-memory or Hazelcast cache statistics."""
    cfg = load_config()
    stats = get_all_cache_stats(cfg)
    return {
        "enabled": cfg.cache_enabled,
        "backend": stats.get("backend", cfg.cache_backend),
        "max_entries": cfg.cache_max_entries,
        "ttl_seconds": cfg.cache_ttl_seconds,
        "caches": stats.get("maps", {}),
    }


@app.post("/api/cache/clear")
def cache_clear() -> dict[str, Any]:
    """Clear all caches."""
    cfg = load_config()
    cleared = clear_all_caches(cfg)
    return {"status": "ok", "cleared": cleared}
