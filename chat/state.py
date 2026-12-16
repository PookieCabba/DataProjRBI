"""In-memory data result state stored per chat session for follow-up handling."""

from dataclasses import dataclass
from typing import Any

import pandas as pd

MAX_STORED_ROWS = 2000


@dataclass
class DataSessionState:
    """Snapshot of the most recent data answer in a chat session."""

    question: str
    standalone_question: str
    sql: str
    columns: list[str]
    row_count: int
    dataframe: pd.DataFrame
    summary_stats: dict[str, Any]


def build_summary_stats(df: pd.DataFrame) -> dict[str, Any]:
    """Compute compact summary statistics for a DataFrame."""
    numeric_stats: dict[str, dict[str, Any]] = {}
    numeric_df = df.select_dtypes(include="number")
    for col in numeric_df.columns:
        series = numeric_df[col].dropna()
        if series.empty:
            numeric_stats[str(col)] = {"min": None, "max": None, "mean": None, "sum": None}
        else:
            numeric_stats[str(col)] = {
                "min": series.min().item() if hasattr(series.min(), "item") else series.min(),
                "max": series.max().item() if hasattr(series.max(), "item") else series.max(),
                "mean": round(float(series.mean()), 2),
                "sum": series.sum().item() if hasattr(series.sum(), "item") else series.sum(),
            }

    return {
        "row_count": len(df),
        "columns": [str(c) for c in df.columns],
        "dtypes": {str(col): str(dtype) for col, dtype in df.dtypes.items()},
        "numeric_stats": numeric_stats,
    }


def build_data_state(
    question: str,
    standalone_question: str,
    sql: str,
    dataframe: pd.DataFrame,
) -> DataSessionState:
    """Create a ``DataSessionState`` capping the stored DataFrame at ``MAX_STORED_ROWS``."""
    capped = dataframe.head(MAX_STORED_ROWS).copy()
    columns = [str(c) for c in capped.columns]
    return DataSessionState(
        question=question,
        standalone_question=standalone_question,
        sql=sql,
        columns=columns,
        row_count=len(capped),
        dataframe=capped,
        summary_stats=build_summary_stats(capped),
    )

