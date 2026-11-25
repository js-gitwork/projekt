
"""Generel, skrivebeskyttet læsning af C5-projektdata.

Kun eksisterende dbo-tabeller med DATASET og PROJNUMBER.
Validerede kolonnenavne og parameteriserede filterværdier.

Kun til administrativ udvikling/test indtil adgangskontrol,
dataminimering og yderligere sikkerhedstest er på plads.
"""

from __future__ import annotations

import re
from typing import Any

from projektstyring.backend.c5_sync.reader import (
    C5_DATASET,
    connect,
)
from projektstyring.backend.roerbot_c5_discovery import (
    describe_table,
)
from projektstyring.backend.roerbot_data_agent import (
    normalize_value,
    clean_text,
)


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
PROJECT_ID = re.compile(r"V[0-9A-Za-z_-]{1,30}", re.I)

MAX_ROWS = 100
MAX_COLUMNS = 20
MAX_OFFSET = 100000


def read_project_data(
    *,
    table: str,
    project_id: str,
    columns: list[str],
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    """Læs en afgrænset side med C5-projektrækker."""

    if not isinstance(table, str):
        raise ValueError("Ugyldigt tabelnavn.")

    table = table.strip()

    if not IDENTIFIER.fullmatch(table):
        raise ValueError("Ugyldigt tabelnavn.")

    if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(
        project_id
    ):
        raise ValueError("Ugyldigt projektnummer.")

    if (
        not isinstance(columns, list)
        or not 1 <= len(columns) <= MAX_COLUMNS
    ):
        raise ValueError("Angiv mellem 1 og 20 kolonner.")

    if type(limit) is not int or not 1 <= limit <= MAX_ROWS:
        raise ValueError("Ugyldig resultatgrænse.")

    if type(offset) is not int or not 0 <= offset <= MAX_OFFSET:
        raise ValueError("Ugyldigt offset.")

    metadata = describe_table(table)

    if not metadata:
        raise ValueError("Tabellen findes ikke i dbo-skemaet.")

    available = {
        item["column_name"].upper(): item["column_name"]
        for item in metadata
    }

    required = {"DATASET", "PROJNUMBER", "ROWNUMBER"}

    if not required.issubset(available):
        raise ValueError(
            "Tabellen mangler DATASET, PROJNUMBER "
            "eller ROWNUMBER."
        )

    requested = []

    for column in columns:
        if not isinstance(column, str):
            raise ValueError("Kolonnenavne skal være tekst.")

        key = column.strip().upper()

        if key not in available:
            raise ValueError(f"Ukendt kolonne: {column}")

        actual = available[key]

        if not IDENTIFIER.fullmatch(actual):
            raise ValueError("Ugyldigt kolonnenavn.")

        if key not in requested:
            requested.append(key)

    if "ROWNUMBER" not in requested:
        requested.append("ROWNUMBER")

    selected = ", ".join(
        f"[{available[key]}]"
        for key in requested
    )

    sql_filter = (
        f"[{available['DATASET']}] = %s "
        f"AND UPPER(LTRIM(RTRIM("
        f"[{available['PROJNUMBER']}])) ) = %s"
    )

    count_sql = (
        f"SELECT COUNT_BIG(*) AS total "
        f"FROM [dbo].[{table}] "
        f"WHERE {sql_filter}"
    )

    data_sql = (
        f"SELECT {selected} "
        f"FROM [dbo].[{table}] "
        f"WHERE {sql_filter} "
        f"ORDER BY [{available['ROWNUMBER']}] "
        f"OFFSET %s ROWS FETCH NEXT %s ROWS ONLY"
    )

    parameters = (
        C5_DATASET,
        project_id.upper(),
    )

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(count_sql, parameters)
            total = int(cursor.fetchone()["total"])

            cursor.execute(
                data_sql,
                parameters + (offset, limit),
            )

            rows = []

            for row in cursor.fetchall():
                rows.append({
                    key: (
                        clean_text(value)
                        if isinstance(value, str)
                        else normalize_value(value)
                    )
                    for key, value in row.items()
                })

            return {
                "source": "c5",
                "table": table,
                "project_id": project_id,
                "rows": rows,
                "returned_rows": len(rows),
                "total_rows": total,
                "limit": limit,
                "offset": offset,
                "has_more": offset + len(rows) < total,
            }

        finally:
            cursor.close()

    finally:
        connection.close()
