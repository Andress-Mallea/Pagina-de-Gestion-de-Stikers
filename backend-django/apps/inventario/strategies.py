from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from common.errors import BusinessRuleError
from common.rules_config import (
    MERMA_CATEGORIAS_CON_DESCUENTO,
    MERMA_CATEGORIAS_SOLO_PERDIDA,
    MERMA_CATEGORIAS_STICKER,
    MERMA_PIN_LLAVERO_MAX_DESCUENTO_PCT,
    MERMA_STICKER_PRECIO_FIJO_BS,
)

RN11_MENSAJE = "Un arte dañado no puede venderse con descuento ni excederse el 80% en pines/llaveros."


@dataclass(frozen=True)
class MermaEvaluacion:
    tipo_resolucion: str
    descuento_porcentaje: Optional[Decimal]
    precio_liquidacion: Decimal


class MermaStrategy(ABC):
    """Contrato Strategy para validar y valorizar mermas según la categoría del diseño (RN-11)."""

    @abstractmethod
    def evaluar(
        self,
        *,
        tipo_resolucion: str,
        precio_unitario: Decimal,
        descuento_porcentaje: Optional[Decimal],
    ) -> MermaEvaluacion:
        raise NotImplementedError


class StickerMermaStrategy(MermaStrategy):
    """Stickers defectuosos: vendibles a precio fijo Bs 1; no vendibles -> baja como vendido."""

    def evaluar(
        self,
        *,
        tipo_resolucion: str,
        precio_unitario: Decimal,
        descuento_porcentaje: Optional[Decimal],
    ) -> MermaEvaluacion:
        if tipo_resolucion == "PRECIO_BS1":
            return MermaEvaluacion(
                tipo_resolucion="PRECIO_BS1",
                descuento_porcentaje=None,
                precio_liquidacion=MERMA_STICKER_PRECIO_FIJO_BS,
            )
        if tipo_resolucion == "BAJA_VENDIDO":
            return MermaEvaluacion(
                tipo_resolucion="BAJA_VENDIDO",
                descuento_porcentaje=None,
                precio_liquidacion=Decimal("0.00"),
            )
        raise BusinessRuleError(
            mensaje=RN11_MENSAJE,
            codigo="MERMA_NO_VENDIBLE",
            campo="tipo_resolucion",
        )


class PinLlaveroMermaStrategy(MermaStrategy):
    """Pines y llaveros defectuosos: vendibles hasta 80% de descuento o pérdida total."""

    def evaluar(
        self,
        *,
        tipo_resolucion: str,
        precio_unitario: Decimal,
        descuento_porcentaje: Optional[Decimal],
    ) -> MermaEvaluacion:
        if tipo_resolucion == "PERDIDA":
            return MermaEvaluacion(
                tipo_resolucion="PERDIDA",
                descuento_porcentaje=None,
                precio_liquidacion=Decimal("0.00"),
            )
        if tipo_resolucion != "DESCUENTO":
            raise BusinessRuleError(
                mensaje=RN11_MENSAJE,
                codigo="MERMA_NO_VENDIBLE",
                campo="tipo_resolucion",
            )
        if (
            descuento_porcentaje is None
            or descuento_porcentaje <= Decimal("0.00")
            or descuento_porcentaje > MERMA_PIN_LLAVERO_MAX_DESCUENTO_PCT
        ):
            raise BusinessRuleError(
                mensaje=RN11_MENSAJE,
                codigo="MERMA_NO_VENDIBLE",
                campo="tipo_resolucion",
            )

        factor = (Decimal("100.00") - descuento_porcentaje) / Decimal("100.00")
        precio_final = (precio_unitario * factor).quantize(Decimal("0.01"))
        return MermaEvaluacion(
            tipo_resolucion="DESCUENTO",
            descuento_porcentaje=descuento_porcentaje,
            precio_liquidacion=precio_final,
        )


class ArteMermaStrategy(MermaStrategy):
    """Artes dañados: prohibido vender con descuento; solo admite resolución PERDIDA."""

    def evaluar(
        self,
        *,
        tipo_resolucion: str,
        precio_unitario: Decimal,
        descuento_porcentaje: Optional[Decimal],
    ) -> MermaEvaluacion:
        if tipo_resolucion != "PERDIDA":
            raise BusinessRuleError(
                mensaje=RN11_MENSAJE,
                codigo="MERMA_NO_VENDIBLE",
                campo="tipo_resolucion",
            )
        return MermaEvaluacion(
            tipo_resolucion="PERDIDA",
            descuento_porcentaje=None,
            precio_liquidacion=Decimal("0.00"),
        )


class PaqueteMermaStrategy(MermaStrategy):
    """Paquetes temáticos dañados: baja como vendido o pérdida total."""

    def evaluar(
        self,
        *,
        tipo_resolucion: str,
        precio_unitario: Decimal,
        descuento_porcentaje: Optional[Decimal],
    ) -> MermaEvaluacion:
        if tipo_resolucion not in ("PERDIDA", "BAJA_VENDIDO"):
            raise BusinessRuleError(
                mensaje=RN11_MENSAJE,
                codigo="MERMA_NO_VENDIBLE",
                campo="tipo_resolucion",
            )
        return MermaEvaluacion(
            tipo_resolucion=tipo_resolucion,
            descuento_porcentaje=None,
            precio_liquidacion=Decimal("0.00"),
        )


def resolve_merma_strategy(categoria_codigo: str) -> MermaStrategy:
    if categoria_codigo in MERMA_CATEGORIAS_STICKER:
        return StickerMermaStrategy()
    if categoria_codigo in MERMA_CATEGORIAS_CON_DESCUENTO:
        return PinLlaveroMermaStrategy()
    if categoria_codigo in MERMA_CATEGORIAS_SOLO_PERDIDA:
        return ArteMermaStrategy()
    return PaqueteMermaStrategy()