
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
def execute_query_template(template: dict) -> dict:
    """Validér og udfør en AI-genereret forespørgselsskabelon.

    Ingen AI-kald, ingen dynamisk kodeeksekvering,
    ingen ændringer i C5 eller KnowledgeCatalog.
    """

    import re

    from decimal import Decimal, InvalidOperation

    from projektstyring.backend.roerbot_knowledge_search import (
        build_knowledge_index,
    )

    from projektstyring.backend.roerbot_c5_project_reader import (
        read_project_data,
    )

    if not isinstance(template, dict):
        raise ValueError("Ugyldig forespørgselsskabelon.")

    expected_keys = {
        "table",
        "fields",
        "where",
        "output",
        "assumptions",
        "unresolved",
        "project_id",
        "question",
    }

    if set(template) != expected_keys:
        raise ValueError("Ugyldige skabelonfelter.")

    project_id = template["project_id"]
    table = template["table"]
    fields = template["fields"]
    output = template["output"]

    def valid_identifier(value):

        return (
            isinstance(value, str)
            and re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_]*",
                value,
            ) is not None
        )

    if not valid_identifier(table):
        raise ValueError("Ugyldigt tabelnavn.")

    if not isinstance(project_id, str) or not re.fullmatch(
        r"V[0-9A-Za-z_-]{1,30}",
        project_id,
        re.IGNORECASE,
    ):
        raise ValueError("Ugyldigt projektnummer.")

    if not isinstance(template["question"], str):
        raise ValueError("Spørgsmålet mangler.")

    for name in ("assumptions", "unresolved"):

        values = template[name]

        if not isinstance(values, list) or any(
            not isinstance(value, str)
            for value in values
        ):
            raise ValueError("Ugyldigt felt: " + name)

    if not isinstance(fields, dict) or not 1 <= len(fields) <= 20:
        raise ValueError("Ugyldige feltbindinger.")

    for alias, column in fields.items():

        if (
            not isinstance(alias, str)
            or not alias.isidentifier()
            or len(alias) > 100
            or alias == "row_id"
        ):
            raise ValueError("Ugyldigt fakta-id.")

        if not valid_identifier(column):
            raise ValueError("Ugyldigt kolonnenavn.")

    # Kontrollér feltbindingerne mod eksisterende
    # dokumenterede metadata i KnowledgeCatalog.

    index = build_knowledge_index()
    available = {}

    for entry in index["entries"].values():

        if (
            entry["source_assessment"]["classification"]
            != "documented_field_metadata"
        ):
            continue

        definition = entry["definition"]

        source_table = definition.get("table")
        source_field = definition.get("field")
        data_type = definition.get("data_type")

        if source_table == table and source_field:

            available[source_field] = data_type

    if not available:
        raise ValueError(
            "Tabellen findes ikke i det dokumenterede indeks."
        )

    # Teknisk rækkeidentifikator, som allerede
    # håndteres af den eksisterende C5-reader.
    available.setdefault("ROWNUMBER", "INT")

    field_types = {}

    for alias, column in fields.items():

        if column not in available:
            raise ValueError(
                "Ukendt feltbinding: "
                + table + "." + column
            )

        field_types[alias] = available[column]

    numeric_types = {"REAL", "INT", "ENUM"}

    def decimal_value(value):

        if isinstance(value, bool):
            raise ValueError("Bool er ikke en talværdi.")

        try:
            number = Decimal(str(value).strip())

        except (InvalidOperation, ValueError):
            raise ValueError(
                "Ugyldig numerisk værdi: " + str(value)
            )

        if not number.is_finite():
            raise ValueError("Ikke-endelig talværdi.")

        return number

    # Validér hele udtrykstræet, inden C5 læses.

    node_count = 0

    def compile_expression(node, depth=0):

        nonlocal node_count

        node_count += 1

        if depth > 12 or node_count > 200:
            raise ValueError(
                "Forespørgslens udtryk er for komplekst."
            )

        if not isinstance(node, dict):
            raise ValueError("Ugyldigt udtryk.")

        if set(node) == {"field"}:

            alias = node["field"]

            if not isinstance(alias, str) or alias not in fields:
                raise ValueError("Ukendt fakta-id.")

            kind = (
                "number"
                if field_types[alias] in numeric_types
                else "text"
            )

            return kind, lambda row: row[alias]

        if set(node) == {"literal"}:

            value = node["literal"]

            if isinstance(value, bool):
                raise ValueError("Bool literal understøttes ikke.")

            if isinstance(value, (int, float)):

                number = decimal_value(value)

                return "number", lambda row: number

            if isinstance(value, str):

                text_value = value.strip()

                return "text", lambda row: text_value

            raise ValueError("Ugyldig literal.")

        op = node.get("op")
        args = node.get("args")

        if not isinstance(args, list):
            raise ValueError("Operationens argumenter mangler.")

        allowed_keys = {"op", "args"}

        if op == "missing":
            allowed_keys.add("zero_is_missing")

        if set(node) != allowed_keys:
            raise ValueError("Ugyldige operationsfelter.")

        compiled = [
            compile_expression(arg, depth + 1)
            for arg in args
        ]

        kinds = [item[0] for item in compiled]
        functions = [item[1] for item in compiled]

        if op in ("all", "any"):

            if any(kind != "bool" for kind in kinds):
                raise ValueError(
                    "Logiske operationer kræver betingelser."
                )

            if op == "all":

                return "bool", lambda row: all(
                    function(row)
                    for function in functions
                )

            if not functions:
                raise ValueError("Tom any-operation.")

            return "bool", lambda row: any(
                function(row)
                for function in functions
            )

        if op == "not":

            if kinds != ["bool"]:
                raise ValueError(
                    "not kræver én logisk betingelse."
                )

            function = functions[0]

            return "bool", lambda row: not function(row)

        if op == "missing":

            if len(functions) != 1:
                raise ValueError(
                    "missing kræver ét argument."
                )

            zero_is_missing = node["zero_is_missing"]

            if not isinstance(zero_is_missing, bool):
                raise ValueError(
                    "zero_is_missing skal være bool."
                )

            if kinds[0] == "bool":
                raise ValueError(
                    "missing kræver en dataværdi."
                )

            if zero_is_missing and kinds[0] != "number":
                raise ValueError(
                    "Numerisk nulregel kræver et talfelt."
                )

            function = functions[0]

            def missing(row):

                value = function(row)

                return (
                    value is None
                    or value == ""
                    or (
                        zero_is_missing
                        and isinstance(value, Decimal)
                        and value == 0
                    )
                )

            return "bool", missing

        if op in ("eq", "gt", "subtract"):

            if len(functions) != 2:
                raise ValueError(
                    op + " kræver to argumenter."
                )

            if kinds[0] != kinds[1]:
                raise ValueError(
                    "Inkompatible datatyper."
                )

            if op == "eq" and kinds[0] == "bool":
                raise ValueError(
                    "eq kræver dataværdier."
                )

            if op in ("gt", "subtract") and kinds != [
                "number",
                "number",
            ]:
                raise ValueError(
                    op + " kræver numeriske argumenter."
                )

            left, right = functions

            def binary(row):

                a = left(row)
                b = right(row)

                if a is None or b is None:

                    if op == "subtract":
                        return None

                    return False

                if op == "eq":
                    return a == b

                if op == "gt":
                    return a > b

                return a - b

            return (
                "number" if op == "subtract" else "bool",
                binary,
            )

        if op == "abs":

            if kinds != ["number"]:
                raise ValueError(
                    "abs kræver ét numerisk argument."
                )

            function = functions[0]

            def absolute(row):

                value = function(row)

                if value is None:
                    return None

                return abs(value)

            return "number", absolute

        raise ValueError(
            "Ikke-understøttet operation: " + str(op)
        )

    expression_type, predicate = compile_expression(
        template["where"]
    )

    if expression_type != "bool":
        raise ValueError(
            "Filterudtrykket skal være en betingelse."
        )

    # Validér resultatets struktur.

    if not isinstance(output, dict) or set(output) != {
        "mode",
        "fields",
    }:
        raise ValueError("Ugyldig resultatdefinition.")

    mode = output["mode"]
    output_fields = output["fields"]

    if mode not in ("rows", "distinct_values"):
        raise ValueError("Ukendt resultattype.")

    if not isinstance(output_fields, list) or not output_fields:
        raise ValueError("Resultatfelter mangler.")

    if any(
        not isinstance(alias, str) or alias not in fields
        for alias in output_fields
    ):
        raise ValueError("Ukendt resultatfelt.")

    if mode == "distinct_values":

        output_types = {
            "number"
            if field_types[alias] in numeric_types
            else "text"
            for alias in output_fields
        }

        if len(output_types) != 1:
            raise ValueError(
                "Unikke værdier kræver kompatible datatyper."
            )

    # Hele skabelonen er nu teknisk valideret.
    # Hent projektdata gennem eksisterende C5-reader.

    columns = list(dict.fromkeys(fields.values()))

    rows = []
    offset = 0
    expected_total = None

    while True:

        page = read_project_data(
            table=table,
            project_id=project_id,
            columns=columns,
            limit=100,
            offset=offset,
        )

        total = page["total_rows"]

        if expected_total is None:
            expected_total = total

        elif total != expected_total:
            raise ValueError(
                "Rækkeantallet ændrede sig under læsning."
            )

        if total > 500:
            raise ValueError(
                "Forespørgslen overstiger 500 rækker."
            )

        batch = page["rows"]

        rows.extend(batch)

        if not page["has_more"]:
            break

        if not batch:
            raise ValueError(
                "Dataindhentningen kunne ikke fortsættes."
            )

        offset += len(batch)

    if len(rows) != expected_total:
        raise ValueError("Ufuldstændig dataindhentning.")

    row_ids = [row["ROWNUMBER"] for row in rows]

    if len(set(row_ids)) != len(row_ids):
        raise ValueError(
            "Dublerede tekniske rækkeidentifikatorer."
        )

    # Normalisér værdier efter dokumenteret datatype.
    # Numerisk udseende brøndnumre forbliver tekst.

    def normalize(value, alias):

        if value is None:
            return None

        text = str(value).strip()

        if not text:
            return None

        if field_types[alias] in numeric_types:
            return decimal_value(value)

        return text

    def serialize(value):

        if isinstance(value, Decimal):
            return format(value, "f")

        return value

    matched_rows = []

    for raw_row in rows:

        logical_row = {}

        for alias, column in fields.items():

            if column not in raw_row:
                raise ValueError(
                    "Kolonne mangler i C5-resultatet."
                )

            logical_row[alias] = normalize(
                raw_row[column],
                alias,
            )

        if predicate(logical_row):

            matched_rows.append({
                "row_id": raw_row["ROWNUMBER"],
                "values": logical_row,
            })

    if mode == "rows":

        result = [
            {
                "row_id": str(row["row_id"]),
                **{
                    alias: serialize(row["values"][alias])
                    for alias in output_fields
                },
            }
            for row in matched_rows
        ]

    else:

        seen = set()
        result = []

        for row in matched_rows:

            for alias in output_fields:

                value = row["values"][alias]

                if value is None or value == "":
                    continue

                if value not in seen:

                    seen.add(value)

                    result.append(serialize(value))

    return {
        "source": "c5",
        "project_id": project_id,
        "table": table,
        "question": template["question"],
        "scanned_rows": len(rows),
        "matched_rows": len(matched_rows),
        "result_count": len(result),
        "output_mode": mode,
        "result": result,
        "assumptions": template["assumptions"],
        "unresolved": template["unresolved"],
        "technical_validation_passed": True,
        "business_meaning_verified": False,
        "consistent_snapshot_verified": False,
    }

def compare_candidate_fields(
    *,
    project_id: str,
    table: str,
    fields: list[str],
) -> dict:
    """Sammenlign alternative feltbindinger i et projekt.

    Resultatet beskriver observerede sammenhænge.
    Det beviser ikke felternes faglige betydning.
    """

    from collections import Counter
    from decimal import Decimal, InvalidOperation
    from itertools import combinations

    from projektstyring.backend.roerbot_c5_project_reader import (
        read_project_data,
    )

    def normalize(value):

        if value is None:
            return None

        text = str(value).strip()

        if not text:
            return None

        try:
            number = Decimal(text)

            if number.is_finite():
                return number

        except InvalidOperation:
            pass

        return text

    def is_zero(value):

        return (
            isinstance(value, Decimal)
            and value == 0
        )

    columns = list(dict.fromkeys(fields))

    if not 2 <= len(columns) <= 20:
        raise ValueError(
            "Sammenligning kræver mellem 2 og 20 felter."
        )

    rows = []
    offset = 0
    expected_total = None

    while True:

        result = read_project_data(
            table=table,
            project_id=project_id,
            columns=columns,
            limit=100,
            offset=offset,
        )

        total = result["total_rows"]

        if expected_total is None:
            expected_total = total

        elif total != expected_total:
            raise ValueError(
                "Antallet af registreringer ændrede sig "
                "under dataindhentningen."
            )

        if total > 500:
            raise ValueError(
                "Undersøgelsen overstiger 500 registreringer."
            )

        batch = result["rows"]

        for row in batch:

            if any(field not in row for field in columns):
                raise ValueError(
                    "Et ønsket felt mangler i resultatet."
                )

        rows.extend(batch)

        if not result["has_more"]:
            break

        if not batch:
            raise ValueError(
                "Dataindhentningen kunne ikke fortsættes."
            )

        offset += len(batch)

    if len(rows) != expected_total:
        raise ValueError(
            "Det hentede rækkeantal matcher ikke totalen."
        )

    row_ids = [row["ROWNUMBER"] for row in rows]

    if len(set(row_ids)) != len(row_ids):
        raise ValueError(
            "Dublerede tekniske rækkeidentifikatorer."
        )

    profiles = {}

    for field in columns:

        values = [
            normalize(row[field])
            for row in rows
        ]

        populated = [
            value
            for value in values
            if value is not None
        ]

        frequencies = Counter(populated)

        profiles[field] = {
            "row_count": len(values),
            "null_or_blank_count": sum(
                value is None
                for value in values
            ),
            "zero_count": sum(
                is_zero(value)
                for value in values
            ),
            "distinct_values": len(frequencies),
            "common_values": [
                {
                    "value": str(value),
                    "count": count,
                }
                for value, count
                in frequencies.most_common(5)
            ],
        }

    comparisons = []

    for left, right in combinations(columns, 2):

        counts = {
            "equal": 0,
            "different": 0,
            "both_blank": 0,
            "left_blank_only": 0,
            "right_blank_only": 0,
            "both_zero": 0,
            "left_zero_only": 0,
            "right_zero_only": 0,
        }

        examples = []

        for row in rows:

            a = normalize(row[left])
            b = normalize(row[right])

            if a is None and b is None:

                counts["both_blank"] += 1

            elif a is None:

                counts["left_blank_only"] += 1

            elif b is None:

                counts["right_blank_only"] += 1

            else:

                if a == b:
                    counts["equal"] += 1
                else:
                    counts["different"] += 1

                if is_zero(a) and is_zero(b):
                    counts["both_zero"] += 1

                elif is_zero(a):
                    counts["left_zero_only"] += 1

                elif is_zero(b):
                    counts["right_zero_only"] += 1

            if a != b and len(examples) < 5:

                examples.append({
                    "row_id": str(row["ROWNUMBER"]),
                    "left_value": (
                        None if a is None else str(a)
                    ),
                    "right_value": (
                        None if b is None else str(b)
                    ),
                })

        comparisons.append({
            "left_field": left,
            "right_field": right,
            "counts": counts,
            "difference_examples": examples,
        })

    return {
        "source": "c5",
        "project_id": project_id,
        "table": table,
        "row_count": len(rows),
        "profiles": profiles,
        "comparisons": comparisons,
        "semantic_meaning_verified": False,
        "consistent_snapshot_verified": False,
        "observation_scope": "single_project",
    }