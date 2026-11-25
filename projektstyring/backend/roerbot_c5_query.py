
"""Generel skrivebeskyttet SQL-undersøgelse af C5.

Bruges foreløbig kun i udviklingsmiljøet.
Ingen faste tabellister eller projektspecifikke forespørgsler.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlglot
from sqlglot import exp

from projektstyring.backend.c5_sync.reader import connect


MAX_ROWS = 200

BLOCKED_FUNCTIONS = {
    "OPENROWSET",
    "OPENQUERY",
    "OPENDATASOURCE",
    "NEXT VALUE FOR",
    "XP_CMDSHELL",
}


def validate_sql(sql: str) -> str:
    """Kontrollér SQL og returnér en begrænset T-SQL-forespørgsel."""

    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL må ikke være tom.")

    if len(sql) > 12000:
        raise ValueError("SQL-forespørgslen er for lang.")

    try:
        statements = sqlglot.parse(sql, read="tsql")
    except sqlglot.errors.ParseError as error:
        raise ValueError(f"Ugyldig SQL: {error}") from error

    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Kun én SQL-forespørgsel er tilladt.")

    statement = statements[0]

    if not isinstance(statement, exp.Select):
        raise ValueError("Kun SELECT-forespørgsler er tilladt.")

    if any(isinstance(node, exp.Into) for node in statement.walk()):
        raise ValueError("SELECT INTO er ikke tilladt.")

    forbidden = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Create,
        exp.Drop,
        exp.Alter,
        exp.Command,
    )

    if any(isinstance(node, forbidden) for node in statement.walk()):
        raise ValueError("SQL indeholder en forbudt operation.")

    for table in statement.find_all(exp.Table):
        if table.args.get("catalog"):
            raise ValueError("Andre databaser er ikke tilladt.")

        database = table.args.get("db")

        if database and database.name.lower() != "dbo":
            raise ValueError("Kun dbo-skemaet er tilladt.")

        if table.name.startswith("#"):
            raise ValueError("Midlertidige tabeller er ikke tilladt.")

    for function in statement.find_all(exp.Func):
        name = function.sql_name().upper()

        if name in BLOCKED_FUNCTIONS:
            raise ValueError(f"Funktionen {name} er ikke tilladt.")

    # SQL Server får en reel øvre resultatgrænse.
    statement = statement.limit(MAX_ROWS)

    return statement.sql(dialect="tsql")


def normalize(value: Any) -> Any:
    """Konvertér SQL Server-værdier til JSON-kompatible typer."""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return value


def query_c5(sql: str) -> dict[str, Any]:
    """Udfør en kontrolleret SELECT mod C5."""

    validated_sql = validate_sql(sql)

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(validated_sql)
            raw_rows = cursor.fetchall()

            rows = [
                {
                    str(key): normalize(value)
                    for key, value in row.items()
                }
                for row in raw_rows
            ]

            return {
                "source": "c5",
                "rows": rows,
                "returned_rows": len(rows),
                "row_limit": MAX_ROWS,
                "may_be_truncated": len(rows) == MAX_ROWS,
            }

        finally:
            cursor.close()

    finally:
        connection.close()
