
"""Kontrollér mulige C5-relationer mod faktiske projektdata.

Måler match, manglende referencer, entydighed og
rækkeformering ved sammenkobling.

Ingen AI-kald, SQL-skrivning eller KnowledgeCatalog-ændringer.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from projektstyring.backend.roerbot_c5_project_reader import (
    read_project_data,
)


def check_relation_candidates(
    candidates: list[dict[str, Any]],
    *,
    project_id: str,
    page_size: int = 100,
    max_rows_per_table: int = 500,
) -> list[dict[str, Any]]:
    """Kontrollér relationer med projektfiltrerede C5-rækker."""

    if not isinstance(candidates, list):
        raise TypeError("Kandidater skal være en liste.")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    if not 1 <= page_size <= 100:
        raise ValueError("page_size skal være mellem 1 og 100.")

    if not 1 <= max_rows_per_table <= 500:
        raise ValueError(
            "max_rows_per_table skal være mellem 1 og 500."
        )

    # Saml de kolonner, der faktisk er nødvendige.
    required: dict[str, set[str]] = {}

    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("Ugyldig relationskandidat.")

        source_table = candidate["source_table"]
        source_column = candidate["source_column"]
        target_table = candidate["target_table"]
        target_column = candidate["target_column"]

        for table, column in (
            (source_table, source_column),
            (target_table, target_column),
        ):
            if not isinstance(table, str) or not table:
                raise ValueError("Ugyldigt tabelnavn.")

            if not isinstance(column, str) or not column:
                raise ValueError("Ugyldigt kolonnenavn.")

            required.setdefault(table, set()).add(column)

    # Læs hver tabel én gang, selv om den indgår i flere relationer.
    table_rows: dict[str, list[dict[str, Any]]] = {}

    for table, column_names in required.items():
        columns = sorted(column_names)
        rows: list[dict[str, Any]] = []
        offset = 0

        while True:
            result = read_project_data(
                table=table,
                project_id=project_id,
                columns=columns,
                limit=page_size,
                offset=offset,
            )

            if result.get("project_id") != project_id:
                raise ValueError(
                    f"Forkert projekt i resultatet fra {table}."
                )

            batch = result.get("rows")

            if not isinstance(batch, list):
                raise ValueError(
                    f"Ugyldigt rækkeformat fra {table}."
                )

            total = result.get("total_rows")

            if type(total) is not int or total < 0:
                raise ValueError(
                    f"Ugyldigt samlet rækkeantal fra {table}."
                )

            if total > max_rows_per_table:
                raise ValueError(
                    f"{table} har {total} rækker. "
                    "Den fastsatte undersøgelsesgrænse er "
                    f"{max_rows_per_table}."
                )

            if any(not isinstance(row, dict) for row in batch):
                raise ValueError(
                    f"Ugyldige rækker fra {table}."
                )

            rows.extend(batch)

            if len(rows) > max_rows_per_table:
                raise ValueError(
                    f"For mange rækker hentet fra {table}."
                )

            if not result.get("has_more", False):
                break

            if not batch:
                raise ValueError(
                    f"Tom side under læsning af {table}."
                )

            offset += len(batch)

        if len(rows) != total:
            raise ValueError(
                f"Ufuldstændig læsning af {table}: "
                f"{len(rows)} af {total} rækker."
            )

        table_rows[table] = rows

    results = []

    for candidate in candidates:
        source_table = candidate["source_table"]
        source_column = candidate["source_column"]
        target_table = candidate["target_table"]
        target_column = candidate["target_column"]

        sources = table_rows[source_table]
        targets = table_rows[target_table]

        target_counts = Counter(
            row.get(target_column)
            for row in targets
            if row.get(target_column) is not None
        )

        source_values = [
            row.get(source_column)
            for row in sources
        ]

        null_references = sum(
            value is None
            for value in source_values
        )

        nonnull_values = [
            value
            for value in source_values
            if value is not None
        ]

        matched = sum(
            value in target_counts
            for value in nonnull_values
        )

        missing = len(nonnull_values) - matched

        # Hvor mange rækker ville et INNER JOIN danne?
        join_rows = sum(
            target_counts.get(value, 0)
            for value in nonnull_values
        )

        duplicate_target_keys = sum(
            count > 1
            for count in target_counts.values()
        )

        duplicate_source_references = sum(
            count > 1
            for count in Counter(nonnull_values).values()
        )

        match_percentage = (
            round(100 * matched / len(nonnull_values), 2)
            if nonnull_values
            else None
        )

        if not nonnull_values:
            cardinality = "insufficient_data"
        elif duplicate_target_keys:
            cardinality = "target_not_unique"
        elif duplicate_source_references:
            cardinality = "many_to_one_possible"
        else:
            cardinality = "one_to_one_possible"

        results.append({
            "source_table": source_table,
            "source_column": source_column,
            "target_table": target_table,
            "target_column": target_column,
            "source_rows": len(sources),
            "target_rows": len(targets),
            "nonnull_references": len(nonnull_values),
            "null_references": null_references,
            "matched_references": matched,
            "missing_references": missing,
            "match_percentage": match_percentage,
            "duplicate_source_reference_values": (
                duplicate_source_references
            ),
            "duplicate_target_key_values": (
                duplicate_target_keys
            ),
            "estimated_inner_join_rows": join_rows,
            "cardinality_observation": cardinality,
            "relationship_verified": False,
            "business_meaning_verified": False,
            "status": "data_checked",
            "note": (
                "Match er observeret inden for projektet. "
                "Det dokumenterer ikke relationens "
                "forretningsmæssige betydning."
            ),
        })

    return results
