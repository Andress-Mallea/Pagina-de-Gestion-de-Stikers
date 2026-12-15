from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from app.rules_config import (
    CATEGORIAS_EXCLUIDAS_PROMO,
    CATEGORIAS_PROMO_5X15,
    PROMO_BLOQUE_CANTIDAD,
    PROMO_BLOQUE_PRECIO_BS,
)


@dataclass(frozen=True)
class PricingItemSpec:
    categoria_id: int
    categoria_codigo: str
    precio_unitario: Decimal
    aplica_promo_5x15: bool
    cantidad: int
    diseno_regalo_id: Optional[int] = None


@dataclass(frozen=True)
class PricedLine:
    categoria_id: int
    cantidad: int
    precio_unitario: Decimal
    subtotal_linea: Decimal
    diseno_regalo_id: Optional[int]


@dataclass(frozen=True)
class PricingResult:
    subtotal: Decimal
    descuento_promo: Decimal
    total: Decimal
    bloques_promo_aplicados: int
    modo_optimizado: bool
    lineas: tuple[PricedLine, ...]


class PricingStrategy(ABC):
    """Strategy base para el cálculo de totales y promo 5x15 (RN-05)."""

    modo_optimizado: bool = False

    @abstractmethod
    def _sort_promo_buckets(self, buckets: list[tuple[Decimal, int]]) -> list[tuple[Decimal, int]]:
        raise NotImplementedError

    def calculate(self, items: list[PricingItemSpec]) -> PricingResult:
        lineas: list[PricedLine] = []
        subtotal = Decimal("0.00")
        promo_buckets: list[tuple[Decimal, int]] = []
        subtotal_promo_candidates = Decimal("0.00")

        for item in items:
            precio = item.precio_unitario.quantize(Decimal("0.01"))
            subtotal_linea = (precio * item.cantidad).quantize(Decimal("0.01"))
            subtotal += subtotal_linea

            lineas.append(
                PricedLine(
                    categoria_id=item.categoria_id,
                    cantidad=item.cantidad,
                    precio_unitario=precio,
                    subtotal_linea=subtotal_linea,
                    diseno_regalo_id=item.diseno_regalo_id,
                )
            )

            es_elegible_promo = (
                item.aplica_promo_5x15
                and item.categoria_codigo in CATEGORIAS_PROMO_5X15
                and item.categoria_codigo not in CATEGORIAS_EXCLUIDAS_PROMO
            )
            if es_elegible_promo:
                promo_buckets.append((precio, item.cantidad))
                subtotal_promo_candidates += subtotal_linea

        total_promo_units = sum(qty for _price, qty in promo_buckets)
        num_blocks = total_promo_units // PROMO_BLOQUE_CANTIDAD
        descuento_promo = Decimal("0.00")
        bloques_aplicados = 0

        if num_blocks > 0:
            units_to_consume = num_blocks * PROMO_BLOQUE_CANTIDAD
            remainder_cost = Decimal("0.00")

            for price, qty in self._sort_promo_buckets(promo_buckets):
                consumed = min(qty, units_to_consume)
                units_to_consume -= consumed
                leftover = qty - consumed
                if leftover > 0:
                    remainder_cost += price * leftover

            promo_total = (Decimal(num_blocks) * PROMO_BLOQUE_PRECIO_BS + remainder_cost).quantize(Decimal("0.01"))
            if promo_total < subtotal_promo_candidates:
                descuento_promo = (subtotal_promo_candidates - promo_total).quantize(Decimal("0.01"))
                bloques_aplicados = num_blocks

        subtotal = subtotal.quantize(Decimal("0.01"))
        total = (subtotal - descuento_promo).quantize(Decimal("0.01"))

        return PricingResult(
            subtotal=subtotal,
            descuento_promo=descuento_promo,
            total=total,
            bloques_promo_aplicados=bloques_aplicados,
            modo_optimizado=self.modo_optimizado,
            lineas=tuple(lineas),
        )


class StandardPromo5x15Strategy(PricingStrategy):
    """
    Modo estándar en stand (E2): prioriza chiquitos dentro del bloque de 5
    para que el excedente se cobre como sticker regular.
    """

    modo_optimizado = False

    def _sort_promo_buckets(self, buckets: list[tuple[Decimal, int]]) -> list[tuple[Decimal, int]]:
        return sorted(buckets, key=lambda b: b[0])


class OptimizedPromo5x15Strategy(PricingStrategy):
    """
    Modo optimizado solicitado por cliente (E2): agrupa primero stickers regulares
    en la promo de 5xBs15 y deja los chiquitos como sobrantes (Bs 2 c/u).
    """

    modo_optimizado = True

    def _sort_promo_buckets(self, buckets: list[tuple[Decimal, int]]) -> list[tuple[Decimal, int]]:
        return sorted(buckets, key=lambda b: b[0], reverse=True)


def resolve_pricing_strategy(modo_optimizado: bool) -> PricingStrategy:
    return OptimizedPromo5x15Strategy() if modo_optimizado else StandardPromo5x15Strategy()