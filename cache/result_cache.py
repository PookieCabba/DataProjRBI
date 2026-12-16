"""JSON-serialized SQL query result cache backed by CacheBackend."""

import hashlib
import io
import json
from pathlib import Path
import time
from typing import Any

import pandas as pd

from cache.backends import get_cache_backend
from config import Config

RESULT_MAP = "result"


def normalize_sql(sql: str) -> str:
    """Lowercase, collapse whitespace, and strip trailing semicolons."""
    return " ".join(sql.strip().rstrip(";").split()).lower()


def get_db_version(db_path: Path) -> str:
    """Return a version token from the database file's mtime_ns and size."""
    try:
        st = Path(db_path).stat()
        return f"{st.st_mtime_ns}:{st.st_size}"
    except OSError:
        return "missing"


def make_result_key(sql: str, db_path: Path) -> str:
    """Compute ``sha256(normalized_sql + db_version)``."""
    payload = f"{normalize_sql(sql)}|{get_db_version(db_path)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def serialize_dataframe_json(df: pd.DataFrame, max_rows: int = 500) -> str:
    """Serialize a capped DataFrame as a JSON string (never pickle)."""
    capped = df.head(max_rows).copy()
    payload: dict[str, Any] = {
        "dataframe_json": capped.to_json(orient="split", date_format="iso"),
        "columns": [str(c) for c in capped.columns],
        "created_at": time.time(),
    }
    return json.dumps(payload)


def deserialize_dataframe_json(raw: str) -> pd.DataFrame | None:
    """Deserialize a DataFrame from a JSON string produced by ``serialize_dataframe_json``."""
    try:
        parsed = json.loads(raw)
        df_json = parsed.get("dataframe_json")
        if not isinstance(df_json, str):
            return None
        df = pd.read_json(io.StringIO(df_json), orient="split")
        cols = parsed.get("columns")
        if df.empty and isinstance(cols, list) and cols:
            return pd.DataFrame(columns=[str(c) for c in cols])
        return df
    except Exception:
        return None


def get_cached_result(
    sql: str,
    db_path: Path,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    config: Config | None = None,
) -> pd.DataFrame | None:
    """Return a copy of the cached DataFrame if present and valid, else None."""
    key = make_result_key(sql, db_path)
    backend = get_cache_backend(config)
    if hasattr(backend, "get") and backend.__class__.__name__ == "InMemoryBackend":
        raw = backend.get(RESULT_MAP, key, ttl_seconds=ttl_seconds, max_entries=max_entries)
    else:
        raw = backend.get(RESULT_MAP, key, ttl_seconds=ttl_seconds)
    if raw is None:
        return None
    return deserialize_dataframe_json(raw)


def set_cached_result(
    sql: str,
    db_path: Path,
    df: pd.DataFrame,
    max_rows: int = 500,
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    config: Config | None = None,
) -> None:
    """Store a DataFrame capped at ``max_rows`` as JSON with TTL."""
    key = make_result_key(sql, db_path)
    payload = serialize_dataframe_json(df, max_rows=max_rows)
    backend = get_cache_backend(config)
    if backend.__class__.__name__ == "InMemoryBackend":
        backend.set(
            RESULT_MAP,
            key,
            payload,
            ttl_seconds=ttl_seconds,
            max_entries=max_entries,
        )
    else:
        backend.set(RESULT_MAP, key, payload, ttl_seconds=ttl_seconds)


def clear_result_cache(config: Config | None = None) -> int:
    """Clear all entries from the result cache."""
    return int(get_cache_backend(config).clear(RESULT_MAP).get(RESULT_MAP, 0))


def get_result_cache_stats(config: Config | None = None) -> dict[str, Any]:
    """Return stats for the result cache."""
    return dict(get_cache_backend(config).stats().get("maps", {}).get(RESULT_MAP, {}))
