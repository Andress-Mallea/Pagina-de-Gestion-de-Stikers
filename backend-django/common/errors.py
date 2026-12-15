from typing import Optional


class AppError(Exception):
    """Excepción base de dominio. Nunca importa objetos HTTP de Django."""

    status_code: int = 500
    default_codigo: str = "ERROR_INTERNO"

    def __init__(
        self,
        mensaje: str,
        codigo: Optional[str] = None,
        campo: Optional[str] = None,
    ) -> None:
        super().__init__(mensaje)
        self.codigo = codigo or self.default_codigo
        self.mensaje = mensaje
        self.campo = campo

    def to_dict(self) -> dict:
        return {
            "error": {
                "codigo": self.codigo,
                "mensaje": self.mensaje,
                "campo": self.campo,
            }
        }


class ValidationError(AppError):
    status_code = 400
    default_codigo = "VALIDACION_INVALIDA"


class AuthError(AppError):
    status_code = 401
    default_codigo = "NO_AUTENTICADO"


class ForbiddenError(AppError):
    status_code = 403
    default_codigo = "ACCESO_DENEGADO"


class NotFoundError(AppError):
    status_code = 404
    default_codigo = "RECURSO_NO_ENCONTRADO"


class ConflictError(AppError):
    status_code = 409
    default_codigo = "CONFLICTO_DE_ESTADO"


class BusinessRuleError(AppError):
    status_code = 422
    default_codigo = "REGLA_DE_NEGOCIO_INCUMPLIDA"
class RateLimitError(AppError):
    status_code = 429
    default_codigo = "DEMASIADAS_PETICIONES"