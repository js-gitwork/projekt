
"""Undersøg C5-kodefelter ved hjælp af ETLOG.

Genbruger den eksisterende skrivebeskyttede projektlæser.

Resultatet er observerede sammenhænge mellem aktuelle
numeriske værdier og historiske tekstbetegnelser.

Historiske tekster er IKKE autoritativ dokumentation
for de aktuelle kodebetydninger.

Ingen AI-kald og ingen databaseændringer.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from projektstyring.backend.c5_sync.reader import (
    C5_DATASET,
    connect,
)
from projektstyring.backend.roerbot_c5_discovery import (
    describe_table,
)
from projektstyring.backend.roerbot_c5_project_reader import (
    read_project_data,
)


PAGE_SIZE = 100
MAX_PROJECT_ROWS = 500

REQUIRED_LOG_COLUMNS = {
    "DATASET",
    "REFID",
    "TABLEFILE",
    "FIELD",
    "DATE_",
    "TIME",
    "ROWNUMBER",
    "NYVXRDI",
}


def _available_columns(table: str) -> set[str]:
    """Hent kolonnenavne fra C5's faktiske metadata."""

    return {
        str(item["column_name"]).upper()
        for item in describe_table(table=table)
    }


def _read_codes(
    *,
    table: str,
    field: str,
    project_id: str,
) -> list[dict[str, Any]]:
    """Læs samtlige projektrækker inden for sikkerhedsgrænsen."""

    rows = []
    offset = 0

    while True:
        result = read_project_data(
            table=table,
            project_id=project_id,
            columns=[field],
            limit=PAGE_SIZE,
            offset=offset,
        )

        total = result["total_rows"]

        if total > MAX_PROJECT_ROWS:
            raise ValueError(
                "Projektet har {} rækker i {}. "
                "Grænsen er {}.".format(
                    total, table, MAX_PROJECT_ROWS
                )
            )

        batch = result["rows"]
        rows.extend(batch)

        if not result["has_more"]:
            if len(rows) != total:
                raise ValueError(
                    "Ufuldstændig læsning af projektdata."
                )
            return rows

        if not batch:
            raise ValueError("Tom side under projektlæsning.")

        offset += len(batch)


def _latest_log_labels(
    *,
    row_ids: list[int],
    field: str,
    tablefile: int,
) -> dict[int, str | None]:
    """Find den senest loggede tekst for hver C5-række."""

    labels: dict[int, str | None] = {}

    if not row_ids:
        return labels

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        try:
            for start in range(0, len(row_ids), PAGE_SIZE):
                batch = row_ids[start:start + PAGE_SIZE]

                placeholders = ", ".join(
                    ["%s"] * len(batch)
                )

                sql = """
                    WITH ranked AS (
                        SELECT
                            [REFID],
                            [NYVXRDI],
                            ROW_NUMBER() OVER (
                                PARTITION BY [REFID]
                                ORDER BY
                                    [DATE_] DESC,
                                    [TIME] DESC,
                                    [ROWNUMBER] DESC
                            ) AS rn
                        FROM [dbo].[ETLOG]
                        WHERE [DATASET] = %s
                          AND [TABLEFILE] = %s
                          AND UPPER(
                              LTRIM(RTRIM([FIELD]))
                          ) = %s
                          AND [REFID] IN ({})
                    )
                    SELECT [REFID], [NYVXRDI]
                    FROM ranked
                    WHERE rn = 1
                """.format(placeholders)

                parameters = (
                    C5_DATASET,
                    tablefile,
                    field.upper(),
                    *batch,
                )

                cursor.execute(sql, parameters)

                for item in cursor.fetchall():
                    refid = int(item["REFID"])
                    label = item["NYVXRDI"]

                    labels[refid] = (
                        str(label).strip()
                        if label is not None
                        else None
                    )

        finally:
            cursor.close()

    finally:
        connection.close()

    return labels


def inspect_enum_history(
    *,
    table: str,
    field: str,
    tablefile: int,
    project_id: str,
) -> dict[str, Any]:
    """Sammenhold aktuelle koder med historiske C5-tekster."""

    if (
        not isinstance(table, str)
        or not table
        or not isinstance(field, str)
        or not field
    ):
        raise ValueError("Tabel og felt skal angives.")

    if type(tablefile) is not int or tablefile < 0:
        raise ValueError("Ugyldigt C5 TABLEFILE-nummer.")

    columns = _available_columns(table)

    if field.upper() not in columns:
        raise ValueError(
            "Feltet findes ikke i den angivne tabel."
        )

    log_columns = _available_columns("ETLOG")

    if not REQUIRED_LOG_COLUMNS.issubset(log_columns):
        raise ValueError(
            "ETLOG mangler nødvendige historikfelter."
        )

    rows = _read_codes(
        table=table,
        field=field,
        project_id=project_id,
    )

    current = {}

    for row in rows:
        refid = row.get("ROWNUMBER")
        code = row.get(field)

        if refid is None:
            raise ValueError("Projektpost mangler ROWNUMBER.")

        refid = int(refid)

        if refid in current:
            raise ValueError("Dubleret ROWNUMBER.")

        if code is not None and (
            isinstance(code, bool)
            or not isinstance(code, (int, str))
        ):
            raise ValueError(
                "Feltet indeholder en ikke-understøttet kodetype."
            )

        current[refid] = code

    labels = _latest_log_labels(
        row_ids=list(current),
        field=field,
        tablefile=tablefile,
    )

    combinations = Counter()
    code_counts = Counter()
    without_log = 0

    for refid, code in current.items():
        code_text = (
            str(code) if code is not None else "(NULL)"
        )

        code_counts[code_text] += 1

        if refid not in labels:
            without_log += 1
            continue

        label = labels[refid]

        combinations[
            (code_text, label if label else "(tom tekst)")
        ] += 1

    observations = [
        {
            "current_code": code,
            "latest_logged_label": label,
            "records": count,
        }
        for (code, label), count in sorted(
            combinations.items(),
            key=lambda item: (
                item[0][0],
                -item[1],
                item[0][1],
            ),
        )
    ]

    return {
        "source": "c5",
        "project_id": project_id,
        "table": table,
        "field": field,
        "tablefile": tablefile,
        "project_rows": len(rows),
        "rows_with_history": len(labels),
        "rows_without_history": without_log,
        "current_code_counts": dict(
            sorted(code_counts.items())
        ),
        "observations": observations,
        "observation_count": len(observations),
        "verification_status": "discovered",
        "authoritative_mapping": False,
        "saved": False,
        "limitations": [
            "Kun det angivne projekt er undersøgt.",
            "ETLOG kan mangle historiske ændringer.",
            "Senest loggede tekst er ikke nødvendigvis "
            "den aktuelle kodebetegnelse.",
            "Resultatet er ikke et transaktionelt snapshot.",
            "TABLEFILE-nummerets tilknytning til tabellen "
            "skal være dokumenteret separat.",
        ],
    }
