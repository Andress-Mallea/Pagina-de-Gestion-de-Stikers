from app.common.errors import BusinessRuleError
from app.rules_config import (
    FERIA_ESTADOS_PERMITE_ANULACION,
    FERIA_ESTADOS_PERMITE_VENTAS,
    FERIA_TRANSICIONES_VALIDAS,
)

RN03_MENSAJE = (
    "La transición solicitada o el registro de ventas no es válido en el estado actual de la feria."
)
RN04_MENSAJE = "No se permiten anulaciones ni devoluciones fuera de una feria en curso."


class FeriaStateMachine:
    """Reglas centralizadas de ciclo de vida de una feria (RN-03 y RN-04)."""

    @staticmethod
    def validate_transition(estado_actual: str, nuevo_estado: str) -> None:
        siguiente_esperado = FERIA_TRANSICIONES_VALIDAS.get(estado_actual)
        if siguiente_esperado != nuevo_estado:
            raise BusinessRuleError(
                mensaje=RN03_MENSAJE,
                codigo="TRANSICION_FERIA_INVALIDA",
                campo="estado",
            )

    @staticmethod
    def assert_allows_sales(estado_actual: str) -> None:
        if estado_actual not in FERIA_ESTADOS_PERMITE_VENTAS:
            raise BusinessRuleError(
                mensaje=RN03_MENSAJE,
                codigo="TRANSICION_FERIA_INVALIDA",
                campo="estado",
            )

    @staticmethod
    def assert_allows_cancellation(estado_actual: str) -> None:
        if estado_actual not in FERIA_ESTADOS_PERMITE_ANULACION:
            raise BusinessRuleError(
                mensaje=RN04_MENSAJE,
                codigo="ANULACION_FUERA_DE_FERIA",
                campo="feria_id",
            )