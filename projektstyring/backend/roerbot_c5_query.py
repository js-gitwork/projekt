"""Generel skrivebeskyttet SQL-undersøgelse af C5.

Kun til administrativ udvikling og test.
Ingen faste C5-tabellister eller projektspecifikke forespørgsler.
"""

from __future__ import annotations

import re

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlglot
from sqlglot import exp

from projektstyring.backend.c5_sync.reader import connect


MAX_ROWS = 200
MAX_SQL_LENGTH = 12000


BLOCKED_WORDS = {
    "OPENROWSET",
    "OPENQUERY",
    "OPENDATASOURCE",
    "XP_CMDSHELL",
    "OPENXML",
    "UPDLOCK",
    "XLOCK",
    "TABLOCKX",
    "TABLOCK",
    "HOLDLOCK",
    "ROWLOCK",
    "PAGLOCK",
    "NOLOCK",
    "READPAST",
    "READUNCOMMITTED",
    "REPEATABLEREAD",
    "SERIALIZABLE",
    "READCOMMITTEDLOCK",
    "WAITFOR",
}


ALLOWED_ANONYMOUS_FUNCTIONS = {
    "ISNULL",
    "IIF",
    "CHOOSE",
    "LEN",
    "DATALENGTH",
    "CHARINDEX",
    "PATINDEX",
    "DATEADD",
    "DATEDIFF",
    "DATEDIFF_BIG",
    "DATEPART",
    "DATENAME",
    "DATEFROMPARTS",
    "EOMONTH",
    "GETDATE",
    "GETUTCDATE",
    "SYSDATETIME",
    "SYSUTCDATETIME",
    "COUNT_BIG",
    "ISNUMERIC",
    "ISDATE",
    "STDEV",
    "STDEVP",
    "VAR",
    "VARP",
    "STRING_AGG",
}


IDENTIFIER = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*$"
)


def _validate_tokens(sql: str) -> None:
    """Ekstra kontrol af SQL-tokenstrukturen."""

    try:
        tokens = sqlglot.tokenize(
            sql,
            read="tsql",
        )
    except Exception as error:
        raise ValueError(
            "SQL kunne ikke tokeniseres."
        ) from error

    words = []

    for token in tokens:

        token_type = token.token_type.name

        if "STRING" in token_type:
            words.append("")
            continue

        value = token.text.upper()

        if value in BLOCKED_WORDS:
            raise ValueError(
                f"SQL-elementet {value} er ikke tilladt."
            )

        if value.startswith("#"):
            raise ValueError(
                "Midlertidige tabeller er ikke tilladt."
            )

        words.append(value)

    for index in range(len(words) - 2):

        if words[index:index + 3] == [
            "NEXT",
            "VALUE",
            "FOR",
        ]:
            raise ValueError(
                "SQL-sekvenser er ikke tilladt."
            )

    if "NEXT VALUE FOR" in words:
        raise ValueError(
            "SQL-sekvenser er ikke tilladt."
        )


def _validate_structure(statement: exp.Expression) -> None:
    """Kontrollér den analyserede SQL-struktur."""

    if not isinstance(statement, exp.Select):
        raise ValueError(
            "Kun SELECT-forespørgsler er tilladt."
        )

    forbidden = (
        exp.Into,
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Create,
        exp.Drop,
        exp.Alter,
        exp.Command,
    )

    for node in statement.walk():

        if isinstance(node, forbidden):
            raise ValueError(
                "SQL indeholder en forbudt operation."
            )

        node_type = type(node).__name__.lower()

        if node_type in {
            "nextvaluefor",
            "lock",
            "withtablehint",
            "indextablehint",
            "queryoption",
        }:
            raise ValueError(
                f"SQL-elementet {node_type} er ikke tilladt."
            )

        if node.args.get("hints"):
            raise ValueError(
                "Eksplicitte tabel-hints er ikke tilladt."
            )

        if node.args.get("locks"):
            raise ValueError(
                "Eksplicitte låse er ikke tilladt."
            )

        if node.args.get("options"):
            raise ValueError(
                "Query options er ikke tilladt."
            )

        if isinstance(node, exp.Dot):

            if isinstance(node.expression, exp.Func):
                raise ValueError(
                    "Kvalificerede funktioner er ikke tilladt."
                )

        if isinstance(node, exp.Anonymous):

            name = node.name.upper()

            if name not in ALLOWED_ANONYMOUS_FUNCTIONS:
                raise ValueError(
                    f"Ukendt funktion: {name}."
                )

    for table in statement.find_all(exp.Table):

        if table.args.get("catalog"):
            raise ValueError(
                "Andre databaser er ikke tilladt."
            )

        schema = table.args.get("db")

        if schema and schema.name.lower() != "dbo":
            raise ValueError(
                "Kun dbo-skemaet er tilladt."
            )

        identifier = table.this

        if not isinstance(identifier, exp.Identifier):
            raise ValueError(
                "Kun almindelige tabelreferencer er tilladt."
            )

        if identifier.args.get("temporary"):
            raise ValueError(
                "Midlertidige tabeller er ikke tilladt."
            )

        if identifier.args.get("global"):
            raise ValueError(
                "Globale midlertidige tabeller er ikke tilladt."
            )

        if not IDENTIFIER.fullmatch(table.name):
            raise ValueError(
                "Ugyldig tabelreference."
            )


def _apply_row_limit(
    statement: exp.Select,
) -> exp.Select:
    """Bevar mindre grænser og begræns større resultater."""

    limit = statement.args.get("limit")

    if limit is None:
        return statement.limit(MAX_ROWS)

    options = limit.args.get("limit_options")

    if options and (
        options.args.get("percent")
        or options.args.get("with_ties")
    ):
        raise ValueError(
            "TOP PERCENT og WITH TIES er ikke tilladt."
        )

    value = limit.args.get("expression")

    if value is None:
        value = limit.args.get("count")

    if (
        not isinstance(value, exp.Literal)
        or not value.is_int
    ):
        raise ValueError(
            "Resultatgrænsen skal være et heltal."
        )

    requested = int(value.this)

    if requested < 0:
        raise ValueError(
            "Ugyldig resultatgrænse."
        )

    if requested <= MAX_ROWS:
        return statement

    return statement.limit(MAX_ROWS)


def validate_sql(sql: str) -> str:
    """Validér og begræns en skrivebeskyttet forespørgsel."""

    if not isinstance(sql, str) or not sql.strip():
        raise ValueError(
            "SQL må ikke være tom."
        )

    if len(sql) > MAX_SQL_LENGTH:
        raise ValueError(
            "SQL-forespørgslen er for lang."
        )

    _validate_tokens(sql)

    try:
        statements = sqlglot.parse(
            sql,
            read="tsql",
        )
    except sqlglot.errors.ParseError as error:
        raise ValueError(
            f"Ugyldig SQL: {error}"
        ) from error

    if len(statements) != 1 or statements[0] is None:
        raise ValueError(
            "Kun én SQL-forespørgsel er tilladt."
        )

    statement = statements[0]

    _validate_structure(statement)

    statement = _apply_row_limit(statement)

    validated = statement.sql(
        dialect="tsql",
        unsupported_level=sqlglot.ErrorLevel.RAISE,
    )

    # Kontrollér også SQL efter SQLGlots omskrivning.
    _validate_tokens(validated)

    final_statements = sqlglot.parse(
        validated,
        read="tsql",
    )

    if len(final_statements) != 1:
        raise ValueError(
            "Ugyldigt SQL-resultat efter omskrivning."
        )

    _validate_structure(final_statements[0])

    return validated


def normalize(value: Any) -> Any:
    """Konvertér SQL Server-værdier til JSON-kompatible typer."""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, bytes):
        return value.decode(
            "utf-8",
            errors="replace",
        )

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
                "executed_sql": validated_sql,
                "rows": rows,
                "returned_rows": len(rows),
                "row_limit": MAX_ROWS,
                "may_be_truncated": (
                    len(rows) == MAX_ROWS
                ),
            }

        finally:
            cursor.close()

    finally:
        connection.close()
