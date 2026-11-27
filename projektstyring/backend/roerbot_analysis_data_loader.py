"""Generel dataforsyning til Rørbots analyseprogrammer.

Ansvar:
    Hente aktuelle C5-data ud fra et planlagt datasetskema.
    Kontrollere datakomplethed og normalisere datatyper.
    Begrænse datamængden inden eksekvering.

Ingen faglige beregningsregler.
Ingen AI-kald.
Ingen databaseændringer.
"""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from time import perf_counter
from typing import Any

import hashlib
import json
import re

from projektstyring.backend.roerbot_c5_project_reader import (
    read_project_data,
)


LOADER_VERSION = "1.0-development"

PAGE_SIZE = 100

MAX_DATASETS = 20

MAX_COLUMNS = 20

MAX_TOTAL_ROWS = 10000

MAX_INPUT_BYTES = 16 * 1024 * 1024

IDENTIFIER = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]*"
)

SUPPORTED_TYPES = {
    "string",
    "string_or_null",
    "integer_or_null",
    "decimal_string_or_null",
}


class AnalysisDataError(ValueError):
    """Ugyldigt eller ufuldstændigt analysegrundlag."""


def normalize_analysis_value(
    value: Any,
    expected_type: str,
) -> Any:
    """Normalisér en værdi efter det planlagte skema."""

    if expected_type not in SUPPORTED_TYPES:
        raise AnalysisDataError(
            f"Ikke understøttet datatype: {expected_type}"
        )

    if value is None:

        if expected_type.endswith("_or_null"):
            return None

        raise AnalysisDataError(
            "Obligatorisk værdi mangler."
        )

    if expected_type in (
        "string",
        "string_or_null",
    ):

        if isinstance(value, str):
            return value

        if type(value) is int:
            return str(value)

        raise AnalysisDataError(
            "Værdien kan ikke normaliseres til tekst."
        )

    if expected_type == "integer_or_null":

        if type(value) is int:
            return value

        if isinstance(value, str):

            if re.fullmatch(
                r"[+-]?[0-9]+",
                value.strip(),
            ):
                return int(value)

        raise AnalysisDataError(
            "Ugyldig heltalsværdi."
        )

    if expected_type == "decimal_string_or_null":

        if isinstance(value, bool):
            raise AnalysisDataError(
                "Boolesk værdi er ikke et decimaltal."
            )

        if not isinstance(
            value,
            (str, int, float, Decimal),
        ):
            raise AnalysisDataError(
                "Ugyldig decimaldatatype."
            )

        try:

            number = Decimal(str(value))

        except (InvalidOperation, ValueError) as error:

            raise AnalysisDataError(
                "Ugyldig decimalværdi."
            ) from error

        if not number.is_finite():

            raise AnalysisDataError(
                "Ikke-endelig decimalværdi."
            )

        return str(number)

    raise AnalysisDataError(
        "Datatypen kunne ikke behandles."
    )


def load_analysis_data(
    *,
    project_id: str,
    dataset_schema: dict[str, Any],
    required_fields: dict[str, list[str]],
) -> dict[str, Any]:
    """Hent og kontrollér data til et analyseprogram.

    Returnerer komplette datasæt inden for de fastsatte
    ressourcegrænser. Ufuldstændige datasæt afvises.

    Bemærk:
        Flere SQL-opslag udgør endnu ikke et
        transaktionelt konsistent databasesnapshot.
    """

    started = perf_counter()

    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    if not isinstance(project_id, str):

        raise AnalysisDataError(
            "Ugyldigt projekt."
        )

    project_id = project_id.strip().upper()

    if not project_id:

        raise AnalysisDataError(
            "Projektidentifikator mangler."
        )

    if not isinstance(dataset_schema, dict):

        raise AnalysisDataError(
            "Datasetskema mangler."
        )

    if (
        not isinstance(required_fields, dict)
        or not 1 <= len(required_fields) <= MAX_DATASETS
    ):

        raise AnalysisDataError(
            "Ugyldig datasætdefinition."
        )

    requests = {}

    # Kontrollér hele planen inden første C5-opslag.

    for table, fields in required_fields.items():

        if (
            not isinstance(table, str)
            or not IDENTIFIER.fullmatch(table)
            or table not in dataset_schema
        ):

            raise AnalysisDataError(
                "Ukendt eller ugyldig tabel."
            )

        schema = dataset_schema[table]

        if not isinstance(schema, dict):

            raise AnalysisDataError(
                "Ugyldigt tabelskema."
            )

        if (
            not isinstance(fields, list)
            or not fields
            or len(fields) > MAX_COLUMNS
        ):

            raise AnalysisDataError(
                "Ugyldig feltliste."
            )

        selected = []

        for field in fields:

            if (
                not isinstance(field, str)
                or not IDENTIFIER.fullmatch(field)
                or field not in schema
            ):

                raise AnalysisDataError(
                    "Felt findes ikke i datasetskema."
                )

            if field not in selected:
                selected.append(field)

        if "ROWNUMBER" not in schema:

            raise AnalysisDataError(
                "Teknisk rækkeidentifikation mangler."
            )

        if "ROWNUMBER" not in selected:
            selected.append("ROWNUMBER")

        if len(selected) > MAX_COLUMNS:

            raise AnalysisDataError(
                "For mange kolonner inklusive ROWNUMBER."
            )

        for field in selected:

            specification = schema[field]

            if (
                not isinstance(specification, dict)
                or specification.get("type")
                not in SUPPORTED_TYPES
            ):

                raise AnalysisDataError(
                    f"Ugyldig datatype: {table}.{field}"
                )

        requests[table] = selected

    data = {}

    datasets = {}

    total_rows = 0

    payload_bytes = 0

    total_reads = 0

    for table, selected in requests.items():

        schema = dataset_schema[table]

        rows = []

        seen_row_ids = set()

        offset = 0

        expected_total = None

        page_count = 0

        null_counts = {
            field: 0
            for field in selected
        }

        table_started = perf_counter()

        while True:

            page = read_project_data(
                table=table,
                project_id=project_id,
                columns=selected,
                limit=PAGE_SIZE,
                offset=offset,
            )

            total_reads += 1
            page_count += 1

            if (
                page.get("source") != "c5"
                or page.get("table") != table
                or page.get("project_id") != project_id
                or page.get("offset") != offset
                or page.get("limit") != PAGE_SIZE
            ):

                raise AnalysisDataError(
                    "C5-svaret svarer ikke til forespørgslen."
                )

            reported_total = page.get("total_rows")

            if (
                type(reported_total) is not int
                or reported_total < 0
            ):

                raise AnalysisDataError(
                    "Ugyldigt samlet rækkeantal."
                )

            if expected_total is None:

                expected_total = reported_total

                if (
                    total_rows + expected_total
                    > MAX_TOTAL_ROWS
                ):

                    raise AnalysisDataError(
                        "Analysens rækkegrænse overskrides."
                    )

            elif reported_total != expected_total:

                raise AnalysisDataError(
                    "Rækkeantallet ændrede sig under læsning."
                )

            page_rows = page.get("rows")

            if not isinstance(page_rows, list):

                raise AnalysisDataError(
                    "Ugyldige C5-rækker."
                )

            if page.get("returned_rows") != len(page_rows):

                raise AnalysisDataError(
                    "Rækkeantallet stemmer ikke."
                )

            expected_page_size = min(
                PAGE_SIZE,
                expected_total - offset,
            )

            if len(page_rows) != expected_page_size:

                raise AnalysisDataError(
                    "Ufuldstændig C5-side."
                )

            for raw_row in page_rows:

                if not isinstance(raw_row, dict):

                    raise AnalysisDataError(
                        "Ugyldig C5-række."
                    )

                canonical_row = {}

                for key, value in raw_row.items():

                    if not isinstance(key, str):

                        raise AnalysisDataError(
                            "Ugyldigt kolonnenavn."
                        )

                    canonical_key = key.upper()

                    if canonical_key in canonical_row:

                        raise AnalysisDataError(
                            "Dubleret kolonnenavn."
                        )

                    canonical_row[canonical_key] = value

                normalized_row = {}

                for field in selected:

                    if field not in canonical_row:

                        raise AnalysisDataError(
                            f"Kolonne mangler: {table}.{field}"
                        )

                    try:

                        value = normalize_analysis_value(
                            canonical_row[field],
                            schema[field]["type"],
                        )

                    except AnalysisDataError as error:

                        raise AnalysisDataError(
                            f"Datatypefejl i {table}.{field}: "
                            f"{error}"
                        ) from error

                    normalized_row[field] = value

                    if value is None:

                        null_counts[field] += 1

                row_id = normalized_row["ROWNUMBER"]

                if row_id in seen_row_ids:

                    raise AnalysisDataError(
                        "Dubleret teknisk rækkeidentifikation."
                    )

                seen_row_ids.add(row_id)

                row_bytes = len(
                    json.dumps(
                        normalized_row,
                        ensure_ascii=False,
                        sort_keys=True,
                        allow_nan=False,
                    ).encode("utf-8")
                )

                payload_bytes += row_bytes

                if payload_bytes > MAX_INPUT_BYTES:

                    raise AnalysisDataError(
                        "Analysens datamængde er for stor."
                    )

                rows.append(normalized_row)

            offset += len(page_rows)

            expected_has_more = (
                offset < expected_total
            )

            if page.get("has_more") is not expected_has_more:

                raise AnalysisDataError(
                    "Inkonsistent paginering."
                )

            if not expected_has_more:
                break

        if len(rows) != expected_total:

            raise AnalysisDataError(
                "Datasættet er ufuldstændigt."
            )

        total_rows += len(rows)

        data[table] = rows

        datasets[table] = {
            "source": "c5",
            "fields": selected,
            "row_count": len(rows),
            "expected_rows": expected_total,
            "page_count": page_count,
            "null_counts": null_counts,
            "complete": True,
            "read_seconds": round(
                perf_counter() - table_started,
                6,
            ),
        }

    serialized = json.dumps(
        data,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")

    if len(serialized) > MAX_INPUT_BYTES:

        raise AnalysisDataError(
            "Det samlede datasæt er for stort."
        )

    return {
        "loader_version": LOADER_VERSION,
        "project_id": project_id,
        "source": "c5",
        "data": data,
        "datasets": datasets,
        "dataset_count": len(datasets),
        "total_rows": total_rows,
        "c5_reads": total_reads,
        "data_bytes": len(serialized),
        "data_fingerprint": hashlib.sha256(
            serialized
        ).hexdigest(),
        "read_started_at": started_at,
        "read_completed_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "elapsed_seconds": round(
            perf_counter() - started,
            6,
        ),
        "data_complete": True,
        "consistent_snapshot_verified": False,
        "business_meaning_verified": False,
        "production_security_approved": False,
    }
