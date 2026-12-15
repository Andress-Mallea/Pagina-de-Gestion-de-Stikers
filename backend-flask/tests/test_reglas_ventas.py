from datetime import date, datetime, timezone

from app.common.errors import BusinessRuleError
from app.extensions import db
from app.models import Feria
from app.routes import ventas as ventas_routes
from app.services.venta_service import VentaService


class FakeDjangoInventoryClient:
    """Dobles de prueba para validar el contrato atómico Flask -> Django (RN-04 y RN-06)."""

    def __init__(self, stock_inicial: dict[int, int] | None = None) -> None:
        self.stock = dict(stock_inicial or {100: 5, 101: 1})
        self.movimientos: list[tuple[str, int, int]] = []

    def apply_stock_movement(self, operacion: str, diseno_id: int, cantidad: int) -> dict:
        disponible = self.stock.get(diseno_id, 0)
        if operacion == "DESCONTAR_REGALO":
            if disponible < cantidad:
                raise BusinessRuleError(
                    mensaje="No hay stock disponible del sticker promocional asociado a este arte grande.",
                    codigo="STOCK_REGALO_INSUFICIENTE",
                    campo="sticker_regalo_id",
                )
            self.stock[diseno_id] = disponible - cantidad
        elif operacion == "REINGRESAR":
            self.stock[diseno_id] = disponible + cantidad

        self.movimientos.append((operacion, diseno_id, cantidad))
        return {"diseno_id": diseno_id, "stock_actual": self.stock[diseno_id]}


def _crear_feria(estado: str = "EN_CURSO", nombre: str = "Feria POS") -> int:
    feria = Feria(
        nombre=nombre,
        ciudad="Santa Cruz",
        fecha_inicio=date(2026, 12, 20),
        fecha_fin=date(2026, 12, 21),
        cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc),
        estado=estado,
    )
    db.session.add(feria)
    db.session.commit()
    return feria.id


def test_rn05_calcula_promo_5x15_automatica_y_excluye_paquetes(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    fake_inv = FakeDjangoInventoryClient()
    monkeypatch.setattr(ventas_routes, "get_venta_service", lambda: VentaService(inventory_client=fake_inv))
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria_id = _crear_feria("EN_CURSO")

    # 1. Ejemplo exacto de E2: 7 stickers regulares -> 5xBs15 + 2xBs5 = Bs 25 (subtotal 35, desc 10)
    # También ignora cualquier precio manipulado que intente enviar el cliente
    r_7reg = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 1, "cantidad": 7, "precio_unitario": "0.01"}],
            "modo_promo_optimizado": False,
            "monto_recibido": "50.00",
            "cliente_id": 20,
        },
        headers=h_cajera,
    )
    assert r_7reg.status_code == 201
    b1 = r_7reg.get_json()
    assert b1["subtotal"] == "35.00"
    assert b1["descuento_promo"] == "10.00"
    assert b1["total"] == "25.00"
    assert b1["vuelto"] == "25.00"
    assert b1["bloques_promo_aplicados"] == 1
    assert b1["codigo_comprobante"].startswith(f"F{feria_id}-")

    # 2. Mezcla 5 regulares (Bs 5) + 2 chiquitos (Bs 2): modo estándar vs modo optimizado (E2)
    # Estándar: 2 chiquitos + 3 regulares en promo (15) + 2 regulares sobrantes (10) = Bs 25
    r_std = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [
                {"categoria_id": 1, "cantidad": 5},
                {"categoria_id": 2, "cantidad": 2},
            ],
            "modo_promo_optimizado": False,
            "monto_recibido": "30.00",
        },
        headers=h_cajera,
    )
    assert r_std.status_code == 201
    assert r_std.get_json()["subtotal"] == "29.00"
    assert r_std.get_json()["descuento_promo"] == "4.00"
    assert r_std.get_json()["total"] == "25.00"
    assert r_std.get_json()["vuelto"] == "5.00"

    # Optimizado: 5 regulares en promo (15) + 2 chiquitos sobrantes (4) = Bs 19
    r_opt = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [
                {"categoria_id": 1, "cantidad": 5},
                {"categoria_id": 2, "cantidad": 2},
            ],
            "modo_promo_optimizado": True,
            "monto_recibido": "20.00",
        },
        headers=h_cajera,
    )
    assert r_opt.status_code == 201
    assert r_opt.get_json()["descuento_promo"] == "10.00"
    assert r_opt.get_json()["total"] == "19.00"
    assert r_opt.get_json()["vuelto"] == "1.00"

    # 3. Paquetes temáticos (6x15 y 10x20) EXCLUIDOS de la promo aunque haya 4 stickers sueltos
    r_paq = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [
                {"categoria_id": 1, "cantidad": 4},  # Bs 20
                {"categoria_id": 3, "cantidad": 1},  # PAQUETE_6 Bs 15
                {"categoria_id": 4, "cantidad": 1},  # PAQUETE_10 Bs 20
            ],
            "modo_promo_optimizado": True,
            "monto_recibido": "60.00",
        },
        headers=h_cajera,
    )
    assert r_paq.status_code == 201
    assert r_paq.get_json()["subtotal"] == "55.00"
    assert r_paq.get_json()["descuento_promo"] == "0.00"
    assert r_paq.get_json()["total"] == "55.00"
    assert r_paq.get_json()["bloques_promo_aplicados"] == 0

    # 4. 5 stickers chiquitos (Bs 10) nunca se encarecen a Bs 15
    r_chicos = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={"items": [{"categoria_id": 2, "cantidad": 5}], "monto_recibido": "10.00"},
        headers=h_cajera,
    )
    assert r_chicos.status_code == 201
    assert r_chicos.get_json()["total"] == "10.00"
    assert r_chicos.get_json()["descuento_promo"] == "0.00"

    # 5. Monto recibido menor al total -> 422 MONTO_RECIBIDO_INSUFICIENTE
    r_insuf = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={"items": [{"categoria_id": 7, "cantidad": 1}], "monto_recibido": "20.00"},
        headers=h_cajera,
    )
    assert r_insuf.status_code == 422
    assert r_insuf.get_json()["error"]["codigo"] == "MONTO_RECIBIDO_INSUFICIENTE"


def test_rn06_descuenta_sticker_regalo_atomicamente(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    fake_inv = FakeDjangoInventoryClient(stock_inicial={100: 1, 101: 0})
    monkeypatch.setattr(ventas_routes, "get_venta_service", lambda: VentaService(inventory_client=fake_inv))
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria_id = _crear_feria("EN_CURSO")

    # 1. Sin stock del sticker regalo (diseno 101 tiene 0) -> 422 exacto de REGLAS.md
    sin_stock = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 7, "cantidad": 1, "sticker_regalo_diseno_id": 101}],
            "monto_recibido": "30.00",
        },
        headers=h_cajera,
    )
    assert sin_stock.status_code == 422
    assert sin_stock.get_json() == {
        "error": {
            "codigo": "STOCK_REGALO_INSUFICIENTE",
            "mensaje": "No hay stock disponible del sticker promocional asociado a este arte grande.",
            "campo": "sticker_regalo_id",
        }
    }

    # 2. Sticker regalo en categoría que NO es ARTE_GRANDE -> 400
    cat_invalida = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 5, "cantidad": 1, "sticker_regalo_diseno_id": 100}],
            "monto_recibido": "20.00",
        },
        headers=h_cajera,
    )
    assert cat_invalida.status_code == 400
    assert cat_invalida.get_json()["error"]["codigo"] == "STICKER_REGALO_SOLO_ARTE_GRANDE"

    # 3. Venta válida de ARTE_GRANDE con sticker regalo 100 -> cobra Bs 30 (regalo a Bs 0) y descuenta stock 1 -> 0
    ok = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 7, "cantidad": 1, "sticker_regalo_diseno_id": 100}],
            "monto_recibido": "50.00",
        },
        headers=h_cajera,
    )
    assert ok.status_code == 201
    assert ok.get_json()["total"] == "30.00"
    assert ok.get_json()["vuelto"] == "20.00"
    assert ok.get_json()["items"][0]["diseno_regalo_id"] == 100
    assert fake_inv.stock[100] == 0
    assert fake_inv.movimientos == [("DESCONTAR_REGALO", 100, 1)]

    # 4. Segundo intento con el mismo sticker regalo ahora agotado -> 422
    agotado = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 7, "cantidad": 1, "sticker_regalo_diseno_id": 100}],
            "monto_recibido": "30.00",
        },
        headers=h_cajera,
    )
    assert agotado.status_code == 422
    assert agotado.get_json()["error"]["codigo"] == "STOCK_REGALO_INSUFICIENTE"


def test_rn04_rechaza_anulacion_en_feria_cerrada(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    fake_inv = FakeDjangoInventoryClient(stock_inicial={100: 3})
    monkeypatch.setattr(ventas_routes, "get_venta_service", lambda: VentaService(inventory_client=fake_inv))
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria_id = _crear_feria("EN_CURSO")

    # Crear 3 ventas en EN_CURSO
    v1 = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 7, "cantidad": 1, "sticker_regalo_diseno_id": 100}],
            "monto_recibido": "30.00",
        },
        headers=h_cajera,
    ).get_json()
    v2 = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={
            "items": [{"categoria_id": 7, "cantidad": 1, "sticker_regalo_diseno_id": 100}],
            "monto_recibido": "30.00",
        },
        headers=h_cajera,
    ).get_json()
    v3 = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={"items": [{"categoria_id": 6, "cantidad": 1}], "monto_recibido": "20.00"},
        headers=h_cajera,
    ).get_json()
    assert fake_inv.stock[100] == 1  # 3 - 1 - 1

    # 1. Anulación por ARREPENTIMIENTO en EN_CURSO -> 200, registra responsable y reingresa sticker regalo (1 -> 2)
    anul = client.post(
        f"/api/ventas/{v1['id']}/anular",
        json={"tipo": "ANULACION", "motivo": "ARREPENTIMIENTO"},
        headers=h_cajera,
    )
    assert anul.status_code == 200
    assert anul.get_json()["estado"] == "ANULADA"
    assert anul.get_json()["motivo_anulacion"] == "ARREPENTIMIENTO"
    assert anul.get_json()["anulada_por_id"] == 10
    assert fake_inv.stock[100] == 2

    # Doble anulación -> 409 Conflict
    dup = client.post(
        f"/api/ventas/{v1['id']}/anular",
        json={"tipo": "ANULACION", "motivo": "ARREPENTIMIENTO"},
        headers=h_cajera,
    )
    assert dup.status_code == 409

    # 2. Cambio por DANIO en EN_CURSO -> 200, descuenta reemplazo (2 -> 1)
    cambio = client.post(
        f"/api/ventas/{v2['id']}/anular",
        json={"tipo": "CAMBIO", "motivo": "DANIO"},
        headers=h_cajera,
    )
    assert cambio.status_code == 200
    assert cambio.get_json()["estado"] == "CAMBIADA"
    assert fake_inv.stock[100] == 1

    # 3. Cerrar ventas (VENTAS_CERRADAS) -> cualquier anulación responde 422 exacto de REGLAS.md
    assert (
        client.patch(
            f"/api/ferias/{feria_id}/estado",
            json={"estado": "VENTAS_CERRADAS"},
            headers=h_cajera,
        ).status_code
        == 200
    )

    rechazada = client.post(
        f"/api/ventas/{v3['id']}/anular",
        json={"tipo": "ANULACION", "motivo": "ARREPENTIMIENTO"},
        headers=h_cajera,
    )
    assert rechazada.status_code == 422
    assert rechazada.get_json() == {
        "error": {
            "codigo": "ANULACION_FUERA_DE_FERIA",
            "mensaje": "No se permiten anulaciones ni devoluciones fuera de una feria en curso.",
            "campo": "feria_id",
        }
    }


def test_rn03_ventas_permitidas_solo_en_curso_o_ventas_cerradas_y_roles(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    fake_inv = FakeDjangoInventoryClient()
    monkeypatch.setattr(ventas_routes, "get_venta_service", lambda: VentaService(inventory_client=fake_inv))
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)
    h_prod = make_auth_headers(rol="PRODUCTOR", user_id=11)
    h_cli = make_auth_headers(rol="CLIENTE", user_id=20)

    payload = {"items": [{"categoria_id": 6, "cantidad": 1}], "monto_recibido": "20.00"}

    # Estados bloqueados para ventas (POSTULADA, CONFIRMADA, LIQUIDADA) -> 422 TRANSICION_FERIA_INVALIDA
    for estado in ("POSTULADA", "CONFIRMADA", "LIQUIDADA"):
        with app.app_context():
            fid = _crear_feria(estado, nombre=f"Feria {estado}")
        r = client.post(f"/api/ferias/{fid}/ventas", json=payload, headers=h_cajera)
        assert r.status_code == 422
        assert r.get_json()["error"]["codigo"] == "TRANSICION_FERIA_INVALIDA"

    # VENTAS_CERRADAS todavía permite registrar ventas (E2 / RN-03) -> 201
    with app.app_context():
        fid_cerr = _crear_feria("VENTAS_CERRADAS", nombre="Feria Cierre")
    r_ok = client.post(f"/api/ferias/{fid_cerr}/ventas", json=payload, headers=h_cajera)
    assert r_ok.status_code == 201

    # Roles no autorizados -> 403; sin token -> 401
    assert client.post(f"/api/ferias/{fid_cerr}/ventas", json=payload).status_code == 401
    assert client.post(f"/api/ferias/{fid_cerr}/ventas", json=payload, headers=h_prod).status_code == 403
    assert client.post(f"/api/ferias/{fid_cerr}/ventas", json=payload, headers=h_cli).status_code == 403


def test_ventas_listado_paginado_y_filtros_servidor(
    app, client, clean_ops_db, make_auth_headers, monkeypatch
):
    fake_inv = FakeDjangoInventoryClient()
    monkeypatch.setattr(ventas_routes, "get_venta_service", lambda: VentaService(inventory_client=fake_inv))
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria_id = _crear_feria("EN_CURSO")

    v1 = client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={"items": [{"categoria_id": 5, "cantidad": 1}], "monto_recibido": "20.00"},
        headers=h_cajera,
    ).get_json()
    client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={"items": [{"categoria_id": 7, "cantidad": 1}], "monto_recibido": "30.00"},
        headers=h_cajera,
    )
    client.post(
        f"/api/ferias/{feria_id}/ventas",
        json={"items": [{"categoria_id": 6, "cantidad": 1}], "monto_recibido": "20.00"},
        headers=h_cajera,
    )

    client.post(
        f"/api/ventas/{v1['id']}/anular",
        json={"tipo": "ANULACION", "motivo": "ARREPENTIMIENTO"},
        headers=h_cajera,
    )

    # Paginación ordenada por total descendente
    page1 = client.get(f"/api/ferias/{feria_id}/ventas?page=1&page_size=2&sort=total&order=desc", headers=h_cajera)
    assert page1.status_code == 200
    body = page1.get_json()
    assert body["meta"]["total_items"] == 3
    assert body["meta"]["total_pages"] == 2
    assert [v["total"] for v in body["items"]] == ["30.00", "20.00"]

    # Filtro por estado=ANULADA
    anuladas = client.get(f"/api/ferias/{feria_id}/ventas?estado=ANULADA", headers=h_cajera)
    assert anuladas.status_code == 200
    assert anuladas.get_json()["meta"]["total_items"] == 1
    assert anuladas.get_json()["items"][0]["id"] == v1["id"]