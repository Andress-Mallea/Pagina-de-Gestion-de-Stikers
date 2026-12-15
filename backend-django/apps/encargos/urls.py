from django.urls import path

from apps.encargos import views

urlpatterns = [
    path("mis-encargos/", views.mis_encargos_collection_view, name="mis-encargos"),
    path("mis-encargos/<int:encargo_id>/", views.mi_encargo_detail_view, name="mi-encargo-detail"),
    path("encargos/", views.encargos_collection_view, name="encargos-collection"),
    path("encargos/<int:encargo_id>/estado/", views.encargo_estado_view, name="encargo-estado"),
    path("encargos/<int:encargo_id>/cancelar/", views.encargo_cancelar_view, name="encargo-cancelar"),
]