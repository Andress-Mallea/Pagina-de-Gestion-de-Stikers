from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.common.errors import BusinessRuleError
from app.extensions import db
from app.models import Feria, TipoGasto, Venta
from app.services.finanzas_service import calcular_liquidacion_feria


def _crear_feria_en_estado(estado: str = "VENTAS_CERRADAS", nombre: str = "Feria Arte") -> int:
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


def _insertar_venta(feria_id: int, codigo: str, total: Decimal, cajero_id: int = 10, estado: str = "ACTIVA") -> None:
    venta = Venta(
        codigo_comprobante=codigo,
        feria_id=feria_id,
        cajero_id=cajero_id,
        subtotal=total,
        descuento_promo=Decimal("0.00"),
        total=total,
        monto_recibido=total,
        vuelto=Decimal("0.00"),
        estado=estado,
    )
    db.session.add(venta)
    db.session.commit()


def test_rn08_calcula_reparto_por_los_tres_tramos():
    # Tramo 1: ventas > Bs 1800 -> Bs 200 por hermano (x3 = 600), sin bono comida
    tramo_alto = calcular_liquidacion_feria(Decimal("2000.00"), Decimal("500.00"))
    assert tramo_alto.ganancia_neta == Decimal("1500.00")
    assert tramo_alto.asignacion_por_hermano == Decimal("200.00")
    assert tramo_alto.bono_comida_especial == Decimal("0.00")
    assert tramo_alto.fondo_comun == Decimal("900.00")  # 1500 - (200 * 3)

    # Tramo 2: 1500 < ventas <= 1800 -> Bs 150 + bono comida especial (Bs 30-80) POR CADA HERMANO
    tramo_medio_default = calcular_liquidacion_feria(Decimal("1800.00"), Decimal("400.00"))
    assert tramo_medio_default.ganancia_neta == Decimal("1400.00")
    assert tramo_medio_default.asignacion_por_hermano == Decimal("150.00")
    assert tramo_medio_default.bono_comida_especial == Decimal("30.00")
    assert tramo_medio_default.fondo_comun == Decimal("860.00")  # 1400 - ((150 + 30) * 3)

    tramo_medio_custom = calcular_liquidacion_feria(
        Decimal("1650.00"),
        Decimal("400.00"),
        bono_comida_solicitado=Decimal("50.00"),
    )
    assert tramo_medio_custom.bono_comida_especial == Decimal("50.00")
    assert tramo_medio_custom.fondo_comun == Decimal("650.00")  # 1250 - ((150 + 50) * 3)

    # Bono fuera del rango Bs 30..80 -> 422
    with pytest.raises(BusinessRuleError) as exc_bono:
        calcular_liquidacion_feria(Decimal("1650.00"), Decimal("400.00"), bono_comida_solicitado=Decimal("90.00"))
    assert exc_bono.value.codigo == "BONO_COMIDA_FUERA_DE_RANGO"

    # Tramo 3: ventas <= Bs 1500 -> Bs 150 por hermano (x3 = 450), sin bono comida
    tramo_bajo = calcular_liquidacion_feria(Decimal("1500.00"), Decimal("300.00"))
    assert tramo_bajo.ganancia_neta == Decimal("1200.00")
    assert tramo_bajo.asignacion_por_hermano == Decimal("150.00")
    assert tramo_bajo.bono_comida_especial == Decimal("0.00")
    assert tramo_bajo.fondo_comun == Decimal("750.00")  # 1200 - (150 * 3)


def test_rn09_evalua_umbral_rentabilidad_20_porciento():
    # Ejemplo exacto de E2: gasto Bs 1000 -> necesita vender MAS de Bs 1200
    en_el_borde = calcular_liquidacion_feria(Decimal("1200.00"), Decimal("1000.00"))
    assert en_el_borde.porcentaje_margen == Decimal("20.00")
    assert en_el_borde.recomendada_volver is False

    supera_umbral = calcular_liquidacion_feria(Decimal("1250.00"), Decimal("1000.00"))
    assert supera_umbral.porcentaje_margen == Decimal("25.00")
    assert supera_umbral.recomendada_volver is True

    por_debajo = calcular_liquidacion_feria(Decimal("1100.00"), Decimal("1000.00"))
    assert por_debajo.porcentaje_margen == Decimal("10.00")
    assert por_debajo.recomendada_volver is False


def test_flujo_http_gastos_liquidacion_y_bloqueos(app, client, clean_ops_db, make_auth_headers):
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)
    h_prod = make_auth_headers(rol="PRODUCTOR", user_id=11)

    # Verifica los 8 rubros de gasto de E2
    tipos_resp = client.get("/api/tipos-gasto", headers=h_cajera)
    assert tipos_resp.status_code == 200
    tipos = tipos_resp.get_json()["items"]
    assert len(tipos) == 8
    stand_id = next(t["id"] for t in tipos if t["codigo"] == "STAND")
    transporte_id = next(t["id"] for t in tipos if t["codigo"] == "TRANSPORTE")

    with app.app_context():
        feria_id = _crear_feria_en_estado("EN_CURSO")
        # Venta activa de 1700 y venta anulada de 500 (la anulada no debe sumar en RN-08)
        _insertar_venta(feria_id, "COMP-001", Decimal("1700.00"), cajero_id=10, estado="ACTIVA")
        _insertar_venta(feria_id, "COMP-002", Decimal("500.00"), cajero_id=10, estado="ANULADA")

    # PRODUCTOR no puede registrar gastos -> 403
    assert (
        client.post(
            f"/api/ferias/{feria_id}/gastos",
            json={"tipo_gasto_id": stand_id, "monto": "600.00", "descripcion": "Stand 2 días"},
            headers=h_prod,
        ).status_code
        == 403
    )

    # CAJERA registra gastos
    g1 = client.post(
        f"/api/ferias/{feria_id}/gastos",
        json={"tipo_gasto_id": stand_id, "monto": "600.00", "descripcion": "Stand 2 días"},
        headers=h_cajera,
    )
    g2 = client.post(
        f"/api/ferias/{feria_id}/gastos",
        json={"tipo_gasto_id": transporte_id, "monto": "400.00", "descripcion": "Taxis ida y vuelta"},
        headers=h_cajera,
    )
    assert g1.status_code == 201 and g2.status_code == 201

    # No se puede liquidar mientras sigue EN_CURSO (RN-03) -> 422
    liq_temprana = client.post(f"/api/ferias/{feria_id}/liquidar", json={}, headers=h_cajera)
    assert liq_temprana.status_code == 422
    assert liq_temprana.get_json()["error"]["codigo"] == "TRANSICION_FERIA_INVALIDA"

    # Cierra ventas y liquida con bono comida Bs 40 por hermano
    assert client.patch(f"/api/ferias/{feria_id}/estado", json={"estado": "VENTAS_CERRADAS"}, headers=h_cajera).status_code == 200
    liq_ok = client.post(
        f"/api/ferias/{feria_id}/liquidar",
        json={"bono_comida_especial": "40.00"},
        headers=h_cajera,
    )
    assert liq_ok.status_code == 200
    body = liq_ok.get_json()
    assert body["total_ventas"] == "1700.00"
    assert body["total_gastos"] == "1000.00"
    assert body["ganancia_neta"] == "700.00"
    assert body["asignacion_por_hermano"] == "150.00"
    assert body["bono_comida_especial"] == "40.00"
    assert body["total_por_hermano"] == "190.00"
    assert body["total_reparto_personal"] == "570.00"  # 190 * 3
    assert body["fondo_comun"] == "130.00"  # 700 - 570
    assert body["porcentaje_margen"] == "70.00"
    assert body["recomendada_volver"] is True

    # Doble liquidación -> 409 Conflict
    liq_dup = client.post(f"/api/ferias/{feria_id}/liquidar", json={}, headers=h_cajera)
    assert liq_dup.status_code == 409

    # Registrar gasto tras liquidar -> 422
    g_post = client.post(
        f"/api/ferias/{feria_id}/gastos",
        json={"tipo_gasto_id": stand_id, "monto": "50.00", "descripcion": "Tardío"},
        headers=h_cajera,
    )
    assert g_post.status_code == 422


def test_cierre_caja_registra_diferencia_contra_ventas_activas(app, client, clean_ops_db, make_auth_headers):
    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria_id = _crear_feria_en_estado("VENTAS_CERRADAS")
        _insertar_venta(feria_id, "COMP-100", Decimal("250.00"), cajero_id=10, estado="ACTIVA")
        _insertar_venta(feria_id, "COMP-101", Decimal("100.00"), cajero_id=10, estado="ACTIVA")

    cierre = client.post(
        f"/api/ferias/{feria_id}/cierres-caja",
        json={"efectivo_contado": "335.00"},
        headers=h_cajera,
    )
    assert cierre.status_code == 201
    data = cierre.get_json()
    assert data["ventas_registradas_snapshot"] == "350.00"
    assert data["efectivo_contado"] == "335.00"
    assert data["diferencia"] == "-15.00"
def test_liquidacion_usa_ultimo_cierre_de_caja_como_base_de_ingresos(
    app, client, clean_ops_db, make_auth_headers
):
    from datetime import date, datetime, timezone
    from decimal import Decimal
    from app.extensions import db
    from app.models import CierreCaja, Feria, GastoFeria, TipoGasto, Venta

    h_cajera = make_auth_headers(rol="CAJERA", user_id=10)

    with app.app_context():
        feria = Feria(
            nombre="Feria Liquidacion Desde Cierre",
            ciudad="Santa Cruz",
            fecha_inicio=date(2027, 6, 10),
            fecha_fin=date(2027, 6, 11),
            cierre_dia_1=datetime(2027, 6, 10, 22, 0, tzinfo=timezone.utc),
            estado="VENTAS_CERRADAS",
        )
        db.session.add(feria)
        db.session.flush()

        stand = db.session.query(TipoGasto).filter_by(codigo="STAND").one()
        db.session.add(
            GastoFeria(
                feria_id=feria.id,
                tipo_gasto_id=stand.id,
                registrado_por_id=10,
                monto=Decimal("1000.00"),
                descripcion="Stand",
            )
        )
        # POS registra Bs 1400 (tramo <= 1500 -> Bs 150/hermano), pero el último cierre declara Bs 1900 (tramo > 1800 -> Bs 200/hermano)
        db.session.add(
            Venta(
                codigo_comprobante="LIQ-POS-1",
                feria_id=feria.id,
                cajero_id=10,
                subtotal=Decimal("1400.00"),
                descuento_promo=Decimal("0.00"),
                total=Decimal("1400.00"),
                monto_recibido=Decimal("1400.00"),
                vuelto=Decimal("0.00"),
                estado="ACTIVA",
            )
        )
        db.session.add_all(
            [
                CierreCaja(
                    feria_id=feria.id,
                    responsable_id=10,
                    efectivo_contado=Decimal("1400.00"),
                    ventas_registradas_snapshot=Decimal("1400.00"),
                    diferencia=Decimal("0.00"),
                ),
                CierreCaja(
                    feria_id=feria.id,
                    responsable_id=10,
                    efectivo_contado=Decimal("1900.00"),
                    ventas_registradas_snapshot=Decimal("1400.00"),
                    diferencia=Decimal("500.00"),
                ),
            ]
        )
        db.session.commit()
        feria_id = feria.id

    resp = client.post(
        f"/api/ferias/{feria_id}/liquidar",
        json={"bono_comida_especial": "0.00"},
        headers=h_cajera,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["total_ventas"] == "1900.00"
    assert body["total_gastos"] == "1000.00"
    assert body["ganancia_neta"] == "900.00"
    assert body["porcentaje_margen"] == "90.00"
    assert body["recomendada_volver"] is True
    assert body["asignacion_por_hermano"] == "200.00"
    assert body["fondo_comun"] == "300.00"