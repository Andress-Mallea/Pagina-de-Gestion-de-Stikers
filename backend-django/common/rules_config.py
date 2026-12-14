"""
Parámetros centralizados de reglas de negocio gestionadas por Django (REGLAS.md).
Cualquier cambio de plazo, límite, descuento o etiqueta prohibida se modifica solo aquí.
"""
from decimal import Decimal

# RN-02: Plazos mínimos (en días previos a la feria) por categoría de producto
PLAZO_PROVEEDOR_DIAS: dict[str, int] = {
    "PIN": 30,
    "LLAVERO": 30,
    "ARTE_GRANDE": 7,
}

# RN-07: Stock mínimo y límites de lote por tipo de demanda
LOTES_LIMITES: dict[str, dict[str, int]] = {
    "REGULAR": {
        "stock_minimo": 6,
        "max_lote": 9,
    },
    "FAVORITO": {
        "stock_minimo": 9,
        "stock_minimo_pieza_clave": 15,
        "stock_objetivo_pieza_clave": 20,
        "max_lote": 30,
    },
}

# RN-11: Políticas de merma por categoría
MERMA_STICKER_PRECIO_FIJO_BS = Decimal("1.00")
MERMA_PIN_LLAVERO_MAX_DESCUENTO_PCT = Decimal("80.00")
MERMA_CATEGORIAS_STICKER = frozenset({"STICKER_REGULAR", "STICKER_CHIQUITO"})
MERMA_CATEGORIAS_CON_DESCUENTO = frozenset({"PIN", "LLAVERO"})
MERMA_CATEGORIAS_SOLO_PERDIDA = frozenset({"ARTE_GRANDE"})

# RN-12: Etiquetas de contenido prohibidas en encargos personalizados
ETIQUETAS_CONTENIDO_PROHIBIDAS = frozenset({"NSFW", "IMPUDICO", "VIOLENTO"})