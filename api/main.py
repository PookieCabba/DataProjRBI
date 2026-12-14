"""FastAPI HTTP API exposing the nl2sql pipeline."""

from datetime import date, datetime
import json
import math
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
from pydantic import BaseModel, Field, field_validator

from config import load_config
from db.schema import get_schema_text
from pipeline.run import Result, answer_question

app = FastAPI(title="nl2sql API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    """Request body for POST /api/ask."""

    question: str = Field(..., min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be empty.")
        return value.strip()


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
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}


@app.get("/api/schema")
def schema() -> dict[str, str]:
    """Return the prompt-ready database schema text."""
    cfg = load_config()
    return {"schema_text": get_schema_text(cfg.db_path)}


@app.post("/api/ask")
def ask(payload: AskRequest) -> dict[str, Any]:
    """Run the nl2sql pipeline for a user question and return JSON-safe results."""
    cfg = load_config()
    result = answer_question(payload.question, config=cfg)
    return _serialize_result(result, max_rows=cfg.max_rows)
