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


def test_rn10_libera_reserva_impaga_al_vencer_plazo(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    reloj = {"ahora": datetime(2026, 12, 20, 14, 0, tzinfo=timezone.utc)}
    fake_inv = FakeReservaInventoryClient({100: 1, 101: 1})
    monkeypatch.setattr(
        reservas_routes,
        "get_reserva_service",
        lambda: ReservaService(inventory_client=fake_inv, clock=lambda: reloj["ahora"]),
    )

    h_cli1 = make_auth_headers(rol="CLIENTE", user_id=20, email="cliente1@negocio.bo")
    h_cli2 = make_auth_headers(rol="CLIENTE", user_id=21, email="cliente2@negocio.bo")
    h_gestor = make_auth_headers(rol="GESTOR_INVENTARIO", user_id=12, email="andres@negocio.bo")

    with app.app_context():
        feria_id = _crear_feria(cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc))

    # 1. Reserva PAGADA bloquea stock del diseño 100 sin fecha de expiración
    r_pagada = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 100, "cantidad": 1, "tipo_pago": "PAGADA"},
        headers=h_cli1,
    )
    assert r_pagada.status_code == 201
    assert r_pagada.get_json()["expira_en"] is None
    assert fake_inv.stock_reservado[100] == 1

    # Otro cliente intenta reservar el mismo diseño ya apartado -> 422 exacto de REGLAS.md
    bloqueado = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 100, "cantidad": 1, "tipo_pago": "SIN_PAGAR"},
        headers=h_cli2,
    )
    assert bloqueado.status_code == 422
    assert bloqueado.get_json() == {
        "error": {
            "codigo": "STOCK_BLOQUEADO_RESERVA",
            "mensaje": "La unidad está apartada por una reserva vigente.",
            "campo": "producto_id",
        }
    }

    # 2. Reserva SIN_PAGAR del diseño 101 bloquea stock durante 90 minutos (14:00 -> 15:30)
    r_impaga = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 101, "cantidad": 1, "tipo_pago": "SIN_PAGAR"},
        headers=h_cli1,
    )
    assert r_impaga.status_code == 201
    impaga_data = r_impaga.get_json()
    assert impaga_data["expira_en"] == "2026-12-20T15:30:00+00:00"
    assert fake_inv.stock_reservado[101] == 1

    # Antes de vencer el plazo (15:00), liberar-expiradas no expira ninguna reserva
    reloj["ahora"] = datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc)
    lib_antes = client.post("/api/reservas/liberar-expiradas", headers=h_gestor)
    assert lib_antes.status_code == 200
    assert lib_antes.get_json()["reservas_expiradas"] == 0

    # Al vencer el plazo (15:31), pasa a EXPIRADA y libera stock del diseño 101 sin tocar la PAGADA (100)
    reloj["ahora"] = datetime(2026, 12, 20, 15, 31, tzinfo=timezone.utc)
    lib_despues = client.post("/api/reservas/liberar-expiradas", headers=h_gestor)
    assert lib_despues.status_code == 200
    assert lib_despues.get_json()["reservas_expiradas"] == 1
    assert lib_despues.get_json()["ids"] == [impaga_data["id"]]
    assert fake_inv.stock_reservado[101] == 0
    assert fake_inv.stock_reservado[100] == 1  # La pagada sigue intacta

    # Ahora Cliente 2 sí puede reservar el diseño 101 recién liberado -> 201
    r_nuevo = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 101, "cantidad": 1, "tipo_pago": "PAGADA"},
        headers=h_cli2,
    )
    assert r_nuevo.status_code == 201


def test_reserva_impaga_respeta_tope_cierre_dia_1_y_entrega_cancela(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    # Faltan solo 40 min para el cierre del Día 1 -> expira_en debe recortarse a cierre_dia_1
    reloj = {"ahora": datetime(2026, 12, 20, 21, 20, tzinfo=timezone.utc)}
    fake_inv = FakeReservaInventoryClient({100: 3})
    monkeypatch.setattr(
        reservas_routes,
        "get_reserva_service",
        lambda: ReservaService(inventory_client=fake_inv, clock=lambda: reloj["ahora"]),
    )

    h_cli = make_auth_headers(rol="CLIENTE", user_id=20, email="cliente1@negocio.bo")
    h_gestor = make_auth_headers(rol="GESTOR_INVENTARIO", user_id=12, email="andres@negocio.bo")

    with app.app_context():
        feria_id = _crear_feria(cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc))

    r1 = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 100, "cantidad": 1, "tipo_pago": "SIN_PAGAR"},
        headers=h_cli,
    )
    assert r1.status_code == 201
    assert r1.get_json()["expira_en"] == "2026-12-20T22:00:00+00:00"

    # Entregar reserva descuenta stock_actual y stock_reservado
    ent = client.patch(f"/api/reservas/{r1.get_json()['id']}/entregar", headers=h_gestor)
    assert ent.status_code == 200
    assert ent.get_json()["estado"] == "ENTREGADA"
    assert fake_inv.stock_actual[100] == 2
    assert fake_inv.stock_reservado[100] == 0

    # Después del cierre del Día 1 ya no se admiten reservas SIN_PAGAR -> 422
    reloj["ahora"] = datetime(2026, 12, 20, 22, 5, tzinfo=timezone.utc)
    tarde = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 100, "cantidad": 1, "tipo_pago": "SIN_PAGAR"},
        headers=h_cli,
    )
    assert tarde.status_code == 422
    assert tarde.get_json()["error"]["codigo"] == "RESERVA_IMPAGA_FUERA_DE_PLAZO"
def test_reserva_en_stand_acepta_nombre_cliente_sin_id_y_mantiene_rn14(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    reloj = {"ahora": datetime(2026, 12, 20, 16, 0, tzinfo=timezone.utc)}
    fake_inv = FakeReservaInventoryClient({100: 3})
    monkeypatch.setattr(
        reservas_routes,
        "get_reserva_service",
        lambda: ReservaService(inventory_client=fake_inv, clock=lambda: reloj["ahora"]),
    )

    h_gestor = make_auth_headers(rol="GESTOR_INVENTARIO", user_id=12, email="andres@negocio.bo")
    h_cli = make_auth_headers(rol="CLIENTE", user_id=20, email="cliente1@negocio.bo")

    with app.app_context():
        feria_id = _crear_feria(cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc))

    # 1. Sin cliente_id ni nombre_cliente -> 400 CLIENTE_REQUERIDO
    sin_datos = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={"diseno_id": 100, "cantidad": 1, "tipo_pago": "SIN_PAGAR"},
        headers=h_gestor,
    )
    assert sin_datos.status_code == 400
    assert sin_datos.get_json()["error"]["codigo"] == "CLIENTE_REQUERIDO"
    assert sin_datos.get_json()["error"]["campo"] == "nombre_cliente"

    # 2. Stand con nombre_cliente y sin cliente_id -> 201 OK y bloquea stock
    creada = client.post(
        f"/api/ferias/{feria_id}/reservas",
        json={
            "diseno_id": 100,
            "cantidad": 1,
            "tipo_pago": "PAGADA",
            "nombre_cliente": "María López",
        },
        headers=h_gestor,
    )
    assert creada.status_code == 201
    body = creada.get_json()
    assert body["cliente_id"] is None
    assert body["nombre_cliente"] == "María López"
    assert fake_inv.stock_reservado[100] == 1

    # 3. Aparece en el listado de la feria para el stand
    listado = client.get(f"/api/ferias/{feria_id}/reservas", headers=h_gestor)
    assert listado.status_code == 200
    assert listado.get_json()["items"][0]["nombre_cliente"] == "María López"

    # 4. RN-14: un CLIENTE no la ve en /api/mis-reservas y recibe 403 si intenta verla o cancelarla
    mis = client.get("/api/mis-reservas", headers=h_cli)
    assert mis.status_code == 200
    assert mis.get_json()["meta"]["total_items"] == 0

    assert client.get(f"/api/mis-reservas/{body['id']}", headers=h_cli).status_code == 403
    assert client.patch(f"/api/reservas/{body['id']}/cancelar", headers=h_cli).status_code == 403