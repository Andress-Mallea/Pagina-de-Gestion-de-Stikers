"""
Parámetros centralizados de reglas de negocio gestionadas por Flask (REGLAS.md).
Si cambia un plazo, porcentaje, tramo o precio de promo, se modifica solo aquí.
"""
from decimal import Decimal

# RN-03: Máquina de estados de la feria
FERIA_TRANSICIONES_VALIDAS: dict[str, str] = {
    "POSTULADA": "CONFIRMADA",
    "CONFIRMADA": "EN_CURSO",
    "EN_CURSO": "VENTAS_CERRADAS",
    "VENTAS_CERRADAS": "LIQUIDADA",
}
FERIA_ESTADOS_PERMITE_VENTAS = frozenset({"EN_CURSO", "VENTAS_CERRADAS"})

# RN-04: Ventana de anulación y cambio de ventas
FERIA_ESTADOS_PERMITE_ANULACION = frozenset({"EN_CURSO"})
MOTIVOS_ANULACION_VALIDOS = frozenset({"ARREPENTIMIENTO", "DANIO"})
FERIA_ESTADOS_PERMITE_RESERVA = frozenset(
    {"POSTULADA", "CONFIRMADA", "EN_CURSO", "VENTAS_CERRADAS"}
)
# RN-05: Promo automática 5 stickers x Bs 15 sin paquetes
PROMO_BLOQUE_CANTIDAD = 5
PROMO_BLOQUE_PRECIO_BS = Decimal("15.00")
CATEGORIAS_PROMO_5X15 = frozenset({"STICKER_REGULAR", "STICKER_CHIQUITO"})
CATEGORIAS_EXCLUIDAS_PROMO = frozenset({"PAQUETE_6", "PAQUETE_10"})

# RN-06: Sticker promocional con arte grande
CATEGORIA_ARTE_GRANDE = "ARTE_GRANDE"
STICKER_REGALO_COSTO_BS = Decimal("0.00")

# RN-08: Reparto personal por tramos al liquidar
NUMERO_HERMANOS = 3
TRAMO_VENTAS_ALTO_BS = Decimal("1800.00")
TRAMO_VENTAS_MEDIO_BS = Decimal("1500.00")
ASIGNACION_HERMANO_ALTA_BS = Decimal("200.00")
ASIGNACION_HERMANO_BASE_BS = Decimal("150.00")
BONO_COMIDA_ESPECIAL_MIN_BS = Decimal("30.00")
BONO_COMIDA_ESPECIAL_MAX_BS = Decimal("80.00")
BONO_COMIDA_ESPECIAL_DEFAULT_BS = Decimal("30.00")

# RN-09: Umbral de rentabilidad de feria (+20%)
MARGEN_MINIMO_RENTABILIDAD = Decimal("0.20")

# RN-10: TTL de reserva sin pago (90 min, tope cierre Día 1)
RESERVA_IMPAGA_TTL_MINUTOS = 90