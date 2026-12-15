from django.urls import path

from apps.inventario import views

urlpatterns = [
    path("ferias/<int:feria_id>/conteos/", views.conteos_collection_view, name="conteos-collection"),
    path("ferias/<int:feria_id>/conteos/<int:conteo_id>/", views.conteo_detail_view, name="conteo-detail"),
    path("mermas/", views.mermas_collection_view, name="mermas-collection"),
    path(
        "internal/inventario/movimientos/",
        views.internal_stock_movement_view,
        name="internal-stock-movement",
    ),
]