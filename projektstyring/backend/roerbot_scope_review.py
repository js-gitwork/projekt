
"""Kontrol af datakildernes omfang i Rørbots undersøgelser.

Sammenligner tabeller som datakilder i stedet for at
behandle hver kolonne som en selvstændig datakilde.

Rækkeantal dokumenterer ikke semantik, fuldstændighed
eller registreringsenhed.

Ingen AI-kald eller databaseændringer.
"""

from __future__ import annotations

from typing import Any


def review_candidate_scope(
    evidence: dict[str, Any],
    decision: dict[str, Any],
) -> dict[str, Any]:
    """Undersøg mulige forskelle mellem datakilder."""

    if evidence.get("project_id") != decision.get("project_id"):
        raise ValueError("Projektidentifikatorerne stemmer ikke.")

    candidates = evidence.get("candidates")

    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Kandidatevidens mangler.")

    selected = decision.get("selected")

    if selected is None:
        return {
            "status": "needs_candidate_selection",
            "ready_to_execute": False,
            "comparisons": [],
            "questions": [],
        }

    if not isinstance(selected, dict):
        raise ValueError("Ugyldigt kandidatvalg.")

    matching = [
        item for item in candidates
        if item.get("table") == selected.get("table")
        and item.get("column") == selected.get("column")
    ]

    if len(matching) != 1:
        raise ValueError(
            "Valgt felt findes ikke entydigt i evidensen."
        )

    chosen = matching[0]
    selected_rows = chosen["project_rows"]

    if type(selected_rows) is not int or selected_rows < 0:
        raise ValueError("Ugyldigt rækkeantal.")

    sources: dict[str, dict[str, Any]] = {}

    for item in candidates:
        table = item["table"]
        column = item["column"]
        rows = item["project_rows"]

        if (
            not isinstance(table, str)
            or not isinstance(column, str)
            or type(rows) is not int
            or rows < 0
        ):
            raise ValueError("Ugyldig kandidatevidens.")

        if table not in sources:
            sources[table] = {
                "table": table,
                "project_rows": rows,
                "candidate_columns": [],
            }
        elif sources[table]["project_rows"] != rows:
            raise ValueError(
                f"Modstridende rækkeantal for {table}."
            )

        if column not in sources[table]["candidate_columns"]:
            sources[table]["candidate_columns"].append(column)

    comparisons = []

    for table, source in sources.items():
        if table == chosen["table"]:
            continue

        comparisons.append({
            "table": table,
            "project_rows": source["project_rows"],
            "selected_rows": selected_rows,
            "difference": source["project_rows"] - selected_rows,
            "candidate_columns": source["candidate_columns"],
            "meaning_verified": False,
            "same_population_verified": False,
        })

    comparisons.sort(
        key=lambda item: (
            -item["project_rows"],
            item["table"],
        )
    )

    larger_sources = [
        item for item in comparisons
        if item["project_rows"] > selected_rows
    ]

    questions = [
        "Hvilken registreringsenhed repræsenterer hver tabel?",
        "Dækker tabellerne samme population eller forskellige "
        "dele af projektets arbejde?",
        "Er der dokumentation for det valgte felts betydning?",
        "Kan den valgte datakilde opfylde hele dataplanen?",
        "Kræves en dokumenteret relation mellem tabellerne?",
    ]

    return {
        "status": (
            "scope_review_required"
            if comparisons
            else "scope_not_disproven"
        ),
        "selected": {
            "table": chosen["table"],
            "column": chosen["column"],
            "project_rows": selected_rows,
        },
        "comparisons": comparisons,
        "larger_source_count": len(larger_sources),
        "sources_compared": len(comparisons),
        "questions": questions,
        "ready_to_execute": False,
        "note": (
            "Alle øvrige profilerede tabeller vises, uanset "
            "rækkeantal. En større eller mindre tabel er ikke "
            "automatisk mere relevant. Sammenlign population, "
            "registreringsenhed og dokumentation."
        ),
    }
