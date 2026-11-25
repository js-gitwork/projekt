
"""Profilér mulige klassifikationsfelter i C5.

Undersøger variation i heltalsfelter på et projekt.
Returnerer kun aggregerede værdifordelinger.

Ingen faste C5-arbejdsarter eller feltnavne.
Skrivebeskyttet. Kun til lokal administrativ test.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from projektstyring.backend.c5_sync.reader import (
    C5_DATASET,
    connect,
)
from projektstyring.backend.roerbot_c5_discovery import describe_table


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
PROJECT_ID = re.compile(r"V[0-9A-Za-z_-]{1,30}", re.I)

MAX_ROWS = 500
MAX_COLUMNS = 250
MAX_RESULTS = 50


def profile_categorical_columns(
    table: str,
    project_id: str,
    limit: int = 30,
) -> dict[str, Any]:
    """Find heltalsfelter med varierede værdier på et projekt."""

    if not isinstance(table, str) or not IDENTIFIER.fullmatch(table):
        raise ValueError("Ugyldigt tabelnavn.")

    if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(
        project_id
    ):
        raise ValueError("Ugyldigt projektnummer.")

    if type(limit) is not int or not 1 <= limit <= MAX_RESULTS:
        raise ValueError("Ugyldig resultatgrænse.")

    metadata = describe_table(table)

    available = {
        item["column_name"].upper(): item["column_name"]
        for item in metadata
    }

    if not {"DATASET", "PROJNUMBER"}.issubset(available):
        raise ValueError("Tabellen mangler projektfiltrering.")

    columns = [
        item["column_name"]
        for item in metadata
        if item["data_type"].lower() in {
            "int", "smallint", "tinyint", "bit", "bigint"
        }
        and IDENTIFIER.fullmatch(item["column_name"])
    ]

    if len(columns) > MAX_COLUMNS:
        raise ValueError("For mange heltalsfelter til denne test.")

    if not columns:
        return {
            "table": table,
            "project_id": project_id,
            "rows_examined": 0,
            "candidates": [],
            "note": "Ingen heltalsfelter fundet.",
        }

    selected = ", ".join(f"[{column}]" for column in columns)

    sql = f"""
        SELECT TOP ({MAX_ROWS + 1}) {selected}
        FROM [dbo].[{table}]
        WHERE [{available["DATASET"]}] = %s
          AND UPPER(
              LTRIM(RTRIM([{available["PROJNUMBER"]}]))
          ) = %s
    """

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(
                sql,
                (C5_DATASET, project_id.upper()),
            )
            rows = cursor.fetchall()
        finally:
            cursor.close()

    finally:
        connection.close()

    if len(rows) > MAX_ROWS:
        raise ValueError(
            "Projektet har flere end 500 rækker. "
            "Profilering kræver senere paginering."
        )

    candidates = []

    for column in columns:
        counts = Counter(row[column] for row in rows)

        # Felter med én værdi giver ingen klassifikation.
        if not 2 <= len(counts) <= 20:
            continue

        distribution = [
            {
                "value": value,
                "count": count,
            }
            for value, count in sorted(
                counts.items(),
                key=lambda item: (
                    -item[1],
                    str(item[0]),
                ),
            )
        ]

        distinct = len(counts)

        candidates.append({
            "column": column,
            "distinct_values": distinct,
            "distribution": distribution,
        })

    # Prioritér felter med flere kategorier frem for
    # simple ja/nej-flag. Det er kun en heuristik.
    candidates.sort(
        key=lambda item: (
            0 if 3 <= item["distinct_values"] <= 12 else 1,
            abs(item["distinct_values"] - 5),
            item["column"],
        )
    )

    return {
        "table": table,
        "project_id": project_id,
        "rows_examined": len(rows),
        "columns_examined": len(columns),
        "total_candidates": len(candidates),
        "candidates": candidates[:limit],
        "note": (
            "Disse felter varierer mellem projektrækker. "
            "Det beviser ikke, at de repræsenterer "
            "installationstyper eller andre bestemte "
            "forretningsbegreber. Rangeringen er heuristisk. "
            "Kun heltalsfelter undersøges."
        ),
    }
