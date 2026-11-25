
"""AI-baseret dataplanlægning for Rørbot.

Oversætter et spørgsmål til et valideret informationsbehov.
Ingen C5-læsning eller databaseændringer.
"""

from __future__ import annotations

import json

from projektstyring.backend.ai_gateway import ai
from projektstyring.backend.roerbot_query_plan import QueryPlan


SYSTEM_PROMPT = """
Du er dataplanlægger for Rørbot.

Din opgave er at forstå, HVILKE oplysninger der er
nødvendige for at besvare brugerens spørgsmål.

Du skal IKKE finde SQL-tabeller, skrive SQL, hente data
eller forsøge at besvare spørgsmålet endnu.

Returnér ét JSON-objekt med følgende felter:

goal: tekst
filters: objekt med logiske filtre
required_data: liste over nødvendige databehov
group_by: liste over nødvendige grupperinger
calculations: liste over ønskede beregninger
verification: liste over nødvendige kontroller
ambiguities: liste over mulige uklarheder

Regler:
- Brug logiske informationsbegreber.
- Opfind ikke C5-tabeller eller kolonnenavne.
- Opfind ikke forretningsmæssige kodebetydninger.
- Skeln mellem registreringer, mængder og udført arbejde.
- Angiv usikkerhed om optællingsenheder og dubletter.
- Beskriv ikke logiske begreber som verificerede databasefelter.
- Brug ikke datafiltre, som spørgsmålet ikke begrunder.
- Hvis spørgsmålet er tvetydigt, registrér tvetydigheden.
- Planen skal være så målrettet som muligt.
- Returnér kun gyldigt JSON.
""".strip()


def create_query_plan(
    question: str,
    *,
    project_id: str,
) -> QueryPlan:
    """Opret og validér en dataplan via Mistral."""

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Spørgsmålet må ikke være tomt.")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    response = ai.chat(
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": (
                    f"Projekt: {project_id}\n"
                    f"Spørgsmål: {question}"
                ),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
        max_tokens=1500,
    )

    choice = response.choices[0]

    if choice.finish_reason != "stop":
        raise ValueError(
            "Mistral afsluttede ikke dataplanen korrekt: "
            f"{choice.finish_reason}"
        )

    content = choice.message.content

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Mistral returnerede en tom dataplan.")

    try:
        data = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError(
            "Mistral returnerede ugyldigt JSON."
        ) from error

    return QueryPlan.from_model(
        data,
        project_id=project_id,
    )
