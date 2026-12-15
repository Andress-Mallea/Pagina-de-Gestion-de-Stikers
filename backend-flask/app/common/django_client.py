import requests

from app.common.errors import (
    AppError,
    AuthError,
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)

STATUS_TO_ERROR = {
    400: ValidationError,
    401: AuthError,
    403: ForbiddenError,
    404: NotFoundError,
    409: ConflictError,
    422: BusinessRuleError,
}


class DjangoInventoryClient:
    """Cliente HTTP interno para solicitar movimientos atómicos de stock a Django."""

    def __init__(self, base_url: str, internal_secret: str, timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.internal_secret = internal_secret
        self.timeout = timeout

    def apply_stock_movement(self, operacion: str, diseno_id: int, cantidad: int) -> dict:
        url = f"{self.base_url}/api/internal/inventario/movimientos/"
        try:
            resp = requests.post(
                url,
                json={
                    "operacion": operacion,
                    "diseno_id": diseno_id,
                    "cantidad": cantidad,
                },
                headers={"X-Internal-Secret": self.internal_secret},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise AppError(
                mensaje="No se pudo comunicar con el servicio de inventario (Django).",
                codigo="ERROR_COMUNICACION_INVENTARIO",
            ) from exc

        if 200 <= resp.status_code < 300:
            return resp.json()

        error_payload = {}
        try:
            error_payload = resp.json().get("error", {})
        except ValueError:
            pass

        error_cls = STATUS_TO_ERROR.get(resp.status_code, AppError)
        raise error_cls(
            mensaje=error_payload.get("mensaje", "Error en el servicio de inventario."),
            codigo=error_payload.get("codigo"),
            campo=error_payload.get("campo"),
        )