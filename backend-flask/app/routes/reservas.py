from flask import Blueprint

from app.common.errors import GoneError

reservas_bp = Blueprint("reservas", __name__, url_prefix="/api")

MENSAJE_RESERVAS_RETIRADAS = (
    "La funcionalidad de reservas (RN-10) fue retirada del sistema por decisión de negocio."
)


def _reservas_retiradas(*_args, **_kwargs):
    raise GoneError(mensaje=MENSAJE_RESERVAS_RETIRADAS, codigo="FUNCIONALIDAD_RETIRADA")


@reservas_bp.route("/ferias/<int:feria_id>/reservas", methods=["GET", "POST"])
def ferias_reservas_retiradas(feria_id: int):
    return _reservas_retiradas()


@reservas_bp.route("/reservas/liberar-expiradas", methods=["POST"])
def liberar_reservas_retiradas():
    return _reservas_retiradas()


@reservas_bp.route("/reservas/<int:reserva_id>/entregar", methods=["PATCH"])
def entregar_reserva_retirada(reserva_id: int):
    return _reservas_retiradas()


@reservas_bp.route("/reservas/<int:reserva_id>/cancelar", methods=["PATCH"])
def cancelar_reserva_retirada(reserva_id: int):
    return _reservas_retiradas()