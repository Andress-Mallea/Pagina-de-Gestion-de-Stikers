from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.common.errors import BusinessRuleError
from app.extensions import db
from app.models import CierreCaja, Feria, Venta
from app.services.feria_state import FeriaStateMachine


def _feria_payload(
    nombre: str = "Feria Arte UCB",
    ciudad: str = "Santa Cruz",
    inicio: str = "2026-12-20",
    fin: str = "2026-12-21",
):
    return {
        "nombre": nombre,
        "ciudad": ciudad,
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "cierre_dia_1": f"{inicio}T22:00:00-04:00",
    }


def test_rn03_bloquea_transicion_y_venta_tras_liquidar(app, client, clean_ops_db, make_auth_headers):
    h_cajera = make_auth_headers(rol="CAJERA")

    # 1. Crear feria: nace en POSTULADA
    created = client.post("/api/ferias", json=_feria_payload(), headers=h_cajera)
    assert created.status_code == 201
    feria_id = created.json["id"]
    assert created.json["estado"] == "POSTULADA"

    # 2. Salto ilegal POSTULADA -> EN_CURSO devuelve 422 con contrato exacto de REGLAS.md
    salto = client.patch(
        f"/api/ferias/{feria_id}/estado",
        json={"estado": "EN_CURSO"},
        headers=h_cajera,
    )
    assert salto.status_code == 422
    assert salto.get_json() == {
        "error": {
            "codigo": "TRANSICION_FERIA_INVALIDA",
            "mensaje": "La transición solicitada o el registro de ventas no es válido en el estado actual de la feria.",
            "campo": "estado",
        }
    }

    # 3. Transiciones secuenciales válidas: POSTULADA -> CONFIRMADA -> EN_CURSO -> VENTAS_CERRADAS
    for estado in ("CONFIRMADA", "EN_CURSO", "VENTAS_CERRADAS"):
        ok = client.patch(
            f"/api/ferias/{feria_id}/estado",
            json={"estado": estado},
            headers=h_cajera,
        )
        assert ok.status_code == 200
        assert ok.get_json()["estado"] == estado

    # 4. Retroceso ilegal VENTAS_CERRADAS -> EN_CURSO bloqueado (422)
    retroceso = client.patch(
        f"/api/ferias/{feria_id}/estado",
        json={"estado": "EN_CURSO"},
        headers=h_cajera,
    )
    assert retroceso.status_code == 422
    assert retroceso.get_json()["error"]["codigo"] == "TRANSICION_FERIA_INVALIDA"

    # 5. Pasar directo a LIQUIDADA sin proceso de liquidación bloqueado en PATCH /estado (422)
    direct_liq = client.patch(
        f"/api/ferias/{feria_id}/estado",
        json={"estado": "LIQUIDADA"},
        headers=h_cajera,
    )
    assert direct_liq.status_code == 422

    # 6. Una vez LIQUIDADA, no admite más transiciones ni registro de ventas (RN-03)
    with app.app_context():
        feria = db.session.get(Feria, feria_id)
        FeriaStateMachine.validate_transition(feria.estado, "LIQUIDADA")
        feria.estado = "LIQUIDADA"
        db.session.commit()

    tras_liquidar = client.patch(
        f"/api/ferias/{feria_id}/estado",
        json={"estado": "EN_CURSO"},
        headers=h_cajera,
    )
    assert tras_liquidar.status_code == 422
    assert tras_liquidar.get_json()["error"]["codigo"] == "TRANSICION_FERIA_INVALIDA"

    # Matriz de permiso de ventas de RN-03
    for bloqueado in ("POSTULADA", "CONFIRMADA", "LIQUIDADA"):
        with pytest.raises(BusinessRuleError) as exc:
            FeriaStateMachine.assert_allows_sales(bloqueado)
        assert exc.value.codigo == "TRANSICION_FERIA_INVALIDA"
        assert exc.value.campo == "estado"

    for permitido in ("EN_CURSO", "VENTAS_CERRADAS"):
        FeriaStateMachine.assert_allows_sales(permitido)


def test_ferias_autorizacion_por_rol_401_y_403(client, clean_ops_db, make_auth_headers):
    h_cajera = make_auth_headers(rol="CAJERA")
    h_prod = make_auth_headers(rol="PRODUCTOR")
    h_cli = make_auth_headers(rol="CLIENTE")
    h_admin = make_auth_headers(rol="ADMIN")

    # Sin token -> 401
    assert client.get("/api/ferias").status_code == 401

    # CLIENTE bloqueado en rutas internas de ferias -> 403
    assert client.get("/api/ferias", headers=h_cli).status_code == 403

    # PRODUCTOR no puede crear ferias -> 403
    assert client.post("/api/ferias", json=_feria_payload(), headers=h_prod).status_code == 403

    # ADMIN sí puede crear feria -> 201
    created = client.post("/api/ferias", json=_feria_payload(), headers=h_admin)
    assert created.status_code == 201
    feria_id = created.get_json()["id"]

    # Solo CAJERA puede cambiar el estado de la feria -> PRODUCTOR y ADMIN reciben 403
    assert client.patch(f"/api/ferias/{feria_id}/estado", json={"estado": "CONFIRMADA"}, headers=h_prod).status_code == 403
    assert client.patch(f"/api/ferias/{feria_id}/estado", json={"estado": "CONFIRMADA"}, headers=h_admin).status_code == 403
    assert client.patch(f"/api/ferias/{feria_id}/estado", json={"estado": "CONFIRMADA"}, headers=h_cajera).status_code == 200


def test_ferias_listado_paginado_filtrado_y_validaciones(client, clean_ops_db, make_auth_headers):
    h_cajera = make_auth_headers(rol="CAJERA")

    client.post("/api/ferias", json=_feria_payload("Expo Comic", "Santa Cruz", "2026-11-10", "2026-11-11"), headers=h_cajera)
    f2 = client.post("/api/ferias", json=_feria_payload("Feria Ilustradores", "La Paz", "2026-12-05", "2026-12-06"), headers=h_cajera).get_json()
    client.post("/api/ferias", json=_feria_payload("Arte Urbano", "Santa Cruz", "2026-12-20", "2026-12-21"), headers=h_cajera)

    client.patch(f"/api/ferias/{f2['id']}/estado", json={"estado": "CONFIRMADA"}, headers=h_cajera)

    # Paginación y orden ascendente por fecha_inicio
    page1 = client.get("/api/ferias?page=1&page_size=2&sort=fecha_inicio&order=asc", headers=h_cajera)
    assert page1.status_code == 200
    body = page1.get_json()
    assert body["meta"]["total_items"] == 3
    assert body["meta"]["total_pages"] == 2
    assert [f["nombre"] for f in body["items"]] == ["Expo Comic", "Feria Ilustradores"]

    # Filtros por estado y ciudad en servidor
    filtrada = client.get("/api/ferias?estado=CONFIRMADA&ciudad=Paz", headers=h_cajera)
    assert filtrada.status_code == 200
    assert [f["nombre"] for f in filtrada.get_json()["items"]] == ["Feria Ilustradores"]

    # Validación fecha_fin < fecha_inicio -> 400
    bad_dates = client.post(
        "/api/ferias",
        json=_feria_payload("Mala", "Santa Cruz", "2026-12-22", "2026-12-20"),
        headers=h_cajera,
    )
    assert bad_dates.status_code == 400
    assert bad_dates.get_json()["error"]["campo"] == "fecha_fin"


def test_ferias_disponibles_retirado_con_410_y_ferias_sigue_en_403_para_cliente(
    client, make_auth_headers
):
    h_cli = make_auth_headers(rol="CLIENTE", user_id=20)
    assert client.get("/api/ferias", headers=h_cli).status_code == 403
    resp = client.get("/api/ferias/disponibles", headers=h_cli)
    assert resp.status_code == 410
    assert resp.get_json()["error"]["codigo"] == "FUNCIONALIDAD_RETIRADA"


def test_detalle_feria_incluye_total_ventas_activas_y_ultimo_cierre_caja(
    app, client, clean_ops_db, make_auth_headers
):
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria = Feria(
            nombre="Feria Detalle Caja",
            ciudad="Santa Cruz",
            fecha_inicio=date(2027, 5, 1),
            fecha_fin=date(2027, 5, 2),
            cierre_dia_1=datetime(2027, 5, 1, 22, 0, tzinfo=timezone.utc),
            estado="VENTAS_CERRADAS",
        )
        db.session.add(feria)
        db.session.flush()

        db.session.add_all(
            [
                Venta(
                    codigo_comprobante="DET-ACT-1",
                    feria_id=feria.id,
                    cajero_id=10,
                    subtotal=Decimal("100.00"),
                    descuento_promo=Decimal("0.00"),
                    total=Decimal("100.00"),
                    monto_recibido=Decimal("100.00"),
                    vuelto=Decimal("0.00"),
                    estado="ACTIVA",
                ),
                Venta(
                    codigo_comprobante="DET-CAM-1",
                    feria_id=feria.id,
                    cajero_id=10,
                    subtotal=Decimal("50.00"),
                    descuento_promo=Decimal("0.00"),
                    total=Decimal("50.00"),
                    monto_recibido=Decimal("50.00"),
                    vuelto=Decimal("0.00"),
                    estado="CAMBIADA",
                ),
                Venta(
                    codigo_comprobante="DET-ANU-1",
                    feria_id=feria.id,
                    cajero_id=10,
                    subtotal=Decimal("40.00"),
                    descuento_promo=Decimal("0.00"),
                    total=Decimal("40.00"),
                    monto_recibido=Decimal("40.00"),
                    vuelto=Decimal("0.00"),
                    estado="ANULADA",
                ),
            ]
        )
        db.session.commit()
        feria_id = feria.id

    # Sin cierre de caja todavía: suma ACTIVA + CAMBIADA (150.0) y ultimo_cierre_caja es None
    r_sin_cierre = client.get(f"/api/ferias/{feria_id}", headers=h_cajera)
    assert r_sin_cierre.status_code == 200
    b1 = r_sin_cierre.get_json()
    assert b1["total_ventas_activas"] == 150.0
    assert b1["ultimo_cierre_caja"] is None

    # Al registrar dos cierres, el detalle expone el último por id DESC
    with app.app_context():
        c1 = CierreCaja(
            feria_id=feria_id,
            responsable_id=10,
            efectivo_contado=Decimal("140.00"),
            ventas_registradas_snapshot=Decimal("150.00"),
            diferencia=Decimal("-10.00"),
        )
        c2 = CierreCaja(
            feria_id=feria_id,
            responsable_id=10,
            efectivo_contado=Decimal("155.00"),
            ventas_registradas_snapshot=Decimal("150.00"),
            diferencia=Decimal("5.00"),
        )
        db.session.add_all([c1, c2])
        db.session.commit()
        c2_id = c2.id

    r_con_cierre = client.get(f"/api/ferias/{feria_id}", headers=h_cajera)
    assert r_con_cierre.status_code == 200
    b2 = r_con_cierre.get_json()
    assert b2["total_ventas_activas"] == 150.0
    assert b2["ultimo_cierre_caja"] == {
        "id": c2_id,
        "efectivo_contado": 155.0,
        "diferencia": 5.0,
    }