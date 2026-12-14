"""SQL validation stage (read-only SELECT enforcement via sqlparse)."""

import sqlparse
from sqlparse.sql import Identifier, IdentifierList, Parenthesis, Token
from sqlparse.tokens import Comment, Keyword

FORBIDDEN_KEYWORDS: frozenset[str] = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "CREATE",
        "PRAGMA",
        "ATTACH",
        "DETACH",
        "REPLACE",
        "TRUNCATE",
        "VACUUM",
        "REINDEX",
        "GRANT",
        "REVOKE",
        "EXEC",
        "EXECUTE",
    }
)


def _has_comments(statement: sqlparse.sql.Statement) -> bool:
    """Return True if the SQL statement contains any SQL comments."""
    return any(token.ttype in Comment for token in statement.flatten())


def _find_forbidden_keyword(statement: sqlparse.sql.Statement) -> str | None:
    """Return the first forbidden keyword found in the statement, or None."""
    for token in statement.flatten():
        if token.ttype in (Keyword, Keyword.DML, Keyword.DDL):
            word = token.normalized.upper()
            if word in FORBIDDEN_KEYWORDS:
                return word
    return None


def _is_select_or_with_select(statement: sqlparse.sql.Statement) -> bool:
    """Return True if the statement is a SELECT or a WITH ... SELECT query."""
    first_kw: str | None = None
    has_select = False
    for token in statement.flatten():
        if token.is_whitespace:
            continue
        if token.ttype in (Keyword, Keyword.DML, Keyword.DDL, Keyword.CTE):
            word = token.normalized.upper()
            if first_kw is None:
                first_kw = word
            if word == "SELECT":
                has_select = True
        elif first_kw is None:
            return False

    return first_kw == "SELECT" or (first_kw == "WITH" and has_select)


def _extract_cte_names(statement: sqlparse.sql.Statement) -> set[str]:
    """Extract CTE alias names defined in a leading WITH clause."""
    cte_names: set[str] = set()
    tokens = [t for t in statement.tokens if not t.is_whitespace]
    if not tokens or not (
        tokens[0].ttype in (Keyword, Keyword.CTE) and tokens[0].normalized.upper() == "WITH"
    ):
        return cte_names

    for token in tokens[1:]:
        if token.ttype in (Keyword, Keyword.DML) and token.normalized.upper() == "SELECT":
            break
        if isinstance(token, Identifier):
            name = token.get_real_name()
            if name:
                cte_names.add(name.lower())
        elif isinstance(token, IdentifierList):
            for ident in token.get_identifiers():
                if isinstance(ident, Identifier):
                    name = ident.get_real_name()
                    if name:
                        cte_names.add(name.lower())
    return cte_names


def _extract_tables_from_tokens(tokens: list[Token]) -> set[str]:
    """Recursively extract referenced table names after FROM and JOIN keywords."""
    tables: set[str] = set()
    expect_table = False

    for token in tokens:
        if isinstance(token, Parenthesis):
            tables.update(_extract_tables_from_tokens(list(token.tokens)))
            expect_table = False
            continue

        if token.is_whitespace:
            continue

        if token.ttype in (Keyword, Keyword.DML, Keyword.DDL):
            word = token.normalized.upper()
            if word == "FROM" or "JOIN" in word:
                expect_table = True
            else:
                expect_table = False
            continue

        if expect_table:
            if isinstance(token, Identifier):
                real_name = token.get_real_name()
                if real_name:
                    tables.add(real_name.lower())
            elif isinstance(token, IdentifierList):
                for ident in token.get_identifiers():
                    if isinstance(ident, Identifier):
                        real_name = ident.get_real_name()
                        if real_name:
                            tables.add(real_name.lower())
            expect_table = False

    return tables


def validate_sql(sql: str, allowed_tables: set[str]) -> tuple[bool, str]:
    """Validate that ``sql`` is a single read-only SELECT over ``allowed_tables``."""
    if not sql or not sql.strip():
        return False, "SQL query is empty."

    if sql.strip().upper() == "CANNOT_ANSWER":
        return False, "Model returned CANNOT_ANSWER."

    parsed = [
        stmt
        for stmt in sqlparse.parse(sql)
        if stmt.tokens and not all(t.is_whitespace for t in stmt.tokens)
    ]
    if len(parsed) != 1:
        return False, "Only a single SQL statement is allowed."

    statement = parsed[0]

    if _has_comments(statement):
        return False, "SQL comments are not allowed."

    forbidden = _find_forbidden_keyword(statement)
    if forbidden is not None:
        return False, f"Forbidden SQL keyword detected: {forbidden}."

    if not _is_select_or_with_select(statement):
        return False, "Only SELECT (or WITH ... SELECT) statements are allowed."

    cte_names = _extract_cte_names(statement)
    referenced_tables = _extract_tables_from_tokens(list(statement.tokens))
    allowed_lower = {t.lower() for t in allowed_tables}

    disallowed = sorted(referenced_tables - allowed_lower - cte_names)
    if disallowed:
        return (
            False,
            f"Query references disallowed table(s): {', '.join(disallowed)}. "
            f"Allowed tables: {', '.join(sorted(allowed_tables))}.",
        )

    return True, ""
