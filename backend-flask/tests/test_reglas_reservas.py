from datetime import date, datetime, timedelta, timezone

from app.common.errors import BusinessRuleError
from app.extensions import db
from app.models import Feria
from app.routes import reservas as reservas_routes
from app.services.reserva_service import ReservaService


class FakeReservaInventoryClient:
    """Doble de prueba que simula el contrato atómico de stock en Django (RN-10)."""

    def __init__(self, stock_inicial: dict[int, int]) -> None:
        self.stock_actual = dict(stock_inicial)
        self.stock_reservado = {k: 0 for k in stock_inicial}

    def apply_stock_movement(self, operacion: str, diseno_id: int, cantidad: int) -> dict:
        actual = self.stock_actual.get(diseno_id, 0)
        reservado = self.stock_reservado.get(diseno_id, 0)
        disponible = actual - reservado

        if operacion == "BLOQUEAR_RESERVA":
            if disponible < cantidad:
                if reservado > 0:
                    raise BusinessRuleError(
                        mensaje="La unidad está apartada por una reserva vigente.",
                        codigo="STOCK_BLOQUEADO_RESERVA",
                        campo="producto_id",
                    )
                raise BusinessRuleError(
                    mensaje="No hay stock disponible para reservar este producto.",
                    codigo="STOCK_INSUFICIENTE",
                    campo="producto_id",
                )
            self.stock_reservado[diseno_id] = reservado + cantidad
        elif operacion == "LIBERAR_RESERVA":
            self.stock_reservado[diseno_id] = max(reservado - cantidad, 0)
        elif operacion == "ENTREGAR_RESERVA":
            self.stock_reservado[diseno_id] = max(reservado - cantidad, 0)
            self.stock_actual[diseno_id] = max(actual - cantidad, 0)

        return {
            "diseno_id": diseno_id,
            "stock_actual": self.stock_actual[diseno_id],
            "stock_reservado": self.stock_reservado[diseno_id],
        }


def _crear_feria(cierre_dia_1: datetime, estado: str = "EN_CURSO") -> int:
    feria = Feria(
        nombre="Feria Reservas",
        ciudad="Santa Cruz",
        fecha_inicio=date(2026, 12, 20),
        fecha_fin=date(2026, 12, 21),
        cierre_dia_1=cierre_dia_1,
        estado=estado,
    )
    db.session.add(feria)
    db.session.commit()
    return feria.id


def test_rutas_reservas_retiradas_devuelven_410_gone_con_contrato_estandar(
    client, make_auth_headers
):
    h_cli = make_auth_headers(rol="CLIENTE", user_id=20)
    h_gestor = make_auth_headers(rol="GESTOR_INVENTARIO", user_id=12)

    casos = [
        ("GET", "/api/ferias/1/reservas", h_gestor),
        ("POST", "/api/ferias/1/reservas", h_cli),
        ("POST", "/api/reservas/liberar-expiradas", h_gestor),
        ("PATCH", "/api/reservas/1/entregar", h_gestor),
        ("PATCH", "/api/reservas/1/cancelar", h_cli),
        ("GET", "/api/mis-reservas", h_cli),
        ("GET", "/api/mis-reservas/1", h_cli),
        ("GET", "/api/ferias/disponibles", h_cli),
    ]

    for method, url, headers in casos:
        resp = client.open(url, method=method, headers=headers)
        assert resp.status_code == 410, f"Se esperaba 410 en {method} {url}, llegó {resp.status_code}"
        body = resp.get_json()
        assert body["error"]["codigo"] == "FUNCIONALIDAD_RETIRADA"
        assert body["error"]["campo"] is None