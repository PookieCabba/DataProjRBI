"""Database schema introspection and prompt-ready formatting."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, inspect, text

from db.connection import get_readonly_connection

DEFAULT_DICTIONARY_PATH = Path("data/customer_data_dictionary.csv")


@dataclass(frozen=True)
class ColumnMeta:
    """Data dictionary metadata for a single column."""

    data_type: str
    description: str
    enumeration: str
    remarks: str


def _clean_cell(value: object) -> str:
    """Normalize a CSV cell value into a single-line string."""
    if value is None or pd.isna(value):
        return ""
    text_val = str(value).strip()
    if text_val == "-":
        return ""
    parts = [line.strip() for line in text_val.splitlines() if line.strip()]
    return "; ".join(parts)


def _load_dictionary(dictionary_path: Path | str | None) -> dict[str, ColumnMeta]:
    """Load column metadata from the CSV data dictionary if available."""
    if dictionary_path is None:
        return {}
    path = Path(dictionary_path)
    if not path.exists():
        return {}

    df = pd.read_csv(path)
    metadata: dict[str, ColumnMeta] = {}
    for _, row in df.iterrows():
        col_name = _clean_cell(row.get("COLUMN_NAME"))
        if not col_name:
            continue
        metadata[col_name] = ColumnMeta(
            data_type=_clean_cell(row.get("DATA_TYPE")),
            description=_clean_cell(row.get("DESCRIPTION")),
            enumeration=_clean_cell(row.get("ENUMERATION")),
            remarks=_clean_cell(row.get("MDA Remarks")),
        )
    return metadata


def _quote_ident(name: str) -> str:
    """Safely quote a SQLite identifier."""
    escaped = name.replace('"', '""')
    return f'"{escaped}"'


def _fetch_sample_values(
    conn: Connection,
    table_name: str,
    column_name: str,
    limit: int = 3,
) -> list[str]:
    """Fetch up to ``limit`` distinct non-null sample values for a column."""
    sql = (
        f"SELECT DISTINCT {_quote_ident(column_name)} "
        f"FROM {_quote_ident(table_name)} "
        f"WHERE {_quote_ident(column_name)} IS NOT NULL "
        f"LIMIT :limit"
    )
    rows = conn.execute(text(sql), {"limit": limit}).fetchall()
    return [repr(row[0]) for row in rows]


def _format_foreign_keys(foreign_keys: list[dict[str, object]]) -> list[str]:
    """Format SQLAlchemy foreign key metadata into readable lines."""
    lines: list[str] = []
    for fk in foreign_keys:
        src_cols = ", ".join(str(c) for c in fk.get("constrained_columns", []))
        ref_table = str(fk.get("referred_table", ""))
        ref_cols = ", ".join(str(c) for c in fk.get("referred_columns", []))
        lines.append(f"  - {src_cols} -> {ref_table}({ref_cols})")
    return lines


def get_schema_text(
    db_path: Path | str,
    dictionary_path: Path | str | None = DEFAULT_DICTIONARY_PATH,
) -> str:
    """Introspect the SQLite database and return prompt-ready schema text."""
    dict_meta = _load_dictionary(dictionary_path)
    sections: list[str] = []

    with get_readonly_connection(db_path) as conn:
        inspector = inspect(conn)
        table_names = sorted(inspector.get_table_names())

        for table_name in table_names:
            pk_cols = set(inspector.get_pk_constraint(table_name).get("constrained_columns") or [])
            fk_list = inspector.get_foreign_keys(table_name)
            columns = inspector.get_columns(table_name)

            lines: list[str] = [f"Table: {table_name}"]
            if pk_cols:
                lines.append(f"Primary Key: {', '.join(sorted(pk_cols))}")
            if fk_list:
                lines.append("Foreign Keys:")
                lines.extend(_format_foreign_keys(fk_list))

            lines.append("Columns:")
            for col in columns:
                col_name = str(col["name"])
                sql_type = str(col["type"])
                meta = dict_meta.get(col_name)

                tags: list[str] = [sql_type]
                if col_name in pk_cols:
                    tags.append("PRIMARY KEY")
                if meta and "DATE" in meta.data_type.upper():
                    tags.append("stored as ISO YYYY-MM-DD")

                details: list[str] = []
                if meta and meta.description:
                    details.append(meta.description)
                elif col_name in pk_cols:
                    details.append("Synthetic unique customer identifier")

                if meta and meta.enumeration:
                    if "DATE" in meta.data_type.upper():
                        details.append("Format: ISO YYYY-MM-DD")
                    else:
                        details.append(f"Allowed values: {meta.enumeration}")

                if meta and meta.remarks:
                    details.append(f"Notes: {meta.remarks}")

                samples = _fetch_sample_values(conn, table_name, col_name, limit=3)
                sample_str = ", ".join(samples) if samples else "none"
                details.append(f"Samples: {sample_str}")

                lines.append(f"  - {col_name} ({', '.join(tags)}): {' | '.join(details)}")

            sections.append("\n".join(lines))

    return "\n\n".join(sections)
