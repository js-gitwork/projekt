
"""Undersøg hvilke C5-tabeller der indeholder projektdata.

Skrivebeskyttet metadataopdagelse og optælling.
Ingen faste tabellister eller arbejdsarter.
"""

from __future__ import annotations

import re
from typing import Any

from projektstyring.backend.c5_sync.reader import connect


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
PROJECT_ID = re.compile(r"V[0-9A-Za-z_-]{1,30}", re.I)


def discover_project_tables(
    project_id: str,
    search: str = "",
    limit: int = 60,
) -> dict[str, Any]:
    """Find tabeller med DATASET og PROJNUMBER og tæl projektrækker."""

    if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(
        project_id
    ):
        raise ValueError("Ugyldigt projektnummer.")

    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Limit skal være mellem 1 og 100.")

    search = str(search or "").strip()

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(
                """
                SELECT TOP (%s)
                    c.TABLE_SCHEMA AS schema_name,
                    c.TABLE_NAME AS table_name
                FROM INFORMATION_SCHEMA.COLUMNS AS c
                INNER JOIN INFORMATION_SCHEMA.TABLES AS t
                    ON t.TABLE_SCHEMA = c.TABLE_SCHEMA
                   AND t.TABLE_NAME = c.TABLE_NAME
                WHERE t.TABLE_TYPE = 'BASE TABLE'
                  AND c.COLUMN_NAME IN ('DATASET', 'PROJNUMBER')
                  AND (
                      %s = ''
                      OR c.TABLE_NAME LIKE %s
                  )
                GROUP BY c.TABLE_SCHEMA, c.TABLE_NAME
                HAVING COUNT(DISTINCT c.COLUMN_NAME) = 2
                ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME
                """,
                (limit, search, f"%{search}%"),
            )

            candidates = cursor.fetchall()
            results = []
            errors = []

            for candidate in candidates:
                schema = candidate["schema_name"]
                table = candidate["table_name"]

                if not (
                    IDENTIFIER.fullmatch(schema)
                    and IDENTIFIER.fullmatch(table)
                ):
                    continue

                try:
                    cursor.execute(
                        f"""
                        SELECT COUNT_BIG(*) AS row_count
                        FROM [{schema}].[{table}]
                        WHERE [DATASET] = %s
                          AND UPPER(
                              LTRIM(RTRIM([PROJNUMBER]))
                          ) = %s
                        """,
                        ("VPO", project_id.upper()),
                    )

                    count = cursor.fetchone()["row_count"]

                    if count:
                        results.append({
                            "schema_name": schema,
                            "table_name": table,
                            "row_count": int(count),
                        })

                except Exception as error:
                    errors.append({
                        "table_name": table,
                        "error_type": type(error).__name__,
                    })

            results.sort(
                key=lambda item: (
                    -item["row_count"],
                    item["table_name"],
                )
            )

            return {
                "project_id": project_id,
                "tables": results,
                "tables_checked": len(candidates),
                "candidate_limit": limit,
                "errors": errors,
                "note": (
                    "Antal rækker viser kun datatilgængelighed. "
                    "Det dokumenterer ikke tabellernes "
                    "forretningsmæssige betydning. "
                    "Kun tabeller med DATASET og PROJNUMBER "
                    "undersøges. Andre projektrelationer "
                    "kan eksistere."
                ),
            }

        finally:
            cursor.close()

    finally:
        connection.close()
