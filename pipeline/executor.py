"""Read-only SQL execution stage with timeout and row-limit enforcement."""

import time

import pandas as pd
from sqlalchemy.exc import OperationalError, SQLAlchemyError
import sqlparse
from sqlparse.tokens import Keyword

from cache.result_cache import get_cached_result, set_cached_result
from config import Config, load_config
from db.connection import get_readonly_connection


class SQLExecutionError(Exception):
    """Raised when executing a SQL query fails."""


class SQLTimeoutError(SQLExecutionError):
    """Raised when a SQL query exceeds the configured timeout."""


def _has_top_level_limit(sql: str) -> bool:
    """Return True if the query has a top-level LIMIT clause."""
    parsed = sqlparse.parse(sql)
    if not parsed:
        return False
    for token in parsed[0].tokens:
        if token.ttype is Keyword and token.normalized.upper() == "LIMIT":
            return True
    return False


def _apply_row_cap(sql: str, max_rows: int) -> str:
    """Wrap the query with a LIMIT if no top-level LIMIT is present."""
    cleaned = sql.strip().rstrip(";").strip()
    if _has_top_level_limit(cleaned):
        return cleaned
    return f"SELECT * FROM ({cleaned}) LIMIT {max_rows}"


def execute_sql(
    sql: str,
    config: Config | None = None,
    cache_meta: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Execute a read-only SQL query and return results as a DataFrame."""
    cfg = config or load_config()
    if cfg.cache_enabled:
        cached = get_cached_result(
            sql,
            cfg.db_path,
            max_entries=cfg.cache_max_entries,
            ttl_seconds=cfg.cache_ttl_seconds,
            config=cfg,
        )
        if cached is not None:
            if cache_meta is not None:
                cache_meta["result"] = "hit"
            return cached

    capped_sql = _apply_row_cap(sql, cfg.max_rows)

    try:
        with get_readonly_connection(cfg.db_path) as conn:
            dbapi_conn = conn.connection.dbapi_connection
            deadline = time.monotonic() + cfg.query_timeout_seconds

            def _progress_handler() -> int:
                return 1 if time.monotonic() > deadline else 0

            if dbapi_conn is not None and hasattr(dbapi_conn, "set_progress_handler"):
                dbapi_conn.set_progress_handler(_progress_handler, 10_000)

            try:
                df = pd.read_sql_query(capped_sql, conn)
            finally:
                if dbapi_conn is not None and hasattr(dbapi_conn, "set_progress_handler"):
                    dbapi_conn.set_progress_handler(None, 0)
    except (OperationalError, SQLAlchemyError, pd.errors.DatabaseError) as exc:
        msg = str(exc).lower()
        if "interrupted" in msg:
            raise SQLTimeoutError(
                f"Query timed out after {cfg.query_timeout_seconds} seconds."
            ) from exc
        raise SQLExecutionError(f"SQL execution error: {exc}") from exc

    if cfg.cache_enabled:
        set_cached_result(
            sql,
            cfg.db_path,
            df,
            max_rows=cfg.max_rows,
            max_entries=cfg.cache_max_entries,
            ttl_seconds=cfg.cache_ttl_seconds,
            config=cfg,
        )
    if cache_meta is not None:
        cache_meta["result"] = "miss"
    return df
