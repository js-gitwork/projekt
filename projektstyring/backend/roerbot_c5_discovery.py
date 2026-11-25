
"""Generel opdagelse af C5-tabeller og kolonner.

Alle funktioner læser udelukkende SQL Server-metadata.
Ingen faste lister over tabeller, felter eller arbejdsarter.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.c5_sync.reader import connect


def validate_limit(limit: int) -> None:
    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Limit skal være mellem 1 og 500.")


def discover_tables(
    search: str = "",
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Søg efter tabeller via tabelnavne og kolonnenavne."""

    validate_limit(limit)

    search = str(search or "").strip()

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(
                """
                SELECT DISTINCT TOP (%s)
                    t.TABLE_SCHEMA AS schema_name,
                    t.TABLE_NAME AS table_name
                FROM INFORMATION_SCHEMA.TABLES AS t
                WHERE t.TABLE_TYPE = 'BASE TABLE'
                  AND (
                    %s = ''
                    OR t.TABLE_NAME LIKE %s
                    OR EXISTS (
                        SELECT 1
                        FROM INFORMATION_SCHEMA.COLUMNS AS c
                        WHERE c.TABLE_SCHEMA = t.TABLE_SCHEMA
                          AND c.TABLE_NAME = t.TABLE_NAME
                          AND c.COLUMN_NAME LIKE %s
                    )
                  )
                ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
                """,
                (
                    limit,
                    search,
                    f"%{search}%",
                    f"%{search}%",
                ),
            )

            return cursor.fetchall()

        finally:
            cursor.close()

    finally:
        connection.close()


def discover_columns(
    search: str,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Søg efter kolonnenavne i alle synlige C5-tabeller."""

    validate_limit(limit)

    search = str(search or "").strip()

    if not search:
        raise ValueError("Angiv et søgeord.")

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(
                """
                SELECT TOP (%s)
                    TABLE_SCHEMA AS schema_name,
                    TABLE_NAME AS table_name,
                    COLUMN_NAME AS column_name,
                    DATA_TYPE AS data_type
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE COLUMN_NAME LIKE %s
                ORDER BY
                    TABLE_NAME,
                    ORDINAL_POSITION
                """,
                (
                    limit,
                    f"%{search}%",
                ),
            )

            return cursor.fetchall()

        finally:
            cursor.close()

    finally:
        connection.close()


def describe_table(
    table: str,
    schema: str = "dbo",
) -> list[dict[str, Any]]:
    """Returnér en tabels kolonner og datatyper."""

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(
                """
                SELECT
                    COLUMN_NAME AS column_name,
                    DATA_TYPE AS data_type,
                    IS_NULLABLE AS nullable,
                    CHARACTER_MAXIMUM_LENGTH AS max_length,
                    ORDINAL_POSITION AS position
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = %s
                  AND TABLE_NAME = %s
                ORDER BY ORDINAL_POSITION
                """,
                (schema, table),
            )

            return cursor.fetchall()

        finally:
            cursor.close()

    finally:
        connection.close()
