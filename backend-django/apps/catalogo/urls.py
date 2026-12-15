from django.urls import path

from apps.catalogo import views

urlpatterns = [
    path("catalogo/", views.catalogo_publico_view, name="catalogo-publico"),
    path("disenos/", views.disenos_collection_view, name="disenos-collection"),
    path("disenos/<int:diseno_id>/", views.diseno_detail_view, name="diseno-detail"),
    path(
        "disenos/<int:diseno_id>/consentimientos/",
        views.consentimientos_collection_view,
        name="consentimientos-collection",
    ),
    path(
        "disenos/<int:diseno_id>/consentimientos/<int:consentimiento_id>/",
        views.consentimiento_detail_view,
        name="consentimiento-detail",
    ),
]