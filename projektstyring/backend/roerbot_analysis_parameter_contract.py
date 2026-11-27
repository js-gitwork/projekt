"""Parameterkontrakter for Rørbots generelle analysemetoder.

Ansvar:
    Definere tilladte analyseparametre.
    Kontrollere datatyper, grænser og tilladte værdier.
    Normalisere parametre til deterministiske JSON-data.
    Beregne fingeraftryk af kontrakter og parameterværdier.

Sikkerhed:
    Parametre behandles udelukkende som data.
    Ingen tekstudskiftning i analyseprogrammer.
    Ingen automatisk fortolkning af manglende værdier.
    Ingen implicit konvertering mellem måleenheder.

Afgrænsning:
    Ingen faglige beregningsregler.
    Ingen adgang til C5, PostgreSQL eller AI.
    Ingen eksekvering af analyseprogrammer.
"""

from __future__ import annotations

import hashlib
import json
import re

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any


PARAMETER_CONTRACT_VERSION = 1

MAX_PARAMETERS = 32
MAX_TEXT_LENGTH = 2000
MAX_DECIMAL_LENGTH = 256
MAX_DECIMAL_EXPONENT = 256
MAX_ALLOWED_VALUES = 100
MAX_PARAMETER_BYTES = 64 * 1024

ALLOWED_TYPES = frozenset({
    "decimal",
    "integer",
    "string",
    "boolean",
    "date",
})

ORDERED_TYPES = frozenset({
    "decimal",
    "integer",
    "date",
})

PARAMETER_NAME = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]{0,63}"
)


class AnalysisParameterContractError(ValueError):
    """Parameterkontrakten eller parameterværdierne er ugyldige."""


# ============================================================
# DETERMINISTISK SERIALISERING
# ============================================================

def _canonical_json(value: Any) -> bytes:
    """Serialisér kontrakter og værdier deterministisk."""

    try:

        serialized = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")

    except (
        TypeError,
        ValueError,
        RecursionError,
    ) as error:

        raise AnalysisParameterContractError(
            "Parametre skal være gyldige JSON-data."
        ) from error

    if len(serialized) > MAX_PARAMETER_BYTES:

        raise AnalysisParameterContractError(
            "Parametergrundlaget er for stort."
        )

    return serialized


def _fingerprint(value: Any) -> str:

    return hashlib.sha256(
        _canonical_json(value)
    ).hexdigest()


# ============================================================
# NORMALISERING AF ENKELTE VÆRDIER
# ============================================================

def _normalize_decimal(value: Any) -> str:
    """Bevar decimalpræcision uden implicit afrunding."""

    if type(value) not in (str, int):

        raise AnalysisParameterContractError(
            "Decimalparametre skal være tekst eller heltal."
        )

    try:

        text = str(value)

    except ValueError as error:

        raise AnalysisParameterContractError(
            "Decimalværdien er for stor."
        ) from error

    if (
        not text
        or len(text) > MAX_DECIMAL_LENGTH
        or not re.fullmatch(
            r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
            r"(?:[eE][+-]?[0-9]+)?",
            text,
        )
    ):

        raise AnalysisParameterContractError(
            "Ugyldigt decimalformat."
        )

    try:

        number = Decimal(text)

    except InvalidOperation as error:

        raise AnalysisParameterContractError(
            "Ugyldig decimalværdi."
        ) from error

    if not number.is_finite():

        raise AnalysisParameterContractError(
            "Decimalværdien skal være endelig."
        )

    if (
        abs(number.as_tuple().exponent)
        > MAX_DECIMAL_EXPONENT
    ):

        raise AnalysisParameterContractError(
            "Decimalværdien overskrider præcisionsgrænsen."
        )

    if number.is_zero():

        return "0"

    normalized = format(number, "f")

    if "." in normalized:

        normalized = normalized.rstrip("0").rstrip(".")

    if len(normalized) > MAX_DECIMAL_LENGTH:

        raise AnalysisParameterContractError(
            "Decimalværdien er for stor."
        )

    return normalized


def _normalize_value(
    value: Any,
    parameter_type: str,
) -> Any:
    """Normalisér én værdi efter dens deklarerede datatype."""

    if parameter_type == "decimal":

        return _normalize_decimal(value)

    if parameter_type == "integer":

        if type(value) is not int:

            raise AnalysisParameterContractError(
                "Parameteren skal være et heltal."
            )

        if value.bit_length() > 256:

            raise AnalysisParameterContractError(
                "Heltalsparameteren er for stor."
            )

        return value

    if parameter_type == "boolean":

        if type(value) is not bool:

            raise AnalysisParameterContractError(
                "Parameteren skal være true eller false."
            )

        return value

    if parameter_type == "string":

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > MAX_TEXT_LENGTH
        ):

            raise AnalysisParameterContractError(
                "Ugyldig tekstparameter."
            )

        # Tekstidentifikatorer må ikke ændres.
        # Eksempelvis skal 001 og 1 forblive forskellige.

        return value

    if parameter_type == "date":

        if (
            not isinstance(value, str)
            or not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
                value,
            )
        ):

            raise AnalysisParameterContractError(
                "Datoen skal have formatet YYYY-MM-DD."
            )

        try:

            return date.fromisoformat(value).isoformat()

        except ValueError as error:

            raise AnalysisParameterContractError(
                "Ugyldig kalenderdato."
            ) from error

    raise AnalysisParameterContractError(
        "Ukendt parameterdatatype."
    )


# ============================================================
# SAMMENLIGNING OG VÆRDIBEGRÆNSNINGER
# ============================================================

def _ordered_value(
    value: Any,
    parameter_type: str,
) -> Any:

    if parameter_type == "decimal":

        return Decimal(value)

    if parameter_type == "date":

        return date.fromisoformat(value)

    return value


def _check_bounds(
    value: Any,
    definition: dict[str, Any],
) -> None:

    parameter_type = definition["type"]

    minimum = definition["minimum"]
    maximum = definition["maximum"]

    comparable = _ordered_value(
        value,
        parameter_type,
    )

    if (
        minimum is not None
        and comparable < _ordered_value(
            minimum,
            parameter_type,
        )
    ):

        raise AnalysisParameterContractError(
            "Parameteren er mindre end tilladt minimum."
        )

    if (
        maximum is not None
        and comparable > _ordered_value(
            maximum,
            parameter_type,
        )
    ):

        raise AnalysisParameterContractError(
            "Parameteren er større end tilladt maksimum."
        )


# ============================================================
# VALIDERING AF PARAMETERKONTRAKTEN
# ============================================================

def validate_parameter_contract(
    contract: dict[str, Any],
) -> dict[str, Any]:
    """Validér og normalisér en komplet parameterkontrakt."""

    if (
        not isinstance(contract, dict)
        or set(contract) != {
            "version",
            "parameters",
        }
    ):

        raise AnalysisParameterContractError(
            "Ugyldigt parameterkontraktformat."
        )

    if (
        type(contract["version"]) is not int
        or contract["version"]
        != PARAMETER_CONTRACT_VERSION
    ):

        raise AnalysisParameterContractError(
            "Ukendt parameterkontraktversion."
        )

    definitions = contract["parameters"]

    if (
        not isinstance(definitions, list)
        or len(definitions) > MAX_PARAMETERS
    ):

        raise AnalysisParameterContractError(
            "Ugyldigt antal parameterdefinitioner."
        )

    normalized = []

    names = set()

    for item in definitions:

        if (
            not isinstance(item, dict)
            or set(item) != {
                "name",
                "description",
                "type",
                "unit",
                "minimum",
                "maximum",
                "allowed_values",
            }
        ):

            raise AnalysisParameterContractError(
                "Ugyldig parameterdefinition."
            )

        name = item["name"]

        if (
            not isinstance(name, str)
            or not PARAMETER_NAME.fullmatch(name)
            or name in names
        ):

            raise AnalysisParameterContractError(
                "Ugyldigt eller gentaget parameternavn."
            )

        names.add(name)

        description = item["description"]

        if (
            not isinstance(description, str)
            or not description.strip()
            or len(description) > MAX_TEXT_LENGTH
        ):

            raise AnalysisParameterContractError(
                "Parameterbeskrivelsen er ugyldig."
            )

        parameter_type = item["type"]

        if (
            not isinstance(parameter_type, str)
            or parameter_type not in ALLOWED_TYPES
        ):

            raise AnalysisParameterContractError(
                "Ukendt parameterdatatype."
            )

        unit = item["unit"]

        if unit is not None:

            if (
                not isinstance(unit, str)
                or not unit.strip()
                or len(unit) > 100
                or parameter_type not in {
                    "integer",
                    "decimal",
                }
            ):

                raise AnalysisParameterContractError(
                    "Ugyldig parameterenhed."
                )

        minimum = item["minimum"]
        maximum = item["maximum"]

        if (
            minimum is not None
            or maximum is not None
        ):

            if parameter_type not in ORDERED_TYPES:

                raise AnalysisParameterContractError(
                    "Datatypen understøtter ikke grænser."
                )

        if minimum is not None:

            minimum = _normalize_value(
                minimum,
                parameter_type,
            )

        if maximum is not None:

            maximum = _normalize_value(
                maximum,
                parameter_type,
            )

        if (
            minimum is not None
            and maximum is not None
            and _ordered_value(
                minimum,
                parameter_type,
            ) > _ordered_value(
                maximum,
                parameter_type,
            )
        ):

            raise AnalysisParameterContractError(
                "Minimum må ikke overstige maksimum."
            )

        allowed = item["allowed_values"]

        if (
            not isinstance(allowed, list)
            or len(allowed) > MAX_ALLOWED_VALUES
        ):

            raise AnalysisParameterContractError(
                "Ugyldig liste over tilladte værdier."
            )

        normalized_allowed = [
            _normalize_value(
                value,
                parameter_type,
            )
            for value in allowed
        ]

        if len(set(normalized_allowed)) != len(
            normalized_allowed
        ):

            raise AnalysisParameterContractError(
                "Gentagne tilladte parameterværdier."
            )

        definition = {
            "name": name,
            "description": description,
            "type": parameter_type,
            "unit": unit,
            "minimum": minimum,
            "maximum": maximum,
            "allowed_values": sorted(
                normalized_allowed
            ),
        }

        for value in normalized_allowed:

            _check_bounds(
                value,
                definition,
            )

        normalized.append(definition)

    result = {
        "version": PARAMETER_CONTRACT_VERSION,
        "parameters": sorted(
            normalized,
            key=lambda item: item["name"],
        ),
    }

    _canonical_json(result)

    return result


# ============================================================
# VALIDERING AF KONKRETE PARAMETERVÆRDIER
# ============================================================

def normalize_analysis_parameters(
    parameters: dict[str, Any],
    *,
    contract: dict[str, Any],
) -> dict[str, Any]:
    """Kontrollér konkrete værdier inden analyseeksekvering.

    Alle deklarerede parametre skal være til stede.
    Ukendte parametre og null-værdier afvises.
    """

    contract = validate_parameter_contract(
        contract
    )

    if (
        not isinstance(parameters, dict)
        or any(
            not isinstance(key, str)
            for key in parameters
        )
    ):

        raise AnalysisParameterContractError(
            "Parameterværdier skal være et JSON-objekt."
        )

    definitions = {
        item["name"]: item
        for item in contract["parameters"]
    }

    missing = set(definitions) - set(parameters)

    unknown = set(parameters) - set(definitions)

    if missing:

        raise AnalysisParameterContractError(
            "Manglende parametre: "
            + ", ".join(sorted(missing))
        )

    if unknown:

        raise AnalysisParameterContractError(
            "Ukendte parametre: "
            + ", ".join(sorted(unknown))
        )

    normalized = {}

    for name, definition in definitions.items():

        try:

            value = _normalize_value(
                parameters[name],
                definition["type"],
            )

            _check_bounds(
                value,
                definition,
            )

            allowed = definition["allowed_values"]

            if allowed and value not in allowed:

                raise AnalysisParameterContractError(
                    "Parameterværdien er ikke tilladt."
                )

        except AnalysisParameterContractError as error:

            raise AnalysisParameterContractError(
                name + ": " + str(error)
            ) from error

        normalized[name] = value

    _canonical_json(normalized)

    return normalized


# ============================================================
# FINGERAFTRYK OG SPORBARHED
# ============================================================

def parameter_contract_fingerprint(
    contract: dict[str, Any],
) -> str:

    return _fingerprint(
        validate_parameter_contract(contract)
    )


def analysis_parameters_fingerprint(
    parameters: dict[str, Any],
    *,
    contract: dict[str, Any],
) -> str:

    return _fingerprint(
        normalize_analysis_parameters(
            parameters,
            contract=contract,
        )
    )
