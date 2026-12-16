import json
from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from apps.identidad.dtos import ExchangeCodeDTO, LoginDTO, RegisterDTO
from apps.identidad.services import AuthService
from common.auth import require_roles
from common.errors import ValidationError

REFRESH_COOKIE_NAME = "refresh_token"


def get_auth_service() -> AuthService:
    return AuthService()


def _parse_json_body(request) -> dict:
    if not request.body:
        return {}
    data = json.loads(request.body.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


def _get_client_ip(request) -> str:
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def _attach_refresh_cookie(response: JsonResponse, refresh_token: str) -> JsonResponse:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.JWT_REFRESH_TTL_DAYS * 24 * 3600,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/api/auth",
    )
    return response


@require_POST
def register_view(request):
    dto = RegisterDTO.from_dict(_parse_json_body(request))
    result = get_auth_service().register(dto)
    response = JsonResponse({"usuario": result.usuario, "access_token": result.access_token}, status=201)
    return _attach_refresh_cookie(response, result.refresh_token)


@require_POST
def login_view(request):
    dto = LoginDTO.from_dict(_parse_json_body(request))
    client_ip = _get_client_ip(request)
    result = get_auth_service().login(dto, client_ip=client_ip)
    response = JsonResponse({"usuario": result.usuario, "access_token": result.access_token}, status=200)
    return _attach_refresh_cookie(response, result.refresh_token)


@require_GET
def oauth_login_view(_request, provider: str):
    url = get_auth_service().build_oauth_authorize_url(provider)
    return HttpResponseRedirect(url)


@require_GET
def oauth_callback_view(request, provider: str):
    code = request.GET.get("code", "")
    state = request.GET.get("state", "")
    exchange_code = get_auth_service().handle_oauth_callback(provider=provider, code=code, state=state)
    params = urlencode({"code": exchange_code})
    return HttpResponseRedirect(f"{settings.FRONTEND_URL.rstrip('/')}/auth/callback?{params}")


@require_POST
def oauth_exchange_view(request):
    dto = ExchangeCodeDTO.from_dict(_parse_json_body(request))
    result = get_auth_service().exchange_oauth_code(dto)
    response = JsonResponse({"usuario": result.usuario, "access_token": result.access_token}, status=200)
    return _attach_refresh_cookie(response, result.refresh_token)


@require_POST
def refresh_view(request):
    refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME, "")
    result = get_auth_service().refresh_session(refresh_token)
    response = JsonResponse({"usuario": result.usuario, "access_token": result.access_token}, status=200)
    return _attach_refresh_cookie(response, result.refresh_token)


@require_POST
@require_roles()
def logout_view(request):
    get_auth_service().logout(request.auth_user.id)
    response = HttpResponse(status=204)
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/api/auth",
        samesite=settings.COOKIE_SAMESITE,
    )
    return response


@require_GET
@require_roles()
def me_view(request):
    perfil = get_auth_service().get_profile(request.auth_user.id)
    return JsonResponse(perfil, status=200)