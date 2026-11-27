"""Fælles resultatkontrakt for Rørbots analysemetoder.

Ansvar:
    Validere deklarative resultatdefinitioner.
    Kontrollere resultaters struktur og datatyper.
    Normalisere decimalrepræsentation uden afrunding.
    Håndhæve deklareret rækkefølge.
    Beregne stabile fingeraftryk.

Ingen AI-kald.
Ingen databaseadgang.
Ingen faglige beregningsregler.
"""

from __future__ import annotations

import hashlib
import json
import re

from decimal import Decimal, InvalidOperation
from typing import Any


CONTRACT_VERSION = 1

MAX_FIELDS = 100

MAX_RECORDS = 10000

MAX_DECIMAL_LENGTH = 256

MAX_DECIMAL_EXPONENT = 256

FIELD_NAME = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]*"
)

RESULT_KINDS = {
    "scalar",
    "record",
    "records",
    "grouped",
}

VALUE_TYPES = {
    "string",
    "integer",
    "decimal",
    "boolean",
}


class AnalysisResultContractError(ValueError):
    """Resultatet eller resultatkontrakten er ugyldig."""


def _canonical_json(value: Any) -> bytes:

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _validate_text(
    value: Any,
    *,
    maximum: int = 2000,
) -> None:

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > maximum
    ):

        raise AnalysisResultContractError(
            "Ugyldig tekst i resultatkontrakten."
        )


def validate_result_contract(
    contract: dict[str, Any],
) -> dict[str, Any]:
    """Validér og normalisér resultatdefinitionen."""

    if (
        not isinstance(contract, dict)
        or set(contract) != {
            "version",
            "kind",
            "description",
            "fields",
            "identity_fields",
            "group_by",
            "ordering",
        }
    ):

        raise AnalysisResultContractError(
            "Ugyldig resultatkontrakt."
        )

    if (
        type(contract["version"]) is not int
        or contract["version"] != CONTRACT_VERSION
    ):

        raise AnalysisResultContractError(
            "Ukendt kontraktversion."
        )

    kind = contract["kind"]

    if (
        not isinstance(kind, str)
        or kind not in RESULT_KINDS
    ):

        raise AnalysisResultContractError(
            "Ukendt resultattype."
        )

    _validate_text(contract["description"])

    fields = contract["fields"]

    if (
        not isinstance(fields, list)
        or not 1 <= len(fields) <= MAX_FIELDS
    ):

        raise AnalysisResultContractError(
            "Ugyldigt antal resultatfelter."
        )

    if kind == "scalar" and len(fields) != 1:

        raise AnalysisResultContractError(
            "Scalar kræver præcis ét resultatfelt."
        )

    validated_fields = []

    field_names = set()

    for field in fields:

        if (
            not isinstance(field, dict)
            or set(field) != {
                "name",
                "description",
                "type",
                "nullable",
                "unit",
            }
        ):

            raise AnalysisResultContractError(
                "Ugyldig feltdefinition."
            )

        name = field["name"]

        if (
            not isinstance(name, str)
            or len(name) > 100
            or not FIELD_NAME.fullmatch(name)
            or name in field_names
        ):

            raise AnalysisResultContractError(
                "Ugyldigt eller dubleret resultatfelt."
            )

        _validate_text(field["description"])

        value_type = field["type"]

        if (
            not isinstance(value_type, str)
            or value_type not in VALUE_TYPES
        ):

            raise AnalysisResultContractError(
                "Ukendt resultatdatatype."
            )

        if type(field["nullable"]) is not bool:

            raise AnalysisResultContractError(
                "Nullable skal være en boolesk værdi."
            )

        unit = field["unit"]

        if unit is not None:

            _validate_text(
                unit,
                maximum=100,
            )

        field_names.add(name)

        validated_fields.append(dict(field))

    def validate_field_list(name):

        values = contract[name]

        if (
            not isinstance(values, list)
            or len(values) > len(fields)
            or any(
                not isinstance(value, str)
                or value not in field_names
                for value in values
            )
            or len(set(values)) != len(values)
        ):

            raise AnalysisResultContractError(
                f"Ugyldig feltliste: {name}"
            )

        return list(values)

    identity_fields = validate_field_list(
        "identity_fields"
    )

    group_by = validate_field_list(
        "group_by"
    )

    if kind == "scalar" and identity_fields:

        raise AnalysisResultContractError(
            "Scalar kan ikke have identifikationsfelter."
        )

    if kind == "grouped":

        if not group_by:

            raise AnalysisResultContractError(
                "Grupperet resultat kræver grupperingsfelter."
            )

    elif group_by:

        raise AnalysisResultContractError(
            "Grupperingsfelter kræver grouped."
        )

    ordering = contract["ordering"]

    if (
        not isinstance(ordering, dict)
        or set(ordering) != {
            "mode",
            "keys",
        }
    ):

        raise AnalysisResultContractError(
            "Ugyldig sorteringsdefinition."
        )

    mode = ordering["mode"]

    if mode not in (
        "preserve",
        "unordered",
        "sorted",
    ):

        raise AnalysisResultContractError(
            "Ukendt sorteringstilstand."
        )

    keys = ordering["keys"]

    if (
        not isinstance(keys, list)
        or len(keys) > len(fields)
    ):

        raise AnalysisResultContractError(
            "Ugyldige sorteringsnøgler."
        )

    if kind in ("scalar", "record"):

        if mode != "preserve" or keys:

            raise AnalysisResultContractError(
                "Resultattypen understøtter ikke rækkesortering."
            )

    if mode == "sorted" and not keys:

        raise AnalysisResultContractError(
            "Sortering kræver sorteringsnøgler."
        )

    if mode != "sorted" and keys:

        raise AnalysisResultContractError(
            "Sorteringsnøgler kræver sorted."
        )

    seen_keys = set()

    validated_keys = []

    for key in keys:

        if (
            not isinstance(key, dict)
            or set(key) != {
                "field",
                "direction",
            }
        ):

            raise AnalysisResultContractError(
                "Ugyldig sorteringsnøgle."
            )

        name = key["field"]

        if (
            not isinstance(name, str)
            or name not in field_names
            or name in seen_keys
            or key["direction"] not in (
                "asc",
                "desc",
            )
        ):

            raise AnalysisResultContractError(
                "Ugyldigt sorteringsfelt."
            )

        seen_keys.add(name)

        validated_keys.append(dict(key))

    return {
        "version": CONTRACT_VERSION,
        "kind": kind,
        "description": contract["description"],
        "fields": validated_fields,
        "identity_fields": identity_fields,
        "group_by": group_by,
        "ordering": {
            "mode": mode,
            "keys": validated_keys,
        },
    }


def result_contract_fingerprint(
    contract: dict[str, Any],
) -> str:

    validated = validate_result_contract(
        contract
    )

    return hashlib.sha256(
        _canonical_json(validated)
    ).hexdigest()


def normalize_decimal(value: Any) -> str:
    """Normalisér decimaltekst uden præcisionstab."""

    # Flydende kommatal afvises bevidst.
    # Decimalresultater skal leveres som tekst.

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > MAX_DECIMAL_LENGTH
    ):

        raise AnalysisResultContractError(
            "Decimalresultater skal være tekst."
        )

    try:

        number = Decimal(value)

    except InvalidOperation as error:

        raise AnalysisResultContractError(
            "Ugyldig decimalværdi."
        ) from error

    if not number.is_finite():

        raise AnalysisResultContractError(
            "Ikke-endelig decimalværdi."
        )

    if (
        abs(number.as_tuple().exponent)
        > MAX_DECIMAL_EXPONENT
        or abs(number.adjusted())
        > MAX_DECIMAL_EXPONENT
    ):

        raise AnalysisResultContractError(
            "Decimalværdi overskrider ressourcegrænse."
        )

    if number.is_zero():

        return "0"

    # Decimal.normalize() anvendes ikke, da den
    # aktuelle Decimal-kontekst kan afrunde værdier.

    text = format(number, "f")

    if "." in text:

        text = text.rstrip("0").rstrip(".")

    return text


def _normalize_value(
    value: Any,
    specification: dict[str, Any],
) -> Any:

    if value is None:

        if specification["nullable"]:

            return None

        raise AnalysisResultContractError(
            "Obligatorisk resultatværdi mangler."
        )

    value_type = specification["type"]

    if value_type == "string":

        if isinstance(value, str):

            return value

    elif value_type == "integer":

        if type(value) is int:

            return value

    elif value_type == "boolean":

        if type(value) is bool:

            return value

    elif value_type == "decimal":

        return normalize_decimal(value)

    raise AnalysisResultContractError(
        "Resultatets datatype svarer ikke til kontrakten."
    )


def normalize_analysis_result(
    result: Any,
    *,
    contract: dict[str, Any],
) -> Any:
    """Kontrollér og normalisér et analyseresultat."""

    validated = validate_result_contract(
        contract
    )

    kind = validated["kind"]

    fields = {
        field["name"]: field
        for field in validated["fields"]
    }

    def normalize_record(record):

        if (
            not isinstance(record, dict)
            or set(record) != set(fields)
        ):

            raise AnalysisResultContractError(
                "Resultatets felter svarer ikke til kontrakten."
            )

        normalized = {}

        for name, specification in fields.items():

            try:

                normalized[name] = _normalize_value(
                    record[name],
                    specification,
                )

            except AnalysisResultContractError as error:

                raise AnalysisResultContractError(
                    f"Resultatfelt {name}: {error}"
                ) from error

        return normalized

    if kind == "scalar":

        specification = validated["fields"][0]

        return _normalize_value(
            result,
            specification,
        )

    if kind == "record":

        return normalize_record(result)

    if (
        not isinstance(result, list)
        or len(result) > MAX_RECORDS
    ):

        raise AnalysisResultContractError(
            "Resultatet skal være en afgrænset liste."
        )

    records = [
        normalize_record(record)
        for record in result
    ]

    if kind == "grouped":

        seen_groups = set()

        for record in records:

            group = tuple(
                record[name]
                for name in validated["group_by"]
            )

            if group in seen_groups:

                raise AnalysisResultContractError(
                    "Dubleret gruppe i grupperet resultat."
                )

            seen_groups.add(group)

    ordering = validated["ordering"]

    mode = ordering["mode"]

    if mode == "unordered":

        # Rækkefølgen er uden faglig betydning.
        # Dubletter bevares.

        records.sort(
            key=_canonical_json
        )

    elif mode == "sorted":

        for key in reversed(ordering["keys"]):

            name = key["field"]

            specification = fields[name]

            populated = [
                record
                for record in records
                if record[name] is not None
            ]

            missing = [
                record
                for record in records
                if record[name] is None
            ]

            def sort_value(record):

                value = record[name]

                if specification["type"] == "decimal":

                    return Decimal(value)

                return value

            populated.sort(
                key=sort_value,
                reverse=(
                    key["direction"] == "desc"
                ),
            )

            # Null placeres altid sidst.

            records = populated + missing

    return records


def compare_analysis_results(
    actual: Any,
    expected: Any,
    *,
    contract: dict[str, Any],
) -> dict[str, Any]:
    """Sammenlign resultater efter samme kontrakt."""

    normalized_actual = normalize_analysis_result(
        actual,
        contract=contract,
    )

    normalized_expected = normalize_analysis_result(
        expected,
        contract=contract,
    )

    actual_bytes = _canonical_json(
        normalized_actual
    )

    expected_bytes = _canonical_json(
        normalized_expected
    )

    return {
        "equal": actual_bytes == expected_bytes,
        "actual": normalized_actual,
        "expected": normalized_expected,
        "actual_fingerprint": hashlib.sha256(
            actual_bytes
        ).hexdigest(),
        "expected_fingerprint": hashlib.sha256(
            expected_bytes
        ).hexdigest(),
        "contract_fingerprint": (
            result_contract_fingerprint(contract)
        ),
    }
