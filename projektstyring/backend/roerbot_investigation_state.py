
"""Undersøgelsestilstand for Rørbots autonome C5-agent.

Holder styr på kandidater, undersøgelser og beslutninger.

Ingen C5-adgang, AI-kald eller databaseændringer.
Ingen faste C5-tabeller eller forretningsregler.
"""

from __future__ import annotations

from typing import Any


def classify_action(
    tool: str,
    result: Any,
    success: bool,
) -> dict[str, Any]:
    """Klassificer evidens uden at fortolke forretningsbetydning."""

    if not success:
        return {
            "category": "failed_action",
            "new_source_evidence": False,
            "business_meaning_proven": False,
            "scope": "Handlingen mislykkedes.",
        }

    if (
        isinstance(result, dict)
        and result.get("cache_hit") is True
    ):
        return {
            "category": "reused_result",
            "new_source_evidence": False,
            "business_meaning_proven": False,
            "scope": "Tidligere resultat, ikke en ny observation.",
        }

    classifications = {
        "query_c5": (
            "database_query",
            True,
            "Resultatet af den konkret udfoerte SQL.",
        ),
        "read_project_rows": (
            "database_observation",
            True,
            "Faktisk returnerede registreringer.",
        ),
        "inspect_column_values": (
            "database_observation",
            True,
            "Observerede feltvaerdier.",
        ),
        "profile_categorical_columns": (
            "database_observation",
            True,
            "Observerede fordelinger og kandidatfelter.",
        ),
        "describe_table": (
            "schema_metadata",
            True,
            "Tekniske feltoplysninger.",
        ),
        "discover_tables": (
            "schema_metadata",
            True,
            "Observerede tabelnavne.",
        ),
        "discover_columns": (
            "schema_metadata",
            True,
            "Observerede kolonnenavne.",
        ),
        "discover_project_tables": (
            "database_discovery",
            True,
            "Resultat af datakildeopdagelse.",
        ),
        "join_project_rows": (
            "derived_relationship",
            False,
            "Teknisk sammenkobling af registreringer.",
        ),
        "verify_knowledge_relationship": (
            "relationship_check",
            False,
            "Kontrolresultat med begraenset gyldighedsomfang.",
        ),
        "investigate_field_distribution": (
            "compound_investigation",
            False,
            "Sammensat undersoegelse. Vurder hver kilde separat.",
        ),
        "search_knowledge": (
            "knowledge_retrieval",
            False,
            "Genfundet viden. Oprindelig status og kilde bevares.",
        ),
        "recall_knowledge": (
            "knowledge_retrieval",
            False,
            "Genfundet viden. Hypoteser er ikke nye beviser.",
        ),
        "remember_knowledge": (
            "knowledge_mutation",
            False,
            "Lagring af viden, ikke verificering.",
        ),
        "deprecate_knowledge": (
            "knowledge_mutation",
            False,
            "Forkastelse af viden, ikke verificering.",
        ),
        "request_clarification": (
            "clarification_request",
            False,
            "Anmodning om yderligere oplysninger.",
        ),
    }

    category, new_source_evidence, scope = (
        classifications.get(
            tool,
            (
                "unclassified_result",
                False,
                "Resultatet kraever saerskilt kildevurdering.",
            ),
        )
    )

    return {
        "category": category,
        "new_source_evidence": new_source_evidence,
        "business_meaning_proven": False,
        "scope": scope,
    }


class InvestigationState:
    """Tilstand for én afgrænset undersøgelse."""

    def __init__(self, question: str, project_id: str):
        self.question = question
        self.project_id = project_id
        self.profiles: dict[str, dict[str, Any]] = {}
        self.inspected: set[tuple[str, str]] = set()
        self.decisions: list[dict[str, Any]] = []
        self.initial_plan: dict[str, Any] | None = None
        self.requirements: list[dict[str, Any]] = []
        self.actions: list[dict[str, Any]] = []
        self.plan_revisions: list[dict[str, Any]] = []

    def set_initial_plan(
        self,
        plan: dict[str, Any],
    ) -> None:
        """Registrer undersoegelsens oprindelige informationsbehov."""

        from copy import deepcopy

        if self.initial_plan is not None:
            raise ValueError("Dataplanen er allerede registreret.")

        if not isinstance(plan, dict):
            raise ValueError("Dataplanen skal vaere et objekt.")

        if plan.get("project_id") != self.project_id:
            raise ValueError("Dataplanen vedroerer et andet projekt.")

        requirements = []

        for field, kind in (
            ("needed_concepts", "information"),
            ("verification_requirements", "verification"),
        ):
            values = plan.get(field, [])

            if not isinstance(values, list):
                raise ValueError("Ugyldige informationskrav.")

            for value in values:
                if not isinstance(value, str) or not value.strip():
                    raise ValueError("Tomt informationskrav.")

                requirements.append({
                    "requirement_id": len(requirements) + 1,
                    "kind": kind,
                    "description": value.strip(),
                    "status": "unresolved",
                    "evidence_ids": [],
                    "reason": "Endnu ikke undersoegt.",
                })

        self.initial_plan = deepcopy(plan)
        self.requirements = requirements

    def record_action(
        self,
        *,
        round_no: int,
        tool: str,
        arguments: dict[str, Any],
        result: Any,
        success: bool,
    ) -> dict[str, Any]:
        """Registrer faktisk udfoert handling og resultat."""

        from copy import deepcopy

        if type(round_no) is not int or round_no < 0:
            raise ValueError("Ugyldigt rundenummer.")

        if not isinstance(tool, str) or not tool.strip():
            raise ValueError("Vaerktoejsnavn mangler.")

        if not isinstance(arguments, dict):
            raise ValueError("Argumenter skal vaere et objekt.")

        if type(success) is not bool:
            raise ValueError("Success skal vaere boolesk.")

        action = {
            "action_id": len(self.actions) + 1,
            "round": round_no,
            "tool": tool,
            "arguments": deepcopy(arguments),
            "result": deepcopy(result),
            "success": success,
            "evidence_classification": classify_action(
                tool,
                result,
                success,
            ),
        }

        self.actions.append(action)

        return deepcopy(action)

    def record_plan_revision(
        self,
        revision: dict[str, Any],
    ) -> None:
        """Registrer en arbejdsplan med sporbar evidens."""

        from copy import deepcopy

        if not isinstance(revision, dict):
            raise ValueError("Planrevisionen skal vaere et objekt.")

        required = {
            "findings",
            "rejected_hypotheses",
            "unresolved",
            "next_steps",
            "evidence_ids",
            "reason",
            "requirement_assessments",
            "completion_decision",
        }

        if set(revision) != required:
            raise ValueError("Ugyldige felter i planrevision.")

        for field in (
            "findings",
            "rejected_hypotheses",
            "unresolved",
            "next_steps",
        ):
            values = revision[field]

            if not isinstance(values, list):
                raise ValueError(f"{field} skal vaere en liste.")

            if any(
                not isinstance(value, str) or not value.strip()
                for value in values
            ):
                raise ValueError(f"Ugyldig tekst i {field}.")

        evidence_ids = revision["evidence_ids"]

        if not isinstance(evidence_ids, list):
            raise ValueError("Evidensreferencer skal vaere en liste.")

        valid_ids = {
            action["action_id"]
            for action in self.actions
        }

        if any(
            type(value) is not int or value not in valid_ids
            for value in evidence_ids
        ):
            raise ValueError("Ukendt evidensreference.")

        if (
            revision["findings"]
            or revision["rejected_hypotheses"]
        ) and not evidence_ids:
            raise ValueError("Konklusioner kraever evidensreferencer.")

        if (
            not isinstance(revision["reason"], str)
            or not revision["reason"].strip()
        ):
            raise ValueError("Planrevisionen kraever en begrundelse.")

        assessments = revision["requirement_assessments"]

        if not isinstance(assessments, list):
            raise ValueError("Kravvurderinger skal vaere en liste.")

        expected_ids = {
            item["requirement_id"]
            for item in self.requirements
        }

        assessed_ids = set()
        updated = []

        actions_by_id = {
            action["action_id"]: action
            for action in self.actions
        }

        requirements_by_id = {
            item["requirement_id"]: item
            for item in self.requirements
        }

        for item in assessments:
            if not isinstance(item, dict) or set(item) != {
                "requirement_id",
                "status",
                "evidence_ids",
                "reason",
            }:
                raise ValueError("Ugyldig kravvurdering.")

            requirement_id = item["requirement_id"]

            if (
                type(requirement_id) is not int
                or requirement_id not in expected_ids
                or requirement_id in assessed_ids
            ):
                raise ValueError("Ugyldig eller gentaget krav-ID.")

            assessed_ids.add(requirement_id)

            if item["status"] not in {
                "supported",
                "partial",
                "unresolved",
            }:
                raise ValueError("Ukendt kravstatus.")

            refs = item["evidence_ids"]

            if not isinstance(refs, list) or any(
                type(ref) is not int or ref not in valid_ids
                for ref in refs
            ):
                raise ValueError("Ugyldig evidens for krav.")

            if item["status"] in {"supported", "partial"}:
                if not refs:
                    raise ValueError("Kravstatus kraever evidens.")

                if not all(
                    actions_by_id[ref]["success"]
                    for ref in refs
                ):
                    raise ValueError(
                        "Fejlede handlinger kan ikke underbygge krav."
                    )

                excluded_categories = {
                    "knowledge_mutation",
                    "reused_result",
                    "failed_action",
                    "clarification_request",
                }

                if not any(
                    actions_by_id[ref].get(
                        "evidence_classification", {}
                    ).get("category") not in excluded_categories
                    for ref in refs
                ):
                    raise ValueError(
                        "Kravet mangler brugbar kildeevidens."
                    )

            if (
                not isinstance(item["reason"], str)
                or not item["reason"].strip()
            ):
                raise ValueError("Kravet mangler en begrundelse.")

            updated.append({
                **requirements_by_id[requirement_id],
                **deepcopy(item),
            })

        if assessed_ids != expected_ids:
            raise ValueError(
                "Alle oprindelige krav skal vurderes."
            )

        decision = revision["completion_decision"]

        if decision not in {
            "continue",
            "answer_resolved",
            "answer_limited",
        }:
            raise ValueError("Ukendt afslutningsbeslutning.")

        all_supported = bool(updated) and all(
            item["status"] == "supported"
            for item in updated
        )

        if decision == "answer_resolved" and (
            not all_supported or revision["unresolved"]
        ):
            raise ValueError(
                "Undersoegelsen har fortsat uafklarede krav."
            )

        if decision == "continue" and not revision["next_steps"]:
            raise ValueError(
                "Fortsat undersoegelse kraever konkrete naeste skridt."
            )

        self.requirements = sorted(
            updated,
            key=lambda item: item["requirement_id"],
        )

        self.plan_revisions.append({
            **deepcopy(revision),
            "revision_no": len(self.plan_revisions) + 1,
            "after_action": len(self.actions),
        })

    def progress_summary(self) -> dict[str, Any]:
        """Aktuel undersoegelsestilstand uden permanente dataaendringer."""

        from copy import deepcopy

        return {
            "question": self.question,
            "project_id": self.project_id,
            "initial_plan": deepcopy(self.initial_plan),
            "requirements": deepcopy(self.requirements),
            "action_count": len(self.actions),
            "successful_actions": sum(
                action["success"]
                for action in self.actions
            ),
            "failed_actions": sum(
                not action["success"]
                for action in self.actions
            ),
            "latest_revision": (
                deepcopy(self.plan_revisions[-1])
                if self.plan_revisions
                else None
            ),
            "actions": deepcopy(self.actions),
        }

    def record_profile(self, result: dict[str, Any]) -> None:
        """Registrér faktisk observerede kandidatfelter."""

        if result.get("project_id") != self.project_id:
            raise ValueError("Profilen vedrører et andet projekt.")

        table = result.get("table")

        if not isinstance(table, str) or not table:
            raise ValueError("Profilen mangler tabelnavn.")

        candidates = result.get("candidates")

        if not isinstance(candidates, list):
            raise ValueError("Profilen mangler kandidater.")

        self.profiles[table] = {
            item["column"]: {
                "distinct_values": item["distinct_values"],
                "distribution": item["distribution"],
            }
            for item in candidates
        }

    def record_inspection(self, table: str, column: str) -> None:
        """Registrér, at et felt er undersøgt."""

        self.inspected.add((table, column))

    def candidates(self) -> list[dict[str, Any]]:
        """Vis de kandidater, der faktisk blev fundet."""

        result = []

        for table, columns in self.profiles.items():
            for column, details in columns.items():
                result.append({
                    "table": table,
                    "column": column,
                    "distinct_values": details["distinct_values"],
                    "distribution": details["distribution"],
                    "inspected": (table, column) in self.inspected,
                })

        return result

    def choose_candidate(
        self,
        *,
        table: str,
        column: str,
        reasoning: str,
        uncertainty: str,
    ) -> dict[str, Any]:
        """Registrér et begrundet valg, ikke en verificering."""

        if table not in self.profiles:
            raise ValueError("Tabellen er ikke profileret.")

        if column not in self.profiles[table]:
            raise ValueError(
                "Feltet findes ikke blandt de observerede kandidater."
            )

        if not isinstance(reasoning, str) or not reasoning.strip():
            raise ValueError("Valget kræver en begrundelse.")

        if not isinstance(uncertainty, str) or not uncertainty.strip():
            raise ValueError("Usikkerheden skal beskrives.")

        decision = {
            "table": table,
            "column": column,
            "reasoning": reasoning.strip(),
            "uncertainty": uncertainty.strip(),
            "status": "candidate_selected",
            "business_meaning_verified": False,
            "distribution": self.profiles[table][column][
                "distribution"
            ],
        }

        self.decisions.append(decision)

        return decision

    def summary(self) -> dict[str, Any]:
        """Oversigt til agentens næste beslutning."""

        return {
            "question": self.question,
            "project_id": self.project_id,
            "profiled_tables": list(self.profiles),
            "candidate_count": sum(
                len(columns)
                for columns in self.profiles.values()
            ),
            "inspected_fields": len(self.inspected),
            "decisions": self.decisions,
            "unresolved": not bool(self.decisions),
        }
