
"""Undersøg C5-kodebetegnelser på tværs af projekter.

Anvender aktuelle kodeværdier og seneste ETLOG-ændring
pr. post. Resultaterne er observationer, ikke en
autoritativ kodeordbog.

Ingen AI-kald, ingen databaseændringer og ingen lagring.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.c5_sync.reader import (
    C5_DATASET,
    connect,
)


def investigate_code_labels(
    *,
    table: str,
    field: str,
    tablefile: int,
) -> dict[str, Any]:
    """Undersøg en kendt C5-tabel-/logkombination."""

    # Første fase: kun den konkret undersøgte relation.
    # Udvides først, når TABLEFILE-mapping kan verificeres.
    if (table.upper(), field.upper(), tablefile) != (
        "ETPROKONTROL",
        "INSTEJER",
        533,
    ):
        raise ValueError(
            "Tabel, felt og TABLEFILE er ikke godkendt "
            "til denne undersøgelse."
        )

    sql = """
    WITH latest AS (
        SELECT
            l.DATASET,
            l.REFID,
            l.NYVXRDI,
            ROW_NUMBER() OVER (
                PARTITION BY l.DATASET, l.REFID
                ORDER BY
                    l.DATE_ DESC,
                    l.TIME DESC,
                    l.ROWNUMBER DESC
            ) AS rn
        FROM dbo.ETLOG AS l
        WHERE l.DATASET = %s
          AND l.TABLEFILE = %s
          AND UPPER(LTRIM(RTRIM(l.FIELD))) = %s
    )
    SELECT
        k.INSTEJER AS current_code,
        LTRIM(RTRIM(l.NYVXRDI)) AS latest_logged_label,
        COUNT_BIG(*) AS records
    FROM latest AS l
    JOIN dbo.ETPROKONTROL AS k
      ON k.DATASET = l.DATASET
     AND k.ROWNUMBER = l.REFID
    WHERE l.rn = 1
      AND k.DATASET = %s
    GROUP BY
        k.INSTEJER,
        LTRIM(RTRIM(l.NYVXRDI))
    ORDER BY
        k.INSTEJER,
        records DESC,
        latest_logged_label
    """

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            cursor.execute(
                sql,
                (
                    C5_DATASET,
                    tablefile,
                    field.upper(),
                    C5_DATASET,
                ),
            )

            rows = cursor.fetchall()

        finally:
            cursor.close()

    finally:
        connection.close()

    observations = []

    for row in rows:
        observations.append({
            "current_code": row["current_code"],
            "latest_logged_label": row["latest_logged_label"],
            "records": int(row["records"]),
        })

    by_code: dict[str, list[dict[str, Any]]] = {}

    for item in observations:
        key = str(item["current_code"])
        by_code.setdefault(key, []).append({
            "label": item["latest_logged_label"],
            "records": item["records"],
        })

    candidates = []

    for code, labels in by_code.items():
        ranked = sorted(
            labels,
            key=lambda item: -item["records"],
        )

        total = sum(
            item["records"] for item in ranked
        )

        leading = ranked[0]

        candidates.append({
            "code": code,
            "suggested_label": leading["label"],
            "supporting_records": leading["records"],
            "historical_records": total,
            "support_percentage": round(
                100 * leading["records"] / total,
                2,
            ),
            "other_observed_labels": ranked[1:],
            "verified": False,
        })

    candidates.sort(
        key=lambda item: (
            item["code"].casefold()
        )
    )

    return {
        "table": table,
        "field": field,
        "tablefile": tablefile,
        "scope": "cross_project",
        "observation_count": sum(
            item["records"] for item in observations
        ),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "authoritative_mapping": False,
        "saved": False,
        "limitations": [
            "Kun poster med ETLOG-historik indgår.",
            "Senest loggede tekst kan afvige fra aktuel kode.",
            "Observationerne dokumenterer ikke en officiel enum.",
            "TABLEFILE-tilknytningen er endnu ikke "
            "verificeret mod en autoritativ tabeldefinition.",
            "Data er ikke læst som et transaktionelt snapshot.",
        ],
    }
