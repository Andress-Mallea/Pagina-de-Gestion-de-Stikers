from dataclasses import dataclass
from math import ceil
from typing import Callable, Iterable, Sequence
from common.errors import ValidationError

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class PaginationParams:
    page: int
    page_size: int
    sort: str
    order: str

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def orm_order_by(self) -> str:
        return f"-{self.sort}" if self.order == "desc" else self.sort


def parse_pagination(
    query_params,
    allowed_sorts: Sequence[str],
    default_sort: str = "id",
    default_order: str = "desc",
) -> PaginationParams:
    try:
        page = int(query_params.get("page", DEFAULT_PAGE))
        page_size = int(query_params.get("page_size", DEFAULT_PAGE_SIZE))
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            mensaje="Los parámetros page y page_size deben ser enteros.",
            codigo="PAGINACION_INVALIDA",
            campo="page",
        ) from exc

    if page < 1:
        raise ValidationError("El parámetro page debe ser mayor o igual a 1.", "PAGINACION_INVALIDA", "page")
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise ValidationError(
            f"El parámetro page_size debe estar entre 1 y {MAX_PAGE_SIZE}.",
            "PAGINACION_INVALIDA",
            "page_size",
        )

    sort = query_params.get("sort", default_sort)
    if sort not in allowed_sorts:
        raise ValidationError(
            f"Campo de ordenamiento no permitido: {sort}.",
            "ORDEN_INVALIDO",
            "sort",
        )

    order = query_params.get("order", default_order).lower()
    if order not in ("asc", "desc"):
        raise ValidationError("El parámetro order debe ser 'asc' o 'desc'.", "ORDEN_INVALIDO", "order")

    return PaginationParams(page=page, page_size=page_size, sort=sort, order=order)


def build_paginated_response(
    items: Iterable,
    total_items: int,
    params: PaginationParams,
    serializer: Callable,
) -> dict:
    total_pages = ceil(total_items / params.page_size) if total_items > 0 else 0
    return {
        "items": [serializer(item) for item in items],
        "meta": {
            "page": params.page,
            "page_size": params.page_size,
            "total_items": total_items,
            "total_pages": total_pages,
            "sort": params.sort,
            "order": params.order,
        },
    }