"""In-memory and Hazelcast caches for SQL generation, query results, and explanations."""

from cache.backends import get_cache_backend, reset_cache_backend, set_cache_backend
from cache.result_cache import (
    clear_result_cache,
    get_cached_result,
    get_result_cache_stats,
    set_cached_result,
)
from cache.sql_cache import (
    clear_explanation_cache,
    clear_sql_cache,
    get_cached_chart,
    get_cached_explanation,
    get_cached_sql,
    get_explanation_cache_stats,
    get_sql_cache_stats,
    set_cached_chart,
    set_cached_explanation,
    set_cached_sql,
)
from config import Config


def clear_all_caches(config: Config | None = None) -> dict[str, int]:
    """Clear all caches and return cleared entry counts."""
    return get_cache_backend(config).clear()


def get_all_cache_stats(config: Config | None = None) -> dict[str, object]:
    """Return active backend and per-map stats for result, sql, and explanation caches."""
    return get_cache_backend(config).stats()
