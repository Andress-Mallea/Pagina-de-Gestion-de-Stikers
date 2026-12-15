from datetime import date, datetime, timezone
from decimal import Decimal

from app.extensions import db
from app.models import Feria, Reserva, Venta, VentaItem
from app.routes import reservas as reservas_routes
from app.services.reserva_service import ReservaService


class StubInventoryClient:
    def apply_stock_movement(self, operacion: str, diseno_id: int, cantidad: int) -> dict:
        return {"diseno_id": diseno_id, "operacion": operacion, "cantidad": cantidad}


def _seed_feria_y_ventas() -> tuple[int, int, int]:
    feria = Feria(
        nombre="Feria Privacidad",
        ciudad="Santa Cruz",
        fecha_inicio=date(2026, 12, 20),
        fecha_fin=date(2026, 12, 21),
        cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc),
        estado="EN_CURSO",
    )
    db.session.add(feria)
    db.session.flush()

    v1 = Venta(
        codigo_comprobante="F1-CLI20",
        feria_id=feria.id,
        cajero_id=10,
        cliente_id=20,
        subtotal=Decimal("20.00"),
        descuento_promo=Decimal("0.00"),
        total=Decimal("20.00"),
        monto_recibido=Decimal("20.00"),
        vuelto=Decimal("0.00"),
        estado="ACTIVA",
        items=[
            VentaItem(
                categoria_id=6,
                cantidad=1,
                precio_unitario=Decimal("20.00"),
                subtotal_linea=Decimal("20.00"),
            )
        ],
    )
    v2 = Venta(
        codigo_comprobante="F1-CLI21",
        feria_id=feria.id,
        cajero_id=10,
        cliente_id=21,
        subtotal=Decimal("30.00"),
        descuento_promo=Decimal("0.00"),
        total=Decimal("30.00"),
        monto_recibido=Decimal("50.00"),
        vuelto=Decimal("20.00"),
        estado="ACTIVA",
        items=[
            VentaItem(
                categoria_id=7,
                cantidad=1,
                precio_unitario=Decimal("30.00"),
                subtotal_linea=Decimal("30.00"),
            )
        ],
    )
    db.session.add_all([v1, v2])
    db.session.commit()
    return feria.id, v1.id, v2.id


def test_rn14_bloquea_acceso_a_comprobantes_ajenos_y_costos(
    app, client, clean_ops_db, make_auth_headers
):
    h_cli1 = make_auth_headers(rol="CLIENTE", user_id=20, email="cliente1@negocio.bo")
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10, email="camille@negocio.bo")

    with app.app_context():
        feria_id, v1_id, v2_id = _seed_feria_y_ventas()

    # Sin token -> 401
    assert client.get("/api/mis-comprobantes").status_code == 401

    # Cliente 1 lista únicamente su propio comprobante y ve puede_devolver=True en EN_CURSO
    lista = client.get("/api/mis-comprobantes", headers=h_cli1)
    assert lista.status_code == 200
    body = lista.get_json()
    assert body["meta"]["total_items"] == 1
    assert body["items"][0]["id"] == v1_id
    assert body["items"][0]["puede_devolver"] is True
    assert "cajero_id" not in body["items"][0]

    # Cliente 1 intenta ver el comprobante de Cliente 2 -> 403 exacto de REGLAS.md
    ajeno = client.get(f"/api/mis-comprobantes/{v2_id}", headers=h_cli1)
    assert ajeno.status_code == 403
    assert ajeno.get_json() == {
        "error": {
            "codigo": "ACCESO_PRIVADO_DENEGADO",
            "mensaje": "No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio.",
            "campo": None,
        }
    }

    # Al pasar feria a VENTAS_CERRADAS, puede_devolver pasa a False (RN-04 + HU-09)
    assert (
        client.patch(
            f"/api/ferias/{feria_id}/estado",
            json={"estado": "VENTAS_CERRADAS"},
            headers=h_cajera,
        ).status_code
        == 200
    )
    detalle_cerrada = client.get(f"/api/mis-comprobantes/{v1_id}", headers=h_cli1)
    assert detalle_cerrada.status_code == 200
    assert detalle_cerrada.get_json()["puede_devolver"] is False

    # Cliente bloqueado con 403 en todas las rutas internas de costos, gastos, ventas y reservas del negocio
    rutas_internas = [
        "/api/ferias",
        "/api/tipos-gasto",
        f"/api/ferias/{feria_id}/gastos",
        f"/api/ferias/{feria_id}/ventas",
        f"/api/ferias/{feria_id}/reservas",
        f"/api/ferias/{feria_id}/liquidacion",
    ]
    for ruta in rutas_internas:
        resp = client.get(ruta, headers=h_cli1)
        assert resp.status_code == 403, f"Se esperaba 403 en {ruta}, se obtuvo {resp.status_code}"


def test_cliente_solo_ve_y_cancela_sus_propias_reservas(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    monkeypatch.setattr(
        reservas_routes,
        "get_reserva_service",
        lambda: ReservaService(inventory_client=StubInventoryClient()),
    )
    h_cli1 = make_auth_headers(rol="CLIENTE", user_id=20, email="cliente1@negocio.bo")

    with app.app_context():
        feria = Feria(
            nombre="Feria Privacidad Reservas",
            ciudad="Santa Cruz",
            fecha_inicio=date(2026, 12, 20),
            fecha_fin=date(2026, 12, 21),
            cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc),
            estado="EN_CURSO",
        )
        db.session.add(feria)
        db.session.flush()

        r1 = Reserva(feria_id=feria.id, cliente_id=20, diseno_id=100, cantidad=1, tipo_pago="PAGADA", estado="ACTIVA")
        r2 = Reserva(feria_id=feria.id, cliente_id=21, diseno_id=101, cantidad=1, tipo_pago="PAGADA", estado="ACTIVA")
        db.session.add_all([r1, r2])
        db.session.commit()
        r1_id, r2_id = r1.id, r2.id

    # /api/mis-reservas devuelve solo la reserva del cliente autenticado
    mis = client.get("/api/mis-reservas", headers=h_cli1)
    assert mis.status_code == 200
    assert [r["id"] for r in mis.get_json()["items"]] == [r1_id]

    # Ver o cancelar la reserva de otro cliente -> 403 ACCESO_PRIVADO_DENEGADO
    ver_ajena = client.get(f"/api/mis-reservas/{r2_id}", headers=h_cli1)
    assert ver_ajena.status_code == 403
    assert ver_ajena.get_json()["error"]["codigo"] == "ACCESO_PRIVADO_DENEGADO"

    cancelar_ajena = client.patch(f"/api/reservas/{r2_id}/cancelar", headers=h_cli1)
    assert cancelar_ajena.status_code == 403
    assert cancelar_ajena.get_json()["error"]["codigo"] == "ACCESO_PRIVADO_DENEGADO"

    # Cancelar su propia reserva -> 200 CANCELADA
    cancelar_propia = client.patch(f"/api/reservas/{r1_id}/cancelar", headers=h_cli1)
    assert cancelar_propia.status_code == 200
    assert cancelar_propia.get_json()["estado"] == "CANCELADA"