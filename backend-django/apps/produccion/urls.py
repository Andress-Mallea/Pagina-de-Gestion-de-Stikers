from django.urls import path

from apps.produccion import views

urlpatterns = [
    path("pedidos-proveedor/", views.pedidos_proveedor_view, name="pedidos-proveedor"),
    path("lotes-impresion/", views.lotes_impresion_view, name="lotes-impresion"),
    path("inventario/alertas/", views.alertas_stock_view, name="inventario-alertas"),
]