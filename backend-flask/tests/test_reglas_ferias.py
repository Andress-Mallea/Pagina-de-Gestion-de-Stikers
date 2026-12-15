import pytest

from app.common.errors import BusinessRuleError
from app.extensions import db
from app.models import Feria
from app.services.feria_state import FeriaStateMachine


def _feria_payload(nombre: str = "Feria Arte UCB", ciudad: str = "Santa Cruz", inicio: str = "2026-12-20", fin: str = "2026-12-21"):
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