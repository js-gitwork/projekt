"""Generelle C5-opdagelsesværktøjer til Rørbots native agent.

Skrivebeskyttede C5-undersøgelser.
Tekniske observationer kan gemmes i KnowledgeCatalog.
Kun til administrativ udvikling og test.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.roerbot_c5_query import query_c5
from projektstyring.backend.c5_sync.reader import C5_DATASET

from projektstyring.backend.roerbot_c5_discovery import (
    describe_table,
    discover_columns,
    discover_tables,
)
from projektstyring.backend.roerbot_c5_inspection import (
    inspect_values,
)
from projektstyring.backend.roerbot_c5_project_discovery import (
    discover_project_tables,
)
from projektstyring.backend.roerbot_c5_field_profiler import (
    profile_categorical_columns,
)
from projektstyring.backend.roerbot_knowledge_search import (
    search_knowledge,
)
from projektstyring.backend.roerbot_query_runner import (
    run_field_distribution,
)


def _tool(
    name: str,
    description: str,
    properties: dict,
    required: list[str],
) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


STRING = {"type": "string"}

DISCOVERY_TOOLS = [
    _tool(
        "query_c5",
        "Udfør en skrivebeskyttet T-SQL-forespørgsel mod C5. "
        "Understøtter generelle beregninger, optællinger, "
        "summeringer, gruppering, joins og hypotesetest. "
        "Ingen automatisk projekt- eller firmaafgrænsning. "
        "Afgræns selv relevante DATASET- og PROJNUMBER-felter. "
        "Projektnumre kan indeholde mellemrum og små bogstaver. "
        "Brug dokumenterede relationer og feltbetydninger. "
        "Returnerer højst 200 resultatrækker. "
        "Et SQL-resultat er teknisk evidens, ikke automatisk "
        "verificeret forretningsviden.",
        {"sql": STRING},
        ["sql"],
    ),
    _tool(
        "search_knowledge",
        "Søg målrettet i KnowledgeCatalog efter tidligere "
        "opdagelser, feltbeskrivelser og relationer. "
        "Et match er ikke automatisk verificeret.",
        {"query": STRING},
        ["query"],
    ),
    _tool(
        "discover_project_tables",
        "Find C5-tabeller med registreringer på projektet. "
        "Antal rækker dokumenterer ikke betydningen.",
        {"search": STRING},
        [],
    ),
    _tool(
        "discover_tables",
        "Søg i C5-tabellers navne og kolonnenavne.",
        {"search": STRING},
        ["search"],
    ),
    _tool(
        "discover_columns",
        "Find C5-kolonner på tværs af tabeller.",
        {"search": STRING},
        ["search"],
    ),
    _tool(
        "inspect_column_values",
        "Undersøg værdifordelingen for én kolonne "
        "på det aktuelle projekt.",
        {
            "table": STRING,
            "column": STRING,
        },
        ["table", "column"],
    ),
    _tool(
        "profile_categorical_columns",
        "Undersøg heltalsfelter i en C5-projekttabel "
        "og find felter, som opdeler rækkerne i kategorier. "
        "Brug dette, når brugerens spørgsmål handler om "
        "typer, kategorier eller grupper, og de relevante "
        "feltnavne er ukendte. Resultatet giver mulige "
        "kandidater, ikke verificerede feltbetydninger. "
        "Undersøg dokumentation og værdier før konklusion.",
        {"table": STRING},
        ["table"],
    ),
    _tool(
        "investigate_field_distribution",
        "Gennemfør en samlet planbaseret undersøgelse "
        "af værdier, typer, kategorier og deres forekomst "
        "på det aktuelle projekt. "
        "Brug værktøjet, når relevante datakilder "
        "eller kategorifelter endnu ikke er kendt. "
        "Værktøjet udarbejder en dataplan, finder "
        "mulige datakilder, undersøger kandidater, "
        "genbruger tidligere viden, undersøger "
        "relationer og henter aktuelle C5-data. "
        "Resultatet er foreløbig evidens, ikke "
        "automatisk verificeret forretningsviden. "
        "Værktøjet udfører kun feltfordelinger, "
        "ikke generelle beregninger. "
        "Fortsæt undersøgelsen med andre værktøjer, "
        "hvis resultatet ikke besvarer hele spørgsmålet.",
        {"question": STRING},
        ["question"],
    ),
]


DISCOVERY_TOOL_NAMES = {
    item["function"]["name"]
    for item in DISCOVERY_TOOLS
}


def execute_discovery_tool(
    name: str,
    args: dict[str, Any],
    *,
    project_id: str,
) -> Any:
    """Udfør ét af agentens undersøgelsesværktøjer."""

    if name not in DISCOVERY_TOOL_NAMES:
        raise ValueError(
            f"Ukendt opdagelsesværktøj: {name}"
        )

    if not isinstance(args, dict):
        raise ValueError(
            "Argumenterne skal være et objekt."
        )

    if name == "query_c5":
        if set(args) != {"sql"}:
            raise ValueError(
                "Ugyldige argumenter til SQL-undersøgelse."
            )

        result = query_c5(args["sql"])

        result["requested_project_id"] = project_id
        result["configured_dataset"] = C5_DATASET
        result["automatic_project_filter"] = False
        result["automatic_dataset_filter"] = False
        result["business_meaning_verified"] = False

        return result

    if name == "search_knowledge":
        return search_knowledge(
            query=args["query"],
            limit=8,
        )

    if name == "discover_project_tables":
        return discover_project_tables(
            project_id=project_id,
            search=args.get("search", ""),
            limit=60,
        )

    if name == "discover_tables":
        return discover_tables(
            search=args["search"],
            limit=100,
        )

    if name == "discover_columns":
        return discover_columns(
            search=args["search"],
            limit=100,
        )

    if name == "inspect_column_values":
        return inspect_values(
            table=args["table"],
            column=args["column"],
            project_id=project_id,
            limit=30,
        )

    if name == "profile_categorical_columns":
        return profile_categorical_columns(
            table=args["table"],
            project_id=project_id,
            limit=30,
        )

    if name == "investigate_field_distribution":
        if set(args) != {"question"}:
            raise ValueError(
                "Ugyldige argumenter til planundersøgelse."
            )

        question = args["question"]

        if not isinstance(question, str) or not question.strip():
            raise ValueError(
                "Undersøgelsesspørgsmålet mangler."
            )

        return run_field_distribution(
            question=question.strip(),
            project_id=project_id,
            max_tables=5,
            save_memory=True,
        )

    raise ValueError(
        f"Ukendt opdagelsesværktøj: {name}"
    )
