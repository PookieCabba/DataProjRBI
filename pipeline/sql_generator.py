"""SQL generation stage (schema + question only, never data rows)."""

import re

import sqlparse

from config import Config
from llm.client import generate
from llm.models import for_task
from llm.prompts import (
    SQL_GENERATOR_SYSTEM_PROMPT,
    build_sql_generator_user_prompt,
    load_glossary,
)

_FENCE_RE = re.compile(r"^```(?:sql|sqlite)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def _clean_sql_output(raw_output: str) -> str:
    """Strip markdown fences, extra statements/text, and trailing semicolons."""
    cleaned = raw_output.strip()
    fence_match = _FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    if cleaned.upper() == "CANNOT_ANSWER":
        return "CANNOT_ANSWER"

    # Preserve multi-statement output so validate_sql explicitly rejects it;
    # strip a trailing semicolon only for a single statement.
    statements = [stmt.strip() for stmt in sqlparse.split(cleaned) if stmt.strip()]
    if len(statements) > 1:
        return cleaned
    first = statements[0] if statements else cleaned
    return first.rstrip(";").strip()


def generate_sql(
    question: str,
    schema_text: str,
    config: Config | None = None,
    failed_sql: str | None = None,
    error_message: str | None = None,
) -> str:
    """Generate a single SQLite SELECT query (or ``CANNOT_ANSWER``) from schema and question."""
    glossary_enabled = config.glossary_enabled if config is not None else True
    glossary_text = load_glossary() if glossary_enabled else None
    user_prompt = build_sql_generator_user_prompt(
        question=question,
        schema_text=schema_text,
        failed_sql=failed_sql,
        error_message=error_message,
        glossary_text=glossary_text,
    )
    raw = generate(
        system_prompt=SQL_GENERATOR_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.0,
        config=for_task(config, "sql"),
    )
    return _clean_sql_output(raw)
