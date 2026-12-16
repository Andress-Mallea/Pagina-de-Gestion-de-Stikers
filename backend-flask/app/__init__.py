from flask import Flask, jsonify
from sqlalchemy import text
from werkzeug.exceptions import BadRequest, MethodNotAllowed, NotFound
from werkzeug.middleware.proxy_fix import ProxyFix
from app.common.errors import AppError, NotFoundError, ValidationError
from app.config import Config
from app.extensions import cors, db, limiter, migrate


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    if config_overrides:
        app.config.update(config_overrides)

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if not app.config.get("DEBUG") and not app.config.get("TESTING"):
        for key in ("SECRET_KEY", "INTERNAL_API_SECRET", "SQLALCHEMY_DATABASE_URI"):
            val = str(app.config.get(key) or "")
            if not val or "dev-" in val or "cambia_" in val:
                raise RuntimeError(f"Variable crítica de producción inválida o ausente en Flask: {key}")
    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ALLOWED_ORIGINS"]}},
        supports_credentials=True,
    )
    limiter.init_app(app)

    # Importar modelos para que SQLAlchemy y Alembic los registren en metadata
    from app import models as _models  # noqa: F401

    _register_error_handlers(app)
    from app.routes.ferias import ferias_bp
    
    app.register_blueprint(ferias_bp)
    from app.routes.finanzas import finanzas_bp

    app.register_blueprint(finanzas_bp)
    from app.routes.ventas import ventas_bp

    app.register_blueprint(ventas_bp)
    from app.routes.reservas import reservas_bp
    from app.routes.cliente import cliente_bp

    app.register_blueprint(reservas_bp)
    app.register_blueprint(cliente_bp)
    from app.routes.admin import admin_bp

    app.register_blueprint(admin_bp)
    @app.get("/api/health")
    def health_check():
        schema = db.session.execute(
            text("SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'ops'")
        ).scalar_one_or_none()
        return jsonify({"status": "ok", "service": "flask", "schema": schema}), 200

    return app


def _register_error_handlers(app: Flask) -> None:
    """Manejador centralizado único para excepciones de dominio en Flask."""

    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        return jsonify(exc.to_dict()), exc.status_code

    @app.errorhandler(BadRequest)
    def handle_bad_request(_exc: BadRequest):
        err = ValidationError(
            mensaje="El cuerpo o los parámetros de la petición no son válidos.",
            codigo="JSON_INVALIDO",
        )
        return jsonify(err.to_dict()), err.status_code

    @app.errorhandler(NotFound)
    def handle_not_found(_exc: NotFound):
        err = NotFoundError(mensaje="La ruta o recurso solicitado no existe.")
        return jsonify(err.to_dict()), err.status_code

    @app.errorhandler(MethodNotAllowed)
    def handle_method_not_allowed(_exc: MethodNotAllowed):
        return (
            jsonify(
                {
                    "error": {
                        "codigo": "METODO_NO_PERMITIDO",
                        "mensaje": "Método HTTP no permitido para esta ruta.",
                        "campo": None,
                    }
                }
            ),
            405,
        )
