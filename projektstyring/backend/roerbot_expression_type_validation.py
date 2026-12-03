"""Statisk type- og null-validering af deklarative udtryk.

Ansvar:
    Kontrollere operanders datatyper.
    Identificere potentielt ugyldige null-operationer.
    Udlede null-sikkerhed fra logiske betingelser.
    Kontrollere kompatibilitet med resultatkontrakter.

Arkitektur:
    Genbruger ExpressionEvaluator til strukturvalidering.
    Udfører ingen faglige beregninger.

Afgrænsning:
    Ingen AI-kald.
    Ingen databaseadgang.
    Ingen ændring af udtryk.
    Ingen implicit erstatning af manglende værdier.
    Ingen enhedskonvertering.

Status:
    Udviklingsversion med konservativ typeanalyse.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from projektstyring.backend.roerbot_expression_evaluator import (
    validate_expression,
    ExpressionEvaluationError,
    ARITHMETIC_OPERATORS,
    COMPARISON_OPERATORS,
)


TYPE_VALIDATION_VERSION = "1.1-development"


class ExpressionTypeValidationError(ValueError):
    """Et deklarativt udtryk er ikke statisk typesikkert."""


# ============================================================
# STATISK TYPEREPRÆSENTATION
# ============================================================

@dataclass(frozen=True)
class ExpressionType:

    kind: str
    nullable: bool = False


FIELD_TYPES = {
    "string": ExpressionType("string"),
    "string_or_null": ExpressionType("string", True),
    "integer_or_null": ExpressionType("integer", True),
    "decimal_string_or_null": ExpressionType(
        "decimal_string",
        True,
    ),
}


PARAMETER_TYPES = {
    "decimal": ExpressionType("decimal_string"),
    "integer": ExpressionType("integer"),
    "string": ExpressionType("string"),
    "boolean": ExpressionType("boolean"),
    "date": ExpressionType("string"),
}


NUMERIC_TYPES = frozenset({
    "integer",
    "decimal",
    "decimal_string",
    "numeric_literal",
})


TEXT_TYPES = frozenset({
    "string",
    "decimal_string",
    "numeric_literal",
})


# ============================================================
# TYPEHJÆLPERE
# ============================================================

def _require_type(
    value_type: ExpressionType,
    allowed_types: frozenset[str],
    *,
    location: str,
    expression: dict[str, Any] | None = None,
    operation: str | None = None,
) -> None:

    details = [
        f"Placering: {location}",
        f"Udledt datatype: {value_type.kind}",
        f"Nullable: {value_type.nullable}",
        f"Tilladte typer: {sorted(allowed_types)}",
    ]

    if operation is not None:

        details.append(
            f"Operation: {operation}"
        )

    if expression is not None:

        details.append(
            f"Udtryk: {expression!r}"
        )

    description = "; ".join(details)

    if value_type.nullable:

        raise ExpressionTypeValidationError(
            "UNGUARDED_NULLABLE_VALUE: "
            "Mulig null-værdi uden forudgående "
            "null-kontrol. "
            + description
        )

    if value_type.kind not in allowed_types:

        raise ExpressionTypeValidationError(
            "INCOMPATIBLE_OPERAND_TYPE: "
            "Ugyldig datatype. "
            + description
        )

def _constant_type(value: Any) -> ExpressionType:

    if value is None:

        return ExpressionType("null", True)

    if type(value) is bool:

        return ExpressionType("boolean")

    if type(value) is int:

        return ExpressionType("integer")

    if type(value) is str:

        try:

            number = Decimal(value)

        except (ValueError, ArithmeticError):

            return ExpressionType("string")

        if number.is_finite():

            return ExpressionType("numeric_literal")

        return ExpressionType("string")

    raise ExpressionTypeValidationError(
        "Ikke-understøttet konstanttype."
    )


# ============================================================
# LOGISKE NULL-GARANTIER
# ============================================================

def guaranteed_non_null_fields(
    expression: dict[str, Any],
    *,
    truth: bool,
) -> frozenset[str]:
    """Find felter, der med sikkerhed ikke er null.

    Funktionen udleder kun konservative garantier.
    Den ændrer ikke kontroludtrykket.

    Eksempel:
        not is_null(field)

    Hvis dette udtryk er sandt, er feltet ikke null.
    """

    operator = expression["operator"]

    if operator == "not":

        return guaranteed_non_null_fields(
            expression["operand"],
            truth=not truth,
        )

    if operator == "is_null":

        operand = expression["operand"]

        if (
            not truth
            and operand["operator"] == "field"
        ):

            return frozenset({
                operand["name"]
            })

        return frozenset()

    if operator in ("and", "or"):

        guarantees = [
            guaranteed_non_null_fields(
                operand,
                truth=truth,
            )
            for operand in expression["operands"]
        ]

        if not guarantees:

            return frozenset()

        # Alle deludtryk skal være sande i et sandt AND.
        # Alle deludtryk skal være falske i et falsk OR.

        if (
            operator == "and" and truth
            or operator == "or" and not truth
        ):

            return frozenset().union(
                *guarantees
            )

        # Hvis blot ét deludtryk afgør resultatet,
        # accepteres kun fælles garantier.

        return guarantees[0].intersection(
            *guarantees[1:]
        )

    return frozenset()


# ============================================================
# STATISK ANALYSE AF UDTRYK
# ============================================================

def validate_expression_types(
    expression: dict[str, Any],
    *,
    field_schema: dict[str, Any],
    parameter_contract: dict[str, Any],
    known_non_null: frozenset[str] = frozenset(),
) -> ExpressionType:
    """Validér et udtryks statiske datatyper.

    Logisk kortslutning indgår i null-analysen.

    Kendte null-garantier kan videreføres fra et filter
    til de resultatfelter, der beregnes efter filteret.
    """

    field_types = {}

    for name, metadata in field_schema.items():

        declared_type = metadata.get("type")

        if declared_type not in FIELD_TYPES:

            raise ExpressionTypeValidationError(
                f"Ikke-understøttet felttype: "
                f"{name}: {declared_type}"
            )

        field_types[name] = FIELD_TYPES[
            declared_type
        ]

    parameter_types = {}

    for parameter in parameter_contract["parameters"]:

        declared_type = parameter["type"]

        if declared_type not in PARAMETER_TYPES:

            raise ExpressionTypeValidationError(
                "Ikke-understøttet parametertype: "
                + declared_type
            )

        parameter_types[parameter["name"]] = (
            PARAMETER_TYPES[declared_type]
        )

    # --------------------------------------------------------
    # GENBRUG EKSISTERENDE STRUKTURVALIDERING
    # --------------------------------------------------------

    try:

        validate_expression(
            expression,
            allowed_fields=set(field_types),
            allowed_parameters=set(parameter_types),
        )

    except ExpressionEvaluationError as error:

        raise ExpressionTypeValidationError(
            str(error)
        ) from error

    if not known_non_null.issubset(field_types):

        raise ExpressionTypeValidationError(
            "Ukendte felter i null-garantier."
        )

    # --------------------------------------------------------
    # REKURSIV TYPEANALYSE
    # --------------------------------------------------------

    def infer(
        node: dict[str, Any],
        non_null: frozenset[str],
        path: str,
    ) -> ExpressionType:

        operator = node["operator"]

        def child(name):

            return infer(
                node[name],
                non_null,
                f"{path}.{name}",
            )

        # ----------------------------------------------------
        # KONSTANTER OG VÆRDIREFERENCER
        # ----------------------------------------------------

        if operator == "constant":

            return _constant_type(
                node["value"]
            )

        if operator == "field":

            name = node["name"]

            field_type = field_types[name]

            return ExpressionType(
                field_type.kind,
                (
                    field_type.nullable
                    and name not in non_null
                ),
            )

        if operator == "parameter":

            return parameter_types[
                node["name"]
            ]

        # ----------------------------------------------------
        # OPERATIONER MED ÉN OPERAND
        # ----------------------------------------------------

        if operator == "is_null":

            child("operand")

            return ExpressionType("boolean")

        if operator == "not":

            _require_type(
                child("operand"),
                frozenset({"boolean"}),
                location=path,
            )

            return ExpressionType("boolean")

        if operator in ("decimal", "absolute"):

            _require_type(
                child("operand"),
                NUMERIC_TYPES,
                location=path,
            )

            return ExpressionType("decimal")

        # ----------------------------------------------------
        # ARITMETISKE OPERATIONER
        # ----------------------------------------------------

        if operator in ARITHMETIC_OPERATORS:

            _require_type(
                child("left"),
                NUMERIC_TYPES,
                location=f"{path}.left",
            )

            _require_type(
                child("right"),
                NUMERIC_TYPES,
                location=f"{path}.right",
            )

            return ExpressionType("decimal")

        # ----------------------------------------------------
        # SAMMENLIGNINGER
        # ----------------------------------------------------

        if operator in COMPARISON_OPERATORS:

            comparison_types = {
                "decimal": NUMERIC_TYPES,
                "string": TEXT_TYPES,
                "boolean": frozenset({
                    "boolean"
                }),
            }

            allowed = comparison_types[
                node["comparison_type"]
            ]

            _require_type(
                child("left"),
                allowed,
                location=f"{path}.left",
                expression=node["left"],
                operation=operator,
            )

            _require_type(
                child("right"),
                allowed,
                location=f"{path}.right",
                expression=node["right"],
                operation=operator,
            )

            return ExpressionType("boolean")

        # ----------------------------------------------------
        # LOGISKE KOMBINATIONER OG KORTSLUTNING
        # ----------------------------------------------------

        if operator in ("and", "or"):

            current_non_null = non_null

            for index, operand in enumerate(
                node["operands"]
            ):

                operand_path = (
                    f"{path}.operands[{index}]"
                )

                operand_type = infer(
                    operand,
                    current_non_null,
                    operand_path,
                )

                _require_type(
                    operand_type,
                    frozenset({"boolean"}),
                    location=operand_path,
                )

                # AND fortsætter kun efter true.
                # OR fortsætter kun efter false.

                guarantees = (
                    guaranteed_non_null_fields(
                        operand,
                        truth=(operator == "and"),
                    )
                )

                current_non_null = (
                    current_non_null | guarantees
                )

            return ExpressionType("boolean")

        raise ExpressionTypeValidationError(
            f"{path}: Ukendt operator {operator!r}."
        )

    return infer(
        expression,
        known_non_null,
        "expression",
    )


# ============================================================
# KOMPATIBILITET MED RESULTATKONTRAKTEN
# ============================================================

def validate_projection_type(
    expression_type: ExpressionType,
    *,
    result_field: dict[str, Any],
) -> None:
    """Kontrollér et resultatfelts statiske datatype."""

    name = result_field["name"]

    if (
        expression_type.nullable
        and not result_field["nullable"]
    ):

        raise ExpressionTypeValidationError(
            f"Resultatfelt {name}: "
            "Mulig null-værdi i et obligatorisk felt."
        )

    if expression_type.kind == "null":

        if result_field["nullable"]:

            return

        raise ExpressionTypeValidationError(
            f"Resultatfelt {name}: Null er ikke tilladt."
        )

    allowed = {
        "string": TEXT_TYPES,
        "decimal": NUMERIC_TYPES,
        "integer": frozenset({"integer"}),
        "boolean": frozenset({"boolean"}),
    }.get(result_field["type"])

    if (
        allowed is None
        or expression_type.kind not in allowed
    ):

        raise ExpressionTypeValidationError(
            f"Resultatfelt {name}: "
            f"Udtrykstype {expression_type.kind!r} "
            f"er ikke kompatibel med "
            f"{result_field['type']!r}."
        )
