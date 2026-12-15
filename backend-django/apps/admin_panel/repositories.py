from collections import defaultdict
from typing import Optional

from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Greatest

from apps.admin_panel.dtos import AdminInventarioFilterDTO, AdminUsuarioFilterDTO
from apps.catalogo.models import Diseno
from apps.identidad.models import IdentidadOAuth, Rol, Usuario
from apps.inventario.models import ConteoFeria, Merma
from common.pagination import PaginationParams


class AdminPanelRepository:
    def _build_inventario_queryset(self, filters: AdminInventarioFilterDTO):
        vendidas_subq = (
            ConteoFeria.objects.filter(
                diseno_id=OuterRef("pk"),
                cantidad_final__isnull=False,
            )
            .values("diseno_id")
            .annotate(
                total=Sum(F("cantidad_inicial") + F("reimpresiones_intermedias") - F("cantidad_final"))
            )
            .values("total")
        )

        mermas_subq = (
            Merma.objects.filter(diseno_id=OuterRef("pk"))
            .values("diseno_id")
            .annotate(total=Sum("cantidad"))
            .values("total")
        )

        qs = Diseno.objects.select_related("categoria", "autor").annotate(
            unidades_vendidas=Coalesce(Subquery(vendidas_subq, output_field=IntegerField()), Value(0)),
            unidades_merma=Coalesce(Subquery(mermas_subq, output_field=IntegerField()), Value(0)),
            deficit=Greatest(F("stock_minimo") - F("stock_actual"), Value(0)),
        )

        if filters.activo is not None:
            qs = qs.filter(activo=filters.activo)
        if filters.categoria_id is not None:
            qs = qs.filter(categoria_id=filters.categoria_id)
        if filters.autor_id is not None:
            qs = qs.filter(autor_id=filters.autor_id)
        if filters.tipo_demanda is not None:
            qs = qs.filter(tipo_demanda=filters.tipo_demanda)
        if filters.bajo_minimo is True:
            qs = qs.filter(stock_actual__lt=F("stock_minimo"))
        elif filters.bajo_minimo is False:
            qs = qs.filter(stock_actual__gte=F("stock_minimo"))
        if filters.q:
            qs = qs.filter(titulo__icontains=filters.q)

        return qs

    def list_inventario_ranking(
        self,
        filters: AdminInventarioFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Diseno], int, dict]:
        qs = self._build_inventario_queryset(filters)

        agregados = qs.aggregate(
            total_disenos=Count("id"),
            disenos_bajo_minimo=Count("id", filter=Q(stock_actual__lt=F("stock_minimo"))),
            stock_actual_total=Coalesce(Sum("stock_actual"), Value(0)),
            stock_reservado_total=Coalesce(Sum("stock_reservado"), Value(0)),
            unidades_vendidas_total=Coalesce(Sum("unidades_vendidas"), Value(0)),
            unidades_merma_total=Coalesce(Sum("unidades_merma"), Value(0)),
        )
        total = int(agregados["total_disenos"])

        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        resumen = {
            "total_disenos": total,
            "disenos_bajo_minimo": int(agregados["disenos_bajo_minimo"]),
            "stock_actual_total": int(agregados["stock_actual_total"]),
            "stock_reservado_total": int(agregados["stock_reservado_total"]),
            "unidades_vendidas_total": int(agregados["unidades_vendidas_total"]),
            "unidades_merma_total": int(agregados["unidades_merma_total"]),
        }
        return items, total, resumen

    def list_roles(self) -> list[Rol]:
        return list(Rol.objects.all().order_by("id"))

    def get_rol_by_codigo(self, codigo: str) -> Optional[Rol]:
        return Rol.objects.filter(codigo=codigo).first()

    def get_usuario_by_id(self, user_id: int) -> Optional[Usuario]:
        return Usuario.objects.select_related("rol").filter(id=user_id).first()

    def list_usuarios(
        self,
        filters: AdminUsuarioFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Usuario], int, dict[int, list[str]]]:
        qs = Usuario.objects.select_related("rol")

        if filters.rol is not None:
            qs = qs.filter(rol__codigo=filters.rol)
        if filters.activo is not None:
            qs = qs.filter(activo=filters.activo)
        if filters.q:
            qs = qs.filter(Q(nombre__icontains=filters.q) | Q(email__icontains=filters.q))

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        proveedores_map = self.get_oauth_providers_map([u.id for u in items])
        return items, total, proveedores_map

    def get_oauth_providers_map(self, user_ids: list[int]) -> dict[int, list[str]]:
        result: dict[int, list[str]] = defaultdict(list)
        if not user_ids:
            return result
        rows = IdentidadOAuth.objects.filter(usuario_id__in=user_ids).values_list("usuario_id", "proveedor")
        for uid, proveedor in rows:
            result[uid].append(proveedor)
        return result

    def save_usuario_admin(self, usuario: Usuario) -> Usuario:
        usuario.save(update_fields=["rol", "activo", "token_version"])
        return self.get_usuario_by_id(usuario.id)