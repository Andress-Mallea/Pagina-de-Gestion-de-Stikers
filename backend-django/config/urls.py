from django.conf import settings
from django.conf.urls.static import static
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_schema();")
        schema = cursor.fetchone()[0]
    return JsonResponse({"status": "ok", "service": "django", "schema": schema})


urlpatterns = [
    path("api/health/", health_check, name="health-check"),
    path("api/auth/", include("apps.identidad.urls")),
    path("api/admin/", include("apps.admin_panel.urls")),
    path("api/", include("apps.catalogo.urls")),
    path("api/", include("apps.produccion.urls")),
    path("api/", include("apps.inventario.urls")),
    path("api/", include("apps.encargos.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)