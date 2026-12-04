"""Deterministisk evaluering af deklarative faglige udtryk.

Ansvar:
    Evaluere aritmetiske og logiske udtryk.
    Sammenligne værdier med præcis decimalaritmetik.
    Hente værdier fra eksplicitte felter og parametre.

Arkitektur:
    AI beskriver udtrykket.
    Python udfører beregningen.

Afgrænsning:
    Ingen faglige domæneregler.
    Ingen databaseadgang.
    Ingen AI-kald.
    Ingen dynamisk eksekvering af Python-kode.
    Ingen permanent lagring.

Status:
    Udviklingsversion.
"""

from __future__ import annotations

from decimal import Decimal, DecimalException, localcontext
from typing import Any


EXPRESSION_EVALUATOR_VERSION = "1.1-development"

MAX_EXPRESSION_DEPTH = 20
MAX_EXPRESSION_NODES = 200
MAX_DECIMAL_LENGTH = 256
DECIMAL_PRECISION = 1024

ARITHMETIC_OPERATORS = frozenset({
    "add",
    "subtract",
    "multiply",
    "divide",
})

COMPARISON_OPERATORS = frozenset({
    "gt",
    "gte",
    "lt",
    "lte",
    "eq",
    "ne",
})


class ExpressionEvaluationError(ValueError):
    """Et deklarativt udtryk kunne ikke evalueres."""


# ============================================================
# DATATYPER
# ============================================================

def _decimal(value: Any) -> Decimal:
    """Konvertér numeriske værdier uden float-afrunding."""

    if type(value) not in (str, int, Decimal):

        raise ExpressionEvaluationError(
            "Værdien er ikke en understøttet decimalværdi."
        )

    try:

        text = str(value)

        if len(text) > MAX_DECIMAL_LENGTH:

            raise ExpressionEvaluationError(
                "Decimalværdien er for stor."
            )

        number = Decimal(text)

    except (DecimalException, ValueError) as error:

        raise ExpressionEvaluationError(
            "Ugyldig decimalværdi."
        ) from error

    if not number.is_finite():

        raise ExpressionEvaluationError(
            "Decimalværdien skal være endelig."
        )

    if abs(number.as_tuple().exponent) > 256:

        raise ExpressionEvaluationError(
            "Decimalværdien overskrider præcisionsgrænsen."
        )

    return number


def _boolean(value: Any) -> bool:
    """Kræv en faktisk boolesk værdi."""

    if type(value) is not bool:

        raise ExpressionEvaluationError(
            "Det logiske udtryk kræver true eller false."
        )

    return value


def _require_keys(
    expression: dict[str, Any],
    expected: set[str],
) -> None:
    """Afvis ukendte og manglende udtryksfelter."""

    if set(expression) != expected:

        raise ExpressionEvaluationError(
            "Ugyldig struktur i deklarativt udtryk."
        )

# ============================================================
# STRUKTUREL VALIDERING
# ============================================================

def validate_expression(
    expression: dict[str, Any],
    *,
    allowed_fields: set[str],
    allowed_parameters: set[str],
) -> None:
    """Kontrollér hele udtrykket uden at udføre beregninger.

    Alle grene gennemgås, også kortsluttede logiske grene.
    Felt- og parameterreferencer kontrolleres mod de tilladte
    navne. Faktiske dataværdier kontrolleres ved eksekvering.
    """

    for names in (allowed_fields, allowed_parameters):
        if not isinstance(names, (set, frozenset)) or any(
            not isinstance(name, str) or not name.strip()
            for name in names
        ):
            raise ExpressionEvaluationError(
                "Ugyldige tilladte værdireferencer."
            )

    visited_nodes = 0

    def visit(node: Any, depth: int) -> None:

        nonlocal visited_nodes

        visited_nodes += 1

        if (
            depth > MAX_EXPRESSION_DEPTH
            or visited_nodes > MAX_EXPRESSION_NODES
        ):
            raise ExpressionEvaluationError(
                "Udtrykket er for komplekst."
            )

        if not isinstance(node, dict):
            raise ExpressionEvaluationError(
                "Et udtryk skal være et objekt."
            )

        operator = node.get("operator")

        if not isinstance(operator, str):
            raise ExpressionEvaluationError(
                "Udtrykkets operator mangler."
            )

        children = []

        # ----------------------------------------------------
        # KONSTANTER
        # ----------------------------------------------------

        if operator == "constant":

            _require_keys(
                node,
                {"operator", "value"},
            )

            value = node["value"]

            if (
                value is not None
                and type(value) not in (str, int, bool)
            ):
                raise ExpressionEvaluationError(
                    "Ugyldig konstant."
                )

            if (
                isinstance(value, str) and len(value) > 2000
                or type(value) is int and value.bit_length() > 1024
            ):
                raise ExpressionEvaluationError(
                    "Konstanten er for stor."
                )

        # ----------------------------------------------------
        # FELT- OG PARAMETERREFERENCER
        # ----------------------------------------------------

        elif operator in ("field", "parameter"):

            _require_keys(
                node,
                {"operator", "name"},
            )

            name = node["name"]

            allowed = (
                allowed_fields
                if operator == "field"
                else allowed_parameters
            )

            if (
                not isinstance(name, str)
                or not name.strip()
                or name not in allowed
            ):
                raise ExpressionEvaluationError(
                    "Ukendt værdireference: " + repr(name)
                )

        # ----------------------------------------------------
        # OPERATIONER MED ÉN OPERAND
        # ----------------------------------------------------

        elif operator in (
            "decimal",
            "absolute",
            "is_null",
            "not",
        ):

            _require_keys(
                node,
                {"operator", "operand"},
            )

            children = [
                node["operand"],
            ]

        # ----------------------------------------------------
        # ARITMETISKE OPERATIONER
        # ----------------------------------------------------

        elif operator in ARITHMETIC_OPERATORS:

            _require_keys(
                node,
                {"operator", "left", "right"},
            )

            children = [
                node["left"],
                node["right"],
            ]

        # ----------------------------------------------------
        # SAMMENLIGNINGER
        # ----------------------------------------------------

        elif operator in COMPARISON_OPERATORS:

            _require_keys(
                node,
                {
                    "operator",
                    "left",
                    "right",
                    "comparison_type",
                },
            )

            comparison_type = node["comparison_type"]

            if comparison_type not in (
                "decimal",
                "string",
                "boolean",
            ):
                raise ExpressionEvaluationError(
                    "Ukendt sammenligningstype: "
                    + repr(comparison_type)
                    + ". Tilladte sammenligningstyper: "
                    "decimal, string og boolean."
                )
            if (
                comparison_type == "boolean"
                and operator not in ("eq", "ne")
            ):
                raise ExpressionEvaluationError(
                    "Ugyldig boolesk sammenligning."
                )

            children = [
                node["left"],
                node["right"],
            ]

        # ----------------------------------------------------
        # LOGISKE KOMBINATIONER
        # ----------------------------------------------------

        elif operator in ("and", "or"):

            _require_keys(
                node,
                {"operator", "operands"},
            )

            children = node["operands"]

            if (
                not isinstance(children, list)
                or not 1 <= len(children) <= 20
            ):
                raise ExpressionEvaluationError(
                    "Ugyldigt antal logiske deludtryk."
                )

        else:

            raise ExpressionEvaluationError(
                "Ikke-understøttet operator: " + operator
            )

        # ----------------------------------------------------
        # FULDSTÆNDIG GENNEMGANG AF ALLE DELUDTRYK
        # ----------------------------------------------------
        #
        # Ingen kortslutning under strukturel validering.

        for child in children:

            visit(
                child,
                depth + 1,
            )

    visit(
        expression,
        depth=0,
    )

# ============================================================
# OFFENTLIG EVALUERINGSGRÆNSEFLADE
# ============================================================

def evaluate_expression(
    expression: dict[str, Any],
    *,
    row: dict[str, Any],
    parameters: dict[str, Any],
) -> Any:
    """Evaluér ét afgrænset deklarativt udtryk.

    Udtrykket må kun anvende eksplicit understøttede
    operationer.

    Numeriske beregninger anvender Decimal.
    Tekstidentifikationer bevares som tekst.

    Manglende værdier og ugyldige operationer medfører
    en fejl frem for en skjult standardværdi.
    """

    if (
        not isinstance(row, dict)
        or not isinstance(parameters, dict)
    ):

        raise ExpressionEvaluationError(
            "Række og parametre skal være objekter."
        )

    # --------------------------------------------------------
    # STRUKTUREL FORHÅNDSVALIDERING
    # --------------------------------------------------------
    #
    # Kontrollér hele udtrykket, inden nogen beregning
    # eller logisk kortslutning finder sted.

    validate_expression(
        expression,
        allowed_fields=set(row),
        allowed_parameters=set(parameters),
    )

    visited_nodes = 0

    # --------------------------------------------------------
    # REKURSIV EVALUERING
    # --------------------------------------------------------

    def evaluate(
        node: dict[str, Any],
        depth: int,
    ) -> Any:

        nonlocal visited_nodes

        visited_nodes += 1

        if (
            depth > MAX_EXPRESSION_DEPTH
            or visited_nodes > MAX_EXPRESSION_NODES
        ):

            raise ExpressionEvaluationError(
                "Udtrykket er for komplekst."
            )

        if not isinstance(node, dict):

            raise ExpressionEvaluationError(
                "Et udtryk skal være et objekt."
            )

        operator = node.get("operator")

        if not isinstance(operator, str):

            raise ExpressionEvaluationError(
                "Udtrykkets operator mangler."
            )

        def child(value):

            return evaluate(
                value,
                depth + 1,
            )

        # ----------------------------------------------------
        # KONSTANTER
        # ----------------------------------------------------

        if operator == "constant":

            _require_keys(
                node,
                {"operator", "value"},
            )

            value = node["value"]

            if (
                value is not None
                and type(value) not in (
                    str,
                    int,
                    bool,
                )
            ):

                raise ExpressionEvaluationError(
                    "Ugyldig konstant."
                )

            return value

        # ----------------------------------------------------
        # FELTER OG PARAMETRE
        # ----------------------------------------------------

        if operator in ("field", "parameter"):

            _require_keys(
                node,
                {"operator", "name"},
            )

            name = node["name"]

            if (
                not isinstance(name, str)
                or not name.strip()
            ):

                raise ExpressionEvaluationError(
                    "Ugyldig værdireference."
                )

            source = (
                row
                if operator == "field"
                else parameters
            )

            if name not in source:

                raise ExpressionEvaluationError(
                    "Manglende værdireference: " + name
                )

            return source[name]

        # ----------------------------------------------------
        # ENKELTVÆRDIER
        # ----------------------------------------------------

        if operator in (
            "decimal",
            "absolute",
            "is_null",
            "not",
        ):

            _require_keys(
                node,
                {"operator", "operand"},
            )

            value = child(node["operand"])

            if operator == "decimal":

                return _decimal(value)

            if operator == "absolute":

                return _decimal(value).copy_abs()

            if operator == "is_null":

                return value is None

            return not _boolean(value)

        # ----------------------------------------------------
        # ARITMETIK
        # ----------------------------------------------------

        if operator in ARITHMETIC_OPERATORS:

            _require_keys(
                node,
                {"operator", "left", "right"},
            )

            left = _decimal(child(node["left"]))
            right = _decimal(child(node["right"]))

            if operator == "add":

                return left + right

            if operator == "subtract":

                return left - right

            if operator == "multiply":

                return left * right

            if right == 0:

                raise ExpressionEvaluationError(
                    "Division med nul."
                )

            return left / right

        # ----------------------------------------------------
        # SAMMENLIGNINGER
        # ----------------------------------------------------

        if operator in COMPARISON_OPERATORS:

            _require_keys(
                node,
                {
                    "operator",
                    "left",
                    "right",
                    "comparison_type",
                },
            )

            left = child(node["left"])
            right = child(node["right"])

            comparison_type = node["comparison_type"]

            if comparison_type == "decimal":

                left = _decimal(left)
                right = _decimal(right)

            elif comparison_type == "string":

                if (
                    type(left) is not str
                    or type(right) is not str
                ):

                    raise ExpressionEvaluationError(
                        "Tekstsammenligning kræver tekst."
                    )

            elif comparison_type == "boolean":

                left = _boolean(left)
                right = _boolean(right)

                if operator not in ("eq", "ne"):

                    raise ExpressionEvaluationError(
                        "Ugyldig boolesk sammenligning."
                    )

            else:

                raise ExpressionEvaluationError(
                    "Ukendt sammenligningstype."
                )

            if operator == "gt":

                return left > right

            if operator == "gte":

                return left >= right

            if operator == "lt":

                return left < right

            if operator == "lte":

                return left <= right

            if operator == "eq":

                return left == right

            return left != right

        # ----------------------------------------------------
        # LOGISKE KOMBINATIONER
        # ----------------------------------------------------

        if operator in ("and", "or"):

            _require_keys(
                node,
                {"operator", "operands"},
            )

            operands = node["operands"]

            if (
                not isinstance(operands, list)
                or not 1 <= len(operands) <= 20
            ):

                raise ExpressionEvaluationError(
                    "Ugyldigt antal logiske deludtryk."
                )

            # Kortslutning gør det muligt at kontrollere
            # null-værdier før numeriske operationer.

            if operator == "and":

                for operand in operands:

                    if not _boolean(child(operand)):

                        return False

                return True

            for operand in operands:

                if _boolean(child(operand)):

                    return True

            return False

        raise ExpressionEvaluationError(
            "Ikke-understøttet operator: " + operator
        )

    # --------------------------------------------------------
    # KONTROLLERET DECIMALKONTEKST
    # --------------------------------------------------------

    try:

        with localcontext() as context:

            context.prec = DECIMAL_PRECISION

            return evaluate(
                expression,
                depth=0,
            )

    except DecimalException as error:

        raise ExpressionEvaluationError(
            "Decimalberegningen kunne ikke gennemføres."
        ) from error
