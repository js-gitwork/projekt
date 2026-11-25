
"""Generel undersøgelse af feltværdier i C5.

Skrivebeskyttet. Ingen faste lister over tabeller eller arbejdsarter.
"""

from __future__ import annotations

import re
from typing import Any

from projektstyring.backend.c5_sync.reader import connect
from projektstyring.backend.roerbot_c5_discovery import describe_table


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MAX_GROUPS = 100


def inspect_values(
    table: str,
    column: str,
    *,
    schema: str = "dbo",
    project_id: str | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Vis forskellige værdier og deres forekomst i et felt."""

    if not isinstance(limit, int) or not 1 <= limit <= MAX_GROUPS:
        raise ValueError("Ugyldig resultatgrænse.")

    for value in (schema, table, column):
        if not IDENTIFIER.fullmatch(value):
            raise ValueError("Ugyldigt SQL-identifikator.")

    columns = {
        item["column_name"].upper(): item["column_name"]
        for item in describe_table(table, schema)
    }

    if column.upper() not in columns:
        raise ValueError(f"Kolonnen findes ikke: {column}")

    actual_column = columns[column.upper()]

    conditions = []
    params: list[Any] = []

    if project_id is not None:
        if not re.fullmatch(r"V[0-9A-Za-z_-]{1,30}", project_id):
            raise ValueError("Ugyldigt projektnummer.")

        if not {"DATASET", "PROJNUMBER"}.issubset(columns):
            raise ValueError(
                "Tabellen understøtter ikke direkte projektfiltrering."
            )

        conditions = [
            f"[{columns['DATASET']}] = %s",
            f"LTRIM(RTRIM([{columns['PROJNUMBER']}])) = %s",
        ]
        params.extend(["VPO", project_id])

    where_clause = (
        " WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    sql = f"""
        SELECT TOP ({limit})
            [{actual_column}] AS field_value,
            COUNT_BIG(*) AS occurrences
        FROM [{schema}].[{table}]
        {where_clause}
        GROUP BY [{actual_column}]
        ORDER BY COUNT_BIG(*) DESC, [{actual_column}]
    """

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)
        try:
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()
        finally:
            cursor.close()
    finally:
        connection.close()
