"""Optional Plotly chart specification generator and figure builder."""

import json
import re
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import Config
from llm.client import generate
from llm.models import for_task
from llm.prompts import CHART_SUGGESTION_SYSTEM_PROMPT, build_chart_user_prompt

MAX_CHART_ROWS = 50
PREVIEW_ROWS = 5
VALID_CHARTS: frozenset[str] = frozenset({"bar", "line", "pie"})
_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def _build_preview(df: pd.DataFrame) -> str:
    """Build a compact preview with column names, dtypes, and the first 5 rows."""
    cols = ", ".join(f"{col} ({dtype})" for col, dtype in df.dtypes.items())
    head_str = df.head(PREVIEW_ROWS).to_string(index=False)
    return f"Row count: {len(df)}\nColumns: {cols}\nFirst {min(len(df), PREVIEW_ROWS)} rows:\n{head_str}"


def _parse_and_validate_spec(raw: str, df: pd.DataFrame, question: str) -> dict[str, Any]:
    """Parse LLM JSON output and validate chart type, columns, and numeric y-axis."""
    cleaned = raw.strip()
    fence_match = _JSON_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return {"chart": "none"}

    if not isinstance(parsed, dict):
        return {"chart": "none"}

    chart = str(parsed.get("chart", "")).strip().lower()
    if chart not in VALID_CHARTS:
        return {"chart": "none"}

    x_col = parsed.get("x")
    y_col = parsed.get("y")
    if not isinstance(x_col, str) or not isinstance(y_col, str):
        return {"chart": "none"}

    if x_col not in df.columns or y_col not in df.columns:
        return {"chart": "none"}

    if not pd.api.types.is_numeric_dtype(df[y_col]):
        return {"chart": "none"}

    title = parsed.get("title")
    title_str = title.strip() if isinstance(title, str) and title.strip() else question.strip()

    return {
        "chart": chart,
        "x": x_col,
        "y": y_col,
        "title": title_str,
    }


def suggest_chart(
    question: str,
    df: pd.DataFrame,
    config: Config | None = None,
) -> dict[str, Any]:
    """Suggest a validated Plotly chart spec, or ``{"chart": "none"}``."""
    if df.empty or len(df) <= 1 or len(df) > MAX_CHART_ROWS or df.shape[1] < 2:
        return {"chart": "none"}

    if df.select_dtypes(include="number").empty:
        return {"chart": "none"}

    preview_text = _build_preview(df)
    user_prompt = build_chart_user_prompt(question=question, preview_text=preview_text)
    raw = generate(
        system_prompt=CHART_SUGGESTION_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.0,
        config=for_task(config, "chart"),
    )
    return _parse_and_validate_spec(raw, df=df, question=question)


def build_figure(spec: dict[str, Any], df: pd.DataFrame) -> go.Figure | None:
    """Build a Plotly Figure from a validated chart spec, or return None."""
    chart = spec.get("chart")
    if chart not in VALID_CHARTS or df.empty:
        return None

    x_col = spec.get("x")
    y_col = spec.get("y")
    if (
        not isinstance(x_col, str)
        or not isinstance(y_col, str)
        or x_col not in df.columns
        or y_col not in df.columns
        or not pd.api.types.is_numeric_dtype(df[y_col])
    ):
        return None

    title = str(spec.get("title") or f"{y_col} by {x_col}")

    if chart == "bar":
        return px.bar(df, x=x_col, y=y_col, title=title)
    if chart == "line":
        return px.line(df, x=x_col, y=y_col, title=title, markers=True)
    if chart == "pie":
        return px.pie(df, names=x_col, values=y_col, title=title)
    return None
