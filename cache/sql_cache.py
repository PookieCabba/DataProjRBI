"""JSON-serialized Question-to-SQL, Explanation, and Chart caches backed by CacheBackend."""

import hashlib
import json
from typing import Any

from cache.backends import get_cache_backend
from cache.result_cache import normalize_sql
from config import Config
from llm.prompts import SQL_GENERATOR_SYSTEM_PROMPT, get_glossary_hash

PROMPT_VERSION = hashlib.sha256(SQL_GENERATOR_SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:16]

SQL_MAP = "sql"
EXPLANATION_MAP = "explanation"
CHART_MAP = "chart"


def normalize_question(question: str) -> str:
    """Normalize a question by trimming, collapsing whitespace, and lowercasing."""
    return " ".join(question.strip().split()).lower()


def make_sql_key(
    question: str,
    schema_text: str,
    prompt_version: str = PROMPT_VERSION,
    glossary_hash: str | None = None,
) -> str:
    """Compute ``sha256(normalized_question + schema_hash + prompt_version + glossary_hash)``."""
    schema_hash = hashlib.sha256(schema_text.encode("utf-8")).hexdigest()
    g_hash = glossary_hash if glossary_hash is not None else get_glossary_hash(True)
    payload = f"{normalize_question(question)}|{schema_hash}|{prompt_version}|{g_hash}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def make_explanation_key(sql: str, question: str) -> str:
    """Compute ``sha256(sql_hash + normalized_question)``."""
    sql_hash = hashlib.sha256(normalize_sql(sql).encode("utf-8")).hexdigest()
    payload = f"{sql_hash}|{normalize_question(question)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _backend_get(
    map_name: str,
    key: str,
    ttl_seconds: int,
    max_entries: int,
    config: Config | None,
) -> str | None:
    backend = get_cache_backend(config)
    if backend.__class__.__name__ == "InMemoryBackend":
        return backend.get(map_name, key, ttl_seconds=ttl_seconds, max_entries=max_entries)
    return backend.get(map_name, key, ttl_seconds=ttl_seconds)


def _backend_set(
    map_name: str,
    key: str,
    value: str,
    ttl_seconds: int,
    max_entries: int,
    config: Config | None,
) -> None:
    backend = get_cache_backend(config)
    if backend.__class__.__name__ == "InMemoryBackend":
        backend.set(map_name, key, value, ttl_seconds=ttl_seconds, max_entries=max_entries)
    else:
        backend.set(map_name, key, value, ttl_seconds=ttl_seconds)


def get_cached_sql(
    question: str,
    schema_text: str,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    prompt_version: str = PROMPT_VERSION,
    config: Config | None = None,
) -> str | None:
    """Return cached validated SQL for an exact normalized question match, else None."""
    glossary_enabled = config.glossary_enabled if config is not None else True
    key = make_sql_key(
        question,
        schema_text,
        prompt_version=prompt_version,
        glossary_hash=get_glossary_hash(glossary_enabled),
    )
    raw = _backend_get(SQL_MAP, key, ttl_seconds=ttl_seconds, max_entries=max_entries, config=config)
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
        sql = parsed.get("sql")
        return str(sql) if isinstance(sql, str) and sql.strip() else None
    except Exception:
        return None


def set_cached_sql(
    question: str,
    schema_text: str,
    sql: str,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    prompt_version: str = PROMPT_VERSION,
    config: Config | None = None,
) -> None:
    """Cache validated & executed SQL as JSON (never failures or CANNOT_ANSWER)."""
    cleaned = sql.strip()
    if not cleaned or cleaned.upper() == "CANNOT_ANSWER":
        return
    glossary_enabled = config.glossary_enabled if config is not None else True
    key = make_sql_key(
        question,
        schema_text,
        prompt_version=prompt_version,
        glossary_hash=get_glossary_hash(glossary_enabled),
    )
    _backend_set(
        SQL_MAP,
        key,
        json.dumps({"sql": cleaned}),
        ttl_seconds=ttl_seconds,
        max_entries=max_entries,
        config=config,
    )


def get_cached_explanation(
    sql: str,
    question: str,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    config: Config | None = None,
) -> str | None:
    """Return cached explanation for ``(sql, question)``, else None."""
    key = make_explanation_key(sql, question)
    raw = _backend_get(
        EXPLANATION_MAP, key, ttl_seconds=ttl_seconds, max_entries=max_entries, config=config
    )
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
        expl = parsed.get("explanation")
        return str(expl) if isinstance(expl, str) else None
    except Exception:
        return None


def set_cached_explanation(
    sql: str,
    question: str,
    explanation: str,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    config: Config | None = None,
) -> None:
    """Store explanation as JSON for ``(sql, question)``."""
    if not explanation.strip():
        return
    key = make_explanation_key(sql, question)
    _backend_set(
        EXPLANATION_MAP,
        key,
        json.dumps({"explanation": explanation}),
        ttl_seconds=ttl_seconds,
        max_entries=max_entries,
        config=config,
    )


def get_cached_chart(
    sql: str,
    question: str,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    config: Config | None = None,
) -> dict[str, Any] | None:
    """Return cached chart spec for ``(sql, question)``, else None."""
    key = make_explanation_key(sql, question)
    raw = _backend_get(
        CHART_MAP, key, ttl_seconds=ttl_seconds, max_entries=max_entries, config=config
    )
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
        return dict(parsed) if isinstance(parsed, dict) else None
    except Exception:
        return None


def set_cached_chart(
    sql: str,
    question: str,
    chart_spec: dict[str, Any],
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    config: Config | None = None,
) -> None:
    """Store chart spec as JSON for ``(sql, question)``."""
    key = make_explanation_key(sql, question)
    _backend_set(
        CHART_MAP,
        key,
        json.dumps(dict(chart_spec)),
        ttl_seconds=ttl_seconds,
        max_entries=max_entries,
        config=config,
    )


def clear_sql_cache(config: Config | None = None) -> int:
    """Clear all entries from the question-to-SQL cache."""
    return int(get_cache_backend(config).clear(SQL_MAP).get(SQL_MAP, 0))


def clear_explanation_cache(config: Config | None = None) -> int:
    """Clear all entries from the explanation and chart caches."""
    backend = get_cache_backend(config)
    count = int(backend.clear(EXPLANATION_MAP).get(EXPLANATION_MAP, 0))
    backend.clear(CHART_MAP)
    return count


def get_sql_cache_stats(config: Config | None = None) -> dict[str, Any]:
    """Return stats for the question-to-SQL cache."""
    return dict(get_cache_backend(config).stats().get("maps", {}).get(SQL_MAP, {}))


def get_explanation_cache_stats(config: Config | None = None) -> dict[str, Any]:
    """Return stats for the explanation cache."""
    return dict(get_cache_backend(config).stats().get("maps", {}).get(EXPLANATION_MAP, {}))
