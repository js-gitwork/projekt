
"""Afklaringsværktøj til Rørbots native agent.

Bruges når C5-undersøgelser ikke kan afgøre en
forretningsmæssig betydning eller relation.

Ingen databaseændringer. Ingen automatisk verificering.
"""

from __future__ import annotations

from typing import Any


CLARIFICATION_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "request_clarification",
            "description": (
                "Afslut undersøgelsen med et præcist spørgsmål "
                "til en person, når flere plausible fortolkninger "
                "ikke kan afgøres ud fra tilgængelig evidens. "
                "Angiv muligheder, evidens og hvad der mangler. "
                "Brug ikke værktøjet, hvis du selv kan undersøge "
                "problemet yderligere med relevante læseværktøjer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "context": {"type": "string"},
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 5,
                    },
                    "evidence": {
                        "type": "array",
                        "items": {"type": "string"},
                        "maxItems": 10,
                    },
                    "missing_information": {
                        "type": "string"
                    },
                },
                "required": [
                    "question",
                    "context",
                    "options",
                    "evidence",
                    "missing_information",
                ],
                "additionalProperties": False,
            },
        },
    },
]


CLARIFICATION_TOOL_NAMES = {
    "request_clarification"
}


def _required_text(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} skal være tekst.")

    value = value.strip()

    if not value or len(value) > 2000:
        raise ValueError(f"Ugyldig længde for {name}.")

    return value


def execute_clarification_tool(
    name: str,
    args: dict[str, Any],
) -> dict[str, Any]:
    """Validér og returnér en uafklaret undersøgelse."""

    if name not in CLARIFICATION_TOOL_NAMES:
        raise ValueError("Ukendt afklaringsværktøj.")

    if not isinstance(args, dict):
        raise ValueError("Argumenter skal være et objekt.")

    options = args.get("options")

    if not isinstance(options, list) or not 2 <= len(options) <= 5:
        raise ValueError("Angiv mellem 2 og 5 muligheder.")

    evidence = args.get("evidence")

    if not isinstance(evidence, list) or len(evidence) > 10:
        raise ValueError("Ugyldig evidensliste.")

    return {
        "status": "needs_clarification",
        "question": _required_text(
            args.get("question"), "question"
        ),
        "context": _required_text(
            args.get("context"), "context"
        ),
        "options": [
            _required_text(item, "option")
            for item in options
        ],
        "evidence": [
            _required_text(item, "evidence")
            for item in evidence
        ],
        "missing_information": _required_text(
            args.get("missing_information"),
            "missing_information",
        ),
        "verification_status": "unresolved",
        "saved": False,
        "note": (
            "Afklaringen er ikke verificeret eller gemt. "
            "Et menneskeligt svar skal efterfølgende "
            "vurderes og registreres med kilde."
        ),
    }
