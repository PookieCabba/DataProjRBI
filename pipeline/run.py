"""End-to-end pipeline orchestrator and CLI."""

import argparse
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from sqlalchemy import inspect

from config import Config, load_config
from db.connection import get_readonly_connection
from db.schema import get_schema_text
from pipeline.charts import build_figure, suggest_chart
from pipeline.executor import SQLExecutionError, execute_sql
from pipeline.explainer import explain
from pipeline.sql_generator import generate_sql
from pipeline.validator import validate_sql

MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Result:
    """Complete output from answering a natural-language question."""

    question: str
    sql: str
    dataframe: pd.DataFrame
    explanation: str
    chart_spec: dict[str, Any]
    figure: go.Figure | None
    attempts: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None


def _get_allowed_tables(config: Config) -> set[str]:
    """Return the set of table names present in the database."""
    with get_readonly_connection(config.db_path) as conn:
        return set(inspect(conn).get_table_names())


def _run_sql_with_retries(
    question: str,
    config: Config,
    max_attempts: int = MAX_ATTEMPTS,
) -> tuple[str, pd.DataFrame, list[dict[str, Any]], str | None]:
    """Run schema -> generate_sql -> validate -> execute with retries.

    Returns:
        ``(final_sql, dataframe, attempts, error_message)``.
    """
    schema_text = get_schema_text(config.db_path)
    allowed_tables = _get_allowed_tables(config)

    attempts: list[dict[str, Any]] = []
    last_sql: str | None = None
    last_error: str | None = None

    for attempt_num in range(1, max_attempts + 1):
        sql = generate_sql(
            question=question,
            schema_text=schema_text,
            config=config,
            failed_sql=last_sql,
            error_message=last_error,
        )

        if sql == "CANNOT_ANSWER":
            err = "This question cannot be answered from the available database schema."
            attempts.append({"attempt": attempt_num, "sql": sql, "error": err})
            return sql, pd.DataFrame(), attempts, err

        is_valid, reason = validate_sql(sql, allowed_tables)
        if not is_valid:
            attempts.append({"attempt": attempt_num, "sql": sql, "error": reason})
            last_sql = sql
            last_error = reason
            continue

        try:
            df = execute_sql(sql, config=config)
            attempts.append({"attempt": attempt_num, "sql": sql, "error": None})
            return sql, df, attempts, None
        except SQLExecutionError as exc:
            err = str(exc)
            attempts.append({"attempt": attempt_num, "sql": sql, "error": err})
            last_sql = sql
            last_error = err

    return (
        last_sql or "",
        pd.DataFrame(),
        attempts,
        f"Query failed after {max_attempts} attempts. Last error: {last_error}",
    )


def generate_and_execute(
    question: str,
    config: Config | None = None,
    max_attempts: int = MAX_ATTEMPTS,
) -> tuple[str, pd.DataFrame, list[dict[str, Any]]]:
    """Run schema -> generate_sql -> validate -> execute with up to 3 attempts."""
    cfg = config or load_config()
    sql, df, attempts, error = _run_sql_with_retries(
        question=question,
        config=cfg,
        max_attempts=max_attempts,
    )
    if error is not None:
        if sql == "CANNOT_ANSWER":
            raise ValueError(error)
        raise SQLExecutionError(error)
    return sql, df, attempts


def answer_question(
    question: str,
    config: Config | None = None,
    max_attempts: int = MAX_ATTEMPTS,
) -> Result:
    """Run the full nl2sql pipeline and return a ``Result`` without raising."""
    cleaned_question = question.strip()
    if not cleaned_question:
        return Result(
            question=question,
            sql="",
            dataframe=pd.DataFrame(),
            explanation="",
            chart_spec={"chart": "none"},
            figure=None,
            attempts=[],
            error="Please enter a non-empty question.",
        )

    try:
        cfg = config or load_config()
    except Exception as exc:
        return Result(
            question=cleaned_question,
            sql="",
            dataframe=pd.DataFrame(),
            explanation="",
            chart_spec={"chart": "none"},
            figure=None,
            attempts=[],
            error=f"Configuration error: {exc}",
        )

    try:
        sql, df, attempts, sql_error = _run_sql_with_retries(
            question=cleaned_question,
            config=cfg,
            max_attempts=max_attempts,
        )
    except Exception as exc:
        return Result(
            question=cleaned_question,
            sql="",
            dataframe=pd.DataFrame(),
            explanation="",
            chart_spec={"chart": "none"},
            figure=None,
            attempts=[],
            error=f"Failed to generate or run SQL: {exc}",
        )

    if sql_error is not None:
        return Result(
            question=cleaned_question,
            sql=sql,
            dataframe=df,
            explanation="",
            chart_spec={"chart": "none"},
            figure=None,
            attempts=attempts,
            error=sql_error,
        )

    try:
        explanation = explain(cleaned_question, sql, df, config=cfg)
    except Exception as exc:
        explanation = f"Unable to generate explanation: {exc}"

    try:
        chart_spec = suggest_chart(cleaned_question, df, config=cfg)
        figure = build_figure(chart_spec, df)
    except Exception:
        chart_spec = {"chart": "none"}
        figure = None

    return Result(
        question=cleaned_question,
        sql=sql,
        dataframe=df,
        explanation=explanation,
        chart_spec=chart_spec,
        figure=figure,
        attempts=attempts,
        error=None,
    )


def _print_result(result: Result) -> None:
    """Print CLI output for a ``Result``."""
    print(f"Question: {result.question}")
    if result.error:
        print(f"Error: {result.error}")
        if result.sql:
            print(f"SQL: {result.sql}")
        return

    print(f"\nSQL:\n{result.sql}")
    print("\nFirst rows:")
    if result.dataframe.empty:
        print("(no rows)")
    else:
        print(result.dataframe.head(10).to_string(index=False))

    print(f"\nExplanation:\n{result.explanation}")
    print(f"\nChart type: {result.chart_spec.get('chart', 'none')}")


def main() -> None:
    """CLI entry point: ``python -m pipeline.run \"your question\"``."""
    parser = argparse.ArgumentParser(description="Ask a plain-English question against nl2sql.")
    parser.add_argument("question", help="Plain-English question to answer")
    args = parser.parse_args()
    result = answer_question(args.question)
    _print_result(result)


if __name__ == "__main__":
    main()
