"""Result explanation stage (DataFrame-only, never touches the database)."""

import pandas as pd

from config import Config, load_config
from llm.client import generate
from llm.models import for_task
from llm.prompts import EXPLAINER_SYSTEM_PROMPT, build_explainer_user_prompt

MAX_SAMPLE_ROWS = 20


def _build_dataframe_summary(df: pd.DataFrame, max_rows: int) -> str:
    """Build a compact text summary of ``df`` without sending more than 20 rows."""
    row_count = len(df)
    columns_desc = ", ".join(f"{col} ({dtype})" for col, dtype in df.dtypes.items())

    lines: list[str] = [
        f"Row count: {row_count}",
        f"Columns: {columns_desc}",
    ]
    if row_count >= max_rows:
        lines.append(
            f"Truncation note: Result reached the MAX_ROWS cap ({max_rows}); "
            "the full dataset may contain additional rows."
        )

    numeric_df = df.select_dtypes(include="number")
    if not numeric_df.empty:
        lines.append("Numeric column statistics:")
        for col in numeric_df.columns:
            series = numeric_df[col].dropna()
            if series.empty:
                lines.append(f"  - {col}: all values are null")
            else:
                lines.append(
                    f"  - {col}: min={series.min()}, max={series.max()}, "
                    f"mean={series.mean():.2f}, sum={series.sum()}"
                )

    preview = df.head(MAX_SAMPLE_ROWS).to_string(index=False)
    lines.append(f"First {min(row_count, MAX_SAMPLE_ROWS)} row(s):\n{preview}")
    return "\n".join(lines)


def explain(
    question: str,
    sql: str,
    df: pd.DataFrame,
    config: Config | None = None,
) -> str:
    """Explain query results in 3-5 plain-English sentences using only ``df``."""
    if df.empty:
        return "The query returned no matching records, so there are no results to explain."

    cfg = config or load_config()
    summary_text = _build_dataframe_summary(df, max_rows=cfg.max_rows)
    user_prompt = build_explainer_user_prompt(
        question=question,
        sql=sql,
        summary_text=summary_text,
    )
    reply = generate(
        system_prompt=EXPLAINER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.2,
        config=for_task(cfg, "explain"),
    )
    return reply.replace("**", "")  # The app shows plain text, so bold marks would appear as stars.
