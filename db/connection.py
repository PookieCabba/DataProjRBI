"""Database connection helpers for SQLite via SQLAlchemy."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from sqlalchemy import Connection, Engine, create_engine


def get_engine(db_path: Path | str) -> Engine:
    """Create a SQLAlchemy engine for the SQLite database at ``db_path``."""
    resolved = Path(db_path).resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{resolved.as_posix()}")


def get_readonly_engine(db_path: Path | str) -> Engine:
    """Create a read-only SQLAlchemy engine using SQLite URI ``mode=ro``."""
    resolved = Path(db_path).resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Database file not found: {resolved}")
    uri = f"file:{resolved.as_posix()}?mode=ro"
    return create_engine(
        "sqlite://",
        creator=lambda: sqlite3.connect(uri, uri=True),
    )


@contextmanager
def get_readonly_connection(db_path: Path | str) -> Iterator[Connection]:
    """Yield a read-only SQLAlchemy connection and dispose of the engine on exit."""
    engine = get_readonly_engine(db_path)
    try:
        with engine.connect() as conn:
            yield conn
    finally:
        engine.dispose()
