from django.urls import path

from apps.admin_panel import views

urlpatterns = [
    path("inventario-ranking/", views.inventario_ranking_view, name="admin-inventario-ranking"),
    path("roles/", views.roles_collection_view, name="admin-roles"),
    path("usuarios/", views.usuarios_collection_view, name="admin-usuarios"),
    path("usuarios/<int:user_id>/", views.usuario_detail_view, name="admin-usuario-detail"),
]