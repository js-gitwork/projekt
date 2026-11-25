
"""Find mulige relationer mellem C5-tabeller ud fra metadata.

Finder strukturelle kandidater, ikke verificerede relationer.

Ingen AI-kald, SQL-forespørgsler eller databaseændringer.
"""

from __future__ import annotations

from typing import Any


INTEGER_TYPES = {
    "int",
    "bigint",
    "smallint",
    "tinyint",
}

REFERENCE_NAMES = {
    "REFID",
    "PARENTID",
    "PARENTROWNUMBER",
}


def discover_relation_candidates(
    metadata: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Find mulige referencer mellem forskellige tabeller."""

    if not isinstance(metadata, dict):
        raise TypeError("Metadata skal være et objekt.")

    columns_by_table = {}

    for table, columns in metadata.items():
        if not isinstance(table, str) or not isinstance(columns, list):
            raise ValueError("Ugyldige tabelmetadata.")

        indexed = {}

        for column in columns:
            name = column.get("column_name")
            data_type = column.get("data_type")

            if not isinstance(name, str) or not isinstance(data_type, str):
                raise ValueError("Ugyldige kolonnemetadata.")

            indexed[name.upper()] = data_type.lower()

        columns_by_table[table] = indexed

    candidates = []

    for source_table, source_columns in columns_by_table.items():
        for reference in sorted(REFERENCE_NAMES):

            source_type = source_columns.get(reference)

            if source_type not in INTEGER_TYPES:
                continue

            for target_table, target_columns in columns_by_table.items():
                if source_table == target_table:
                    continue

                target_type = target_columns.get("ROWNUMBER")

                if target_type not in INTEGER_TYPES:
                    continue

                if not (
                    source_type == target_type
                    or (
                        source_type in INTEGER_TYPES
                        and target_type in INTEGER_TYPES
                    )
                ):
                    continue

                shared_scope = [
                    name
                    for name in ("DATASET", "PROJNUMBER")
                    if (
                        name in source_columns
                        and name in target_columns
                    )
                ]

                candidates.append({
                    "source_table": source_table,
                    "source_column": reference,
                    "target_table": target_table,
                    "target_column": "ROWNUMBER",
                    "shared_scope": shared_scope,
                    "relationship_verified": False,
                    "cardinality_verified": False,
                    "status": "metadata_candidate",
                    "reason": (
                        "Muligt referencefelt med kompatibel "
                        "heltalstype og en mulig målnøgle."
                    ),
                })

    return candidates
