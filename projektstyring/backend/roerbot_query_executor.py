
"""Afgrænset udførelse af Rørbots dataplaner.

Første version:
- Læs et konkret C5-felt på et konkret projekt.
- Find forskellige værdier og deres forekomst.
- Genbrug eksisterende feltobservationer.
- Bevar forskellen på data og historiske kodefortolkninger.

Ingen AI-kald, vilkårlig SQL eller databaseskrivning.
Denne funktion godkender ikke kandidatens forretningsbetydning.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from projektstyring.backend.roerbot_c5_project_reader import (
    read_project_data,
)
from projektstyring.backend.roerbot_field_knowledge import (
    find_field_knowledge,
)


PAGE_SIZE = 100
MAX_ROWS = 500


def parse_documented_enum(enum_text: str) -> dict[str, str]:
    """Oversæt dokumenterede ENUM-definitioner deterministisk."""

    if not isinstance(enum_text, str):
        raise ValueError("ENUM-definition skal være tekst.")

    enum_text = enum_text.strip()

    if not enum_text:
        return {}

    # Komma er kun separator, når det efterfølges
    # af en ny numerisk kode og et lighedstegn.
    # Dermed bevares eksempelvis værdien "1,25".
    parts = re.split(
        r",\s*(?=-?\d+\s*=)",
        enum_text,
    )

    mapping = {}

    for part in parts:
        match = re.fullmatch(
            r"\s*(-?\d+)\s*=(.*)",
            part,
            flags=re.DOTALL,
        )

        if match is None:
            raise ValueError(
                f"Ugyldig ENUM-definition: {part}"
            )

        code = str(int(match.group(1)))
        label = match.group(2).strip()

        if re.search(r"\d+\s*=", label):
            raise ValueError(
                "Mulig manglende separator i ENUM-definition."
            )

        if label.startswith(chr(34)) or label.endswith(chr(34)):
            if (
                len(label) < 2
                or not label.startswith(chr(34))
                or not label.endswith(chr(34))
            ):
                raise ValueError("Ugyldig citeret ENUM-tekst.")

            label = label[1:-1]

        if code in mapping:
            raise ValueError(f"Dubleret ENUM-kode: {code}")

        mapping[code] = label

    return mapping


def resolve_documented_labels(
    knowledge: dict[str, Any],
) -> dict[str, Any]:
    """Saml betroede kodeoversættelser og bevar konflikter."""

    definitions = {}
    errors = []

    for item in knowledge.get("documentation", []):

        if (
            item.get("classification")
            != "documented_field_metadata"
            or item.get("data_type") != "ENUM"
        ):
            continue

        try:
            mapping = parse_documented_enum(
                item.get("enum_text") or ""
            )
        except ValueError as error:
            errors.append({
                "knowledge_key": item.get("knowledge_key"),
                "error": str(error),
            })
            continue

        for code, label in mapping.items():
            definitions.setdefault(code, []).append({
                "label": label,
                "source": item.get("documentation_source"),
                "knowledge_key": item.get("knowledge_key"),
                "documentation_sha256": item.get(
                    "documentation_sha256"
                ),
            })

    labels = {}
    conflicts = {}

    for code, items in definitions.items():
        distinct = {item["label"] for item in items}

        if len(distinct) == 1:
            labels[code] = {
                "label": items[0]["label"],
                "evidence": items,
            }
        else:
            conflicts[code] = items

    return {
        "labels": labels,
        "conflicts": conflicts,
        "errors": errors,
    }


def execute_field_distribution(
    *,
    project_id: str,
    table: str,
    column: str,
) -> dict[str, Any]:
    """Læs og optæl faktiske værdier i et C5-projektfelt."""

    if not all(
        isinstance(value, str) and value.strip()
        for value in (project_id, table, column)
    ):
        raise ValueError(
            "Projekt, tabel og kolonne skal angives."
        )

    rows: list[dict[str, Any]] = []
    offset = 0
    total = None

    while True:
        result = read_project_data(
            table=table,
            project_id=project_id,
            columns=[column],
            limit=PAGE_SIZE,
            offset=offset,
        )

        if result.get("project_id") != project_id:
            raise ValueError("Forkert projekt i C5-resultatet.")

        reported_total = result["total_rows"]

        if type(reported_total) is not int:
            raise ValueError("Ugyldigt samlet rækkeantal.")

        if reported_total > MAX_ROWS:
            raise ValueError(
                f"Tabellen har {reported_total} projektrækker. "
                f"Grænsen er {MAX_ROWS}."
            )

        if total is None:
            total = reported_total
        elif total != reported_total:
            raise ValueError(
                "Projektets rækkeantal ændrede sig under læsning."
            )

        batch = result["rows"]

        if not isinstance(batch, list):
            raise ValueError("Ugyldigt rækkeformat.")

        rows.extend(batch)

        if len(rows) > MAX_ROWS:
            raise ValueError("For mange rækker.")

        if not result["has_more"]:
            break

        if not batch:
            raise ValueError("Tom side under C5-læsning.")

        offset += len(batch)

    if len(rows) != total:
        raise ValueError(
            f"Ufuldstændig læsning: {len(rows)} af {total}."
        )

    # Find det faktiske kolonnenavn i resultatet.
    # C5 kan returnere andre store/små bogstaver.
    field_names = {
        key.upper()
        for row in rows
        for key in row
    }

    if rows and column.upper() not in field_names:
        raise ValueError("Det ønskede felt mangler i resultatet.")

    values = []

    for row in rows:
        matches = [
            value
            for key, value in row.items()
            if key.upper() == column.upper()
        ]

        if len(matches) != 1:
            raise ValueError(
                "Feltet kunne ikke identificeres entydigt."
            )

        value = matches[0]

        if value is None:
            values.append(None)
        elif isinstance(value, (int, float, str)):
            values.append(str(value))
        else:
            raise ValueError(
                "Feltet indeholder en ikke-understøttet datatype."
            )

    counts = Counter(values)

    # Katalogopslaget er sekundært.
    # Manglende viden må ikke ændre faktiske C5-optællinger.
    knowledge_error = None

    try:
        knowledge = find_field_knowledge(
            table=table,
            column=column,
        )
    except Exception as error:
        knowledge_error = type(error).__name__
        knowledge = {
            "observations": [],
            "search_complete": False,
        }

    observations = knowledge.get("observations", [])
    complete = knowledge.get("search_complete") is True

    by_code: dict[str, list[dict[str, Any]]] = {}

    for item in observations:
        by_code.setdefault(
            str(item["code"]),
            [],
        ).append(item)

    documented = resolve_documented_labels(knowledge)

    distribution = []

    for value, count in sorted(
        counts.items(),
        key=lambda item: (
            item[0] is None,
            str(item[0]),
        ),
    ):
        matching = (
            by_code.get(value, [])
            if value is not None
            else []
        )

        # Flere forskellige historiske målinger kan findes
        # for samme kode. Vi vælger ikke vilkårligt imellem dem.
        observation = (
            matching[0]
            if complete and len(matching) == 1
            else None
        )

        documented_label = documented["labels"].get(value)

        documentation_conflict = (
            value in documented["conflicts"]
        )

        label_authoritative = (
            documented_label is not None
            and not documentation_conflict
            and not documented["errors"]
            and complete
        )

        if label_authoritative:
            label = documented_label["label"]
            label_status = "documented"
        elif documentation_conflict:
            label = None
            label_status = "conflicting_documentation"
        elif documented_label is not None or documented["errors"]:
            label = None
            label_status = "documentation_uncertain"
        elif observation is not None:
            label = observation.get("suggested_label")
            label_status = "historical_observation"
        else:
            label = None
            label_status = "unknown"

        distribution.append({
            "label": label,
            "label_status": label_status,
            "documented_label": (
                documented_label["label"]
                if documented_label is not None
                else None
            ),
            "documentation_evidence": (
                documented_label["evidence"]
                if documented_label is not None
                else []
            ),
            "documentation_conflicts": (
                documented["conflicts"].get(value, [])
            ),
            "value": value,
            "count": count,
            "historical_label": (
                observation.get("suggested_label")
                if observation else None
            ),
            "historical_support": (
                {
                    "supporting_records": observation[
                        "supporting_records"
                    ],
                    "historical_records": observation[
                        "historical_records"
                    ],
                    "other_observed_labels": observation[
                        "other_observed_labels"
                    ],
                }
                if observation else None
            ),
            "label_authoritative": label_authoritative,
            "knowledge_observation_count": len(matching),
        })

    return {
        "project_id": project_id,
        "table": table,
        "column": column,
        "source": "c5",
        "status": "data_retrieved",
        "total_rows": len(rows),
        "distinct_values": len(distribution),
        "distribution": distribution,
        "knowledge_search_complete": complete,
        "documentation_errors": documented["errors"],
        "documented_metadata_available": bool(
            knowledge.get("documentation")
        ),
        "documented_value_count": sum(
            item["label_authoritative"]
            for item in distribution
        ),
        "all_observed_codes_documented": (
            bool(distribution)
            and all(
                item["label_authoritative"]
                for item in distribution
            )
        ),
        "business_meaning_verified": False,
        "knowledge_error": knowledge_error,
        "candidate_semantics_verified": False,
        "ready_for_authoritative_answer": False,
        "limitations": [
            "Rækketællinger er ikke nødvendigvis "
            "antal installationer eller udførte arbejder.",
            "Dokumenterede kodebetegnelser har forrang "
            "frem for historiske observationer.",
            "Historiske betegnelser er ikke autoritative.",
            "Dokumenteret kodebetydning verificerer ikke "
            "automatisk registreringsenheden eller arbejdsstatus.",
            "Kandidatfeltets forretningsbetydning "
            "er ikke verificeret af denne funktion.",
            "Data er ikke læst som et transaktionelt snapshot.",
            "Kun én tabel og ét felt er undersøgt.",
        ],
    }
