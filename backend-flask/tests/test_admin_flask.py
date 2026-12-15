from datetime import date, datetime, timezone
from decimal import Decimal

from app.extensions import db
from app.models import CierreCaja, Feria, GastoFeria, LiquidacionFeria, TipoGasto, Venta


def _seed_datos_admin():
    f_rentable = Feria(
        nombre="Expo Arte Santa Cruz",
        ciudad="Santa Cruz",
        fecha_inicio=date(2026, 11, 10),
        fecha_fin=date(2026, 11, 11),
        cierre_dia_1=datetime(2026, 11, 10, 22, 0, tzinfo=timezone.utc),
        estado="LIQUIDADA",
    )
    f_baja = Feria(
        nombre="Feria Invierno La Paz",
        ciudad="La Paz",
        fecha_inicio=date(2026, 10, 5),
        fecha_fin=date(2026, 10, 6),
        cierre_dia_1=datetime(2026, 10, 5, 22, 0, tzinfo=timezone.utc),
        estado="LIQUIDADA",
    )
    db.session.add_all([f_rentable, f_baja])
    db.session.flush()

    stand = db.session.query(TipoGasto).filter_by(codigo="STAND").one()
    transporte = db.session.query(TipoGasto).filter_by(codigo="TRANSPORTE").one()

    db.session.add_all(
        [
            GastoFeria(feria_id=f_rentable.id, tipo_gasto_id=stand.id, registrado_por_id=10, monto=Decimal("600.00"), descripcion="Stand"),
            GastoFeria(feria_id=f_rentable.id, tipo_gasto_id=transporte.id, registrado_por_id=10, monto=Decimal("400.00"), descripcion="Movilidad"),
            GastoFeria(feria_id=f_baja.id, tipo_gasto_id=stand.id, registrado_por_id=10, monto=Decimal("900.00"), descripcion="Stand"),
            LiquidacionFeria(
                feria_id=f_rentable.id,
                liquidada_por_id=10,
                total_ventas=Decimal("2000.00"),
                total_gastos=Decimal("1000.00"),
                ganancia_neta=Decimal("1000.00"),
                porcentaje_margen=Decimal("100.00"),
                recomendada_volver=True,
                asignacion_por_hermano=Decimal("200.00"),
                bono_comida_especial=Decimal("0.00"),
                fondo_comun=Decimal("400.00"),
            ),
            LiquidacionFeria(
                feria_id=f_baja.id,
                liquidada_por_id=10,
                total_ventas=Decimal("1000.00"),
                total_gastos=Decimal("900.00"),
                ganancia_neta=Decimal("100.00"),
                porcentaje_margen=Decimal("11.11"),
                recomendada_volver=False,
                asignacion_por_hermano=Decimal("150.00"),
                bono_comida_especial=Decimal("0.00"),
                fondo_comun=Decimal("-350.00"),
            ),
            CierreCaja(
                feria_id=f_rentable.id,
                responsable_id=10,
                efectivo_contado=Decimal("1000.00"),
                ventas_registradas_snapshot=Decimal("1000.00"),
                diferencia=Decimal("0.00"),
            ),
            CierreCaja(
                feria_id=f_baja.id,
                responsable_id=11,
                efectivo_contado=Decimal("480.00"),
                ventas_registradas_snapshot=Decimal("500.00"),
                diferencia=Decimal("-20.00"),
            ),
            Venta(
                codigo_comprobante="ADM-ANUL-1",
                feria_id=f_rentable.id,
                cajero_id=10,
                subtotal=Decimal("25.00"),
                descuento_promo=Decimal("0.00"),
                total=Decimal("25.00"),
                monto_recibido=Decimal("25.00"),
                vuelto=Decimal("0.00"),
                estado="ANULADA",
                motivo_anulacion="ARREPENTIMIENTO",
                anulada_por_id=10,
            ),
            Venta(
                codigo_comprobante="ADM-CAMB-1",
                feria_id=f_baja.id,
                cajero_id=11,
                subtotal=Decimal("30.00"),
                descuento_promo=Decimal("0.00"),
                total=Decimal("30.00"),
                monto_recibido=Decimal("30.00"),
                vuelto=Decimal("0.00"),
                estado="CAMBIADA",
                motivo_anulacion="DANIO",
                anulada_por_id=10,
            ),
            Venta(
                codigo_comprobante="ADM-ACT-1",
                feria_id=f_rentable.id,
                cajero_id=10,
                subtotal=Decimal("50.00"),
                descuento_promo=Decimal("0.00"),
                total=Decimal("50.00"),
                monto_recibido=Decimal("50.00"),
                vuelto=Decimal("0.00"),
                estado="ACTIVA",
            ),
        ]
    )
    db.session.commit()
    return f_rentable.id, f_baja.id


def test_vista_admin_2_rentabilidad_comparativa_y_desglose_gastos(
    app, client, clean_ops_db, make_auth_headers
):
    h_admin = make_auth_headers(rol="ADMIN", user_id=1, email="admin@negocio.bo")

    with app.app_context():
        f_rentable_id, _f_baja_id = _seed_datos_admin()

    resp = client.get("/api/admin/rentabilidad-ferias?sort=porcentaje_margen&order=desc", headers=h_admin)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["meta"]["total_items"] == 2
    assert body["items"][0]["feria_id"] == f_rentable_id
    assert body["items"][0]["recomendada_volver"] is True
    assert body["resumen"] == {
        "total_ferias_liquidadas": 2,
        "ferias_recomendadas": 1,
        "total_ventas": "3000.00",
        "total_gastos": "1900.00",
        "ganancia_neta_total": "1100.00",
        "fondo_comun_total": "50.00",
    }

    # Desglose de los 8 rubros de gasto
    desglose = {d["codigo"]: d["total_monto"] for d in body["desglose_gastos_por_rubro"]}
    assert len(desglose) == 8
    assert desglose["STAND"] == "1500.00"
    assert desglose["TRANSPORTE"] == "400.00"
    assert desglose["BOLSAS"] == "0.00"

    # Filtro recomendada_volver=true
    solo_rec = client.get("/api/admin/rentabilidad-ferias?recomendada_volver=true", headers=h_admin)
    assert solo_rec.status_code == 200
    assert solo_rec.get_json()["meta"]["total_items"] == 1
    assert solo_rec.get_json()["items"][0]["feria_id"] == f_rentable_id


def test_vista_admin_3_auditoria_caja_y_anulaciones(
    app, client, clean_ops_db, make_auth_headers
):
    h_admin = make_auth_headers(rol="ADMIN", user_id=1, email="admin@negocio.bo")

    with app.app_context():
        _seed_datos_admin()

    # 1. Auditoría de cierres de caja
    caja = client.get("/api/admin/auditoria-caja?solo_con_diferencia=true", headers=h_admin)
    assert caja.status_code == 200
    c_body = caja.get_json()
    assert c_body["meta"]["total_items"] == 1
    assert c_body["items"][0]["diferencia"] == "-20.00"
    assert c_body["items"][0]["cuadra"] is False
    assert c_body["items"][0]["responsable"]["nombre"] == "Leonardo"
    assert c_body["resumen"]["faltante_total"] == "-20.00"

    # 2. Auditoría de anulaciones y cambios (excluye ventas ACTIVA)
    anul = client.get("/api/admin/auditoria-anulaciones", headers=h_admin)
    assert anul.status_code == 200
    a_body = anul.get_json()
    assert a_body["meta"]["total_items"] == 2
    assert a_body["resumen"] == {
        "total_registros": 2,
        "total_anuladas": 1,
        "total_cambiadas": 1,
        "monto_anulado_total": "25.00",
    }

    # Filtro por motivo=DANIO
    solo_danio = client.get("/api/admin/auditoria-anulaciones?motivo=DANIO", headers=h_admin)
    assert solo_danio.status_code == 200
    assert solo_danio.get_json()["meta"]["total_items"] == 1
    assert solo_danio.get_json()["items"][0]["estado"] == "CAMBIADA"


def test_rutas_admin_flask_rechazan_401_y_403_a_otros_roles(client, clean_ops_db, make_auth_headers):
    rutas = [
        "/api/admin/rentabilidad-ferias",
        "/api/admin/auditoria-caja",
        "/api/admin/auditoria-anulaciones",
    ]
    otros_roles = [
        make_auth_headers(rol="CAJERA", user_id=10),
        make_auth_headers(rol="PRODUCTOR", user_id=11),
        make_auth_headers(rol="GESTOR_INVENTARIO", user_id=12),
        make_auth_headers(rol="CLIENTE", user_id=20),
    ]

    for ruta in rutas:
        assert client.get(ruta).status_code == 401
        for headers in otros_roles:
            resp = client.get(ruta, headers=headers)
            assert resp.status_code == 403
            assert resp.get_json()["error"]["codigo"] == "ROL_NO_AUTORIZADO"