from typing import Optional

from django.db.models import F

from apps.catalogo.dtos import CatalogoPublicoFilterDTO, DisenoFilterDTO
from apps.catalogo.models import CategoriaProducto, ConsentimientoDiseno, Diseno
from apps.identidad.models import Usuario
from common.pagination import PaginationParams


class CatalogoRepository:
    def get_categoria_by_id(self, categoria_id: int) -> Optional[CategoriaProducto]:
        return CategoriaProducto.objects.filter(id=categoria_id).first()

    def get_usuario_activo_by_id(self, user_id: int) -> Optional[Usuario]:
        return Usuario.objects.select_related("rol").filter(id=user_id, activo=True).first()

    def get_diseno_by_id(self, diseno_id: int) -> Optional[Diseno]:
        return Diseno.objects.select_related("categoria", "autor").filter(id=diseno_id).first()

    def list_disenos_internos(
        self,
        filters: DisenoFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Diseno], int]:
        qs = Diseno.objects.select_related("categoria", "autor")

        if filters.activo is not None:
            qs = qs.filter(activo=filters.activo)
        if filters.autor_id is not None:
            qs = qs.filter(autor_id=filters.autor_id)
        if filters.categoria_id is not None:
            qs = qs.filter(categoria_id=filters.categoria_id)
        if filters.tipo_demanda is not None:
            qs = qs.filter(tipo_demanda=filters.tipo_demanda)
        if filters.bajo_minimo is True:
            qs = qs.filter(stock_actual__lt=F("stock_minimo"))
        elif filters.bajo_minimo is False:
            qs = qs.filter(stock_actual__gte=F("stock_minimo"))
        if filters.q:
            qs = qs.filter(titulo__icontains=filters.q)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total

    def list_catalogo_publico(
        self,
        filters: CatalogoPublicoFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Diseno], int]:
        qs = Diseno.objects.select_related("categoria", "autor").filter(activo=True)

        if filters.categoria:
            if filters.categoria.isdigit():
                qs = qs.filter(categoria_id=int(filters.categoria))
            else:
                qs = qs.filter(categoria__codigo=filters.categoria)
        if filters.q:
            qs = qs.filter(titulo__icontains=filters.q)
        if filters.solo_disponibles:
            qs = qs.filter(stock_actual__gt=F("stock_reservado"))

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total

    def create_diseno(
        self,
        *,
        titulo: str,
        categoria: CategoriaProducto,
        autor_id: int,
        tipo_demanda: str,
        stock_actual: int,
        stock_minimo: int,
        es_pieza_clave: bool,
        imagen=None,
    ) -> Diseno:
        diseno = Diseno.objects.create(
            titulo=titulo,
            categoria=categoria,
            autor_id=autor_id,
            tipo_demanda=tipo_demanda,
            stock_actual=stock_actual,
            stock_minimo=stock_minimo,
            es_pieza_clave=es_pieza_clave,
            imagen=imagen,
            activo=True,
        )
        return self.get_diseno_by_id(diseno.id)

    def save_diseno(self, diseno: Diseno) -> Diseno:
        diseno.save()
        return self.get_diseno_by_id(diseno.id)

    def has_active_consent(self, diseno_id: int, beneficiario_id: int) -> bool:
        return ConsentimientoDiseno.objects.filter(
            diseno_id=diseno_id,
            beneficiario_id=beneficiario_id,
            activo=True,
        ).exists()

    def get_consent_by_id(self, diseno_id: int, consentimiento_id: int) -> Optional[ConsentimientoDiseno]:
        return (
            ConsentimientoDiseno.objects.select_related("beneficiario")
            .filter(id=consentimiento_id, diseno_id=diseno_id)
            .first()
        )

    def list_consents_for_diseno(self, diseno_id: int) -> list[ConsentimientoDiseno]:
        return list(
            ConsentimientoDiseno.objects.select_related("beneficiario")
            .filter(diseno_id=diseno_id)
            .order_by("-otorgado_en")
        )

    def create_consent(
        self,
        *,
        diseno_id: int,
        otorgado_por_id: int,
        beneficiario_id: int,
    ) -> ConsentimientoDiseno:
        consent = ConsentimientoDiseno.objects.create(
            diseno_id=diseno_id,
            otorgado_por_id=otorgado_por_id,
            beneficiario_id=beneficiario_id,
            activo=True,
        )
        return self.get_consent_by_id(diseno_id, consent.id)

    def save_consent(self, consentimiento: ConsentimientoDiseno) -> ConsentimientoDiseno:
        consentimiento.save()
        return consentimiento
    def list_categorias(self) -> list[CategoriaProducto]:
        return list(CategoriaProducto.objects.all().order_by("id"))

    def save_categoria(self, categoria: CategoriaProducto) -> CategoriaProducto:
        categoria.save(update_fields=["precio_unitario"])
        return categoria