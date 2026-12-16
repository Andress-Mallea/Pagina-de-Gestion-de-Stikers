# Especificaciones Técnicas · Sistema de Gestión de Stickers y Arte en Ferias

## 1. Arquitectura de Componentes y Comunicación (`React ↔ Django ↔ Flask ↔ PostgreSQL`)

```mermaid
flowchart LR
    subgraph Cliente["Navegador (React 19 SPA)"]
        UI["stickers.chickenkiller.com (all)<br/>admin.stickers.chickenkiller.com (admin)"]
    end

    subgraph Proxy["Nginx 1.27 Reverse Proxy (HTTPS :443)"]
        NGX["Enrutamiento por subdominio + TLS<br/>Prioridad regex: /api/ferias/*/conteos -> Django"]
    end

    subgraph Backends["Servicios Backend (Gunicorn)"]
        DJ["Django API (:8000)<br/>Identidad RS256 · Catálogo + Media · Producción<br/>Inventario · Conteos · Encargos · Admin 1 & Usuarios"]
        FL["Flask API (:5000)<br/>Ferias · POS · Anulaciones · Finanzas<br/>Comprobantes · Admin 2 & 3 (Reservas: 410)"]
    end

    subgraph Storage["Almacenamiento (Volumen Docker)"]
        MEDIA[("Volumen: django_media<br/>Django: /app/media · Nginx: /var/www/media:ro")]
    end

    subgraph DB["PostgreSQL 16 (red backend_net interna)"]
        CORE[("Esquema core<br/>(escritura: Django)")]
        OPS[("Esquema ops<br/>(escritura: Flask)")]
    end

    OAUTH["GitHub OAuth / Google OAuth"]

    UI -->|HTTPS JSON/Multipart + Bearer JWT RS256| NGX
    NGX -->|"backend.stickers.* + /api/ferias/*/conteos"| DJ
    NGX -->|"servicios.stickers.*"| FL
    NGX -->|"/media/* (archivos estáticos directos)"| MEDIA

    DJ <-->|Authorization Code OAuth| OAUTH
    DJ -->|Escritura imágenes validadas con Pillow| MEDIA
    DJ -->|Escritura + Lectura| CORE
    DJ -.->|Solo lectura ops.ferias| OPS
    FL -->|Escritura + Lectura| OPS
    FL -.->|Solo lectura core.usuarios/categorias/disenos| CORE
    FL -->|"POST /api/internal/inventario/movimientos/<br/>(X-Internal-Secret)"| DJ
```

### Arquitectura interna por capas (ambos backends)

* **Presentación** (`views.py` / `routes/*.py`): valida verbos HTTP, aplica decoradores `@require_roles` / `@requires_auth`, parsea JSON o `multipart/form-data` (incluyendo `MultiPartParser` en `PATCH` de Django), construye DTOs y delega al servicio. No realiza consultas a BD.
* **Servicios** (`services.py` / `strategies.py` / `feria_state.py`): implementa casos de uso, reglas de negocio parametrizables (`rules_config.py`), validaciones de propiedad (`RN-01`, `RN-14`) y transacciones atómicas con bloqueo de fila (`SELECT FOR UPDATE`). No importa objetos HTTP.
* **Repositorios** (`repositories.py`): encapsula ORM/SQL, paginación (`page`, `page_size`, `sort`, `order`), filtros y agregaciones en PostgreSQL.
* **Manejador de errores centralizado:** toda excepción de dominio (`ValidationError` `400`, `AuthError` `401`, `ForbiddenError` `403`, `NotFoundError` `404`, `ConflictError` `409`, `GoneError` `410`, `BusinessRuleError` `422`, `RateLimitError` `429`) serializa exactamente:

```json
{
  "error": {
    "codigo": "CODIGO_ESTABLE",
    "mensaje": "Descripción clara para el usuario.",
    "campo": "nombre_campo_o_null"
  }
}
```

### Servicio de archivos multimedia (`/media/`)

* **Desarrollo (`DJANGO_DEBUG=true`):** Django sirve `/media/` directamente desde `MEDIA_ROOT` (`backend-django/media`, montado como volumen persistente en `docker-compose.yml`).
* **Producción (`DJANGO_DEBUG=false`):** Nginx sirve `/media/*` de forma directa, en modo solo lectura, desde el volumen Docker `django_media` (compartido con Django, que escribe en `/app/media`) sin pasar por Gunicorn.

---

## 2. Modelo de datos (PostgreSQL: 19 tablas en `core` y `ops`)

```mermaid
erDiagram
    CORE_ROLES ||--o{ CORE_USUARIOS : "asigna"
    CORE_USUARIOS ||--o{ CORE_IDENTIDADES_OAUTH : "vincula"
    CORE_CATEGORIAS_PRODUCTO ||--o{ CORE_DISENOS : "clasifica"
    CORE_USUARIOS ||--o{ CORE_DISENOS : "autor"
    CORE_DISENOS ||--o{ CORE_CONSENTIMIENTOS_DISENO : "autoriza"
    CORE_DISENOS ||--o{ CORE_LOTES_IMPRESION : "produce"
    CORE_DISENOS ||--o{ CORE_CONTEOS_FERIA : "cuenta"
    CORE_DISENOS ||--o{ CORE_MERMAS : "registra_merma"
    CORE_CATEGORIAS_PRODUCTO ||--o{ CORE_PEDIDOS_PROVEEDOR : "solicita"
    CORE_USUARIOS ||--o{ CORE_ENCARGOS : "cliente"
    CORE_DISENOS ||--o{ CORE_ENCARGOS : "diseno_opcional"

    OPS_FERIAS ||--o{ OPS_GASTOS_FERIA : "incurre"
    OPS_TIPOS_GASTO ||--o{ OPS_GASTOS_FERIA : "rubro"
    OPS_FERIAS ||--o| OPS_LIQUIDACIONES_FERIA : "liquida"
    OPS_FERIAS ||--o{ OPS_CIERRES_CAJA : "declara_caja"
    OPS_FERIAS ||--o{ OPS_VENTAS : "registra"
    OPS_VENTAS ||--o{ OPS_VENTA_ITEMS : "contiene"
    OPS_FERIAS ||--o{ OPS_RESERVAS : "historico_RN10"

    CORE_USUARIOS ||--o{ OPS_VENTAS : "cajero / cliente"
    CORE_DISENOS ||--o{ OPS_RESERVAS : "diseno_id"
    CORE_CATEGORIAS_PRODUCTO ||--o{ OPS_VENTA_ITEMS : "categoria_id"
```

### Notas de evolución del esquema (compatibilidad con 100 000+ registros)

* **`core.disenos.imagen`** (`migrations/0005_diseno_imagen.py`): `ImageField(upload_to="disenos/", null=True, blank=True)`. Es anulable en BD para conservar los `100 000+` diseños generados por `seed_100k.py` (`imagen_url: null`); la obligación se aplica en el alta vía API (`POST /api/disenos/`).
* **`core.encargos.tipo_encargo` y `cantidad`** (`migrations/0002_encargo_tipo_y_cantidad.py`): `tipo_encargo` (`NUEVO` | `EXISTENTE`, default `"NUEVO"`) y `cantidad` (`INTEGER >= 1`, default `1`) con `CHECK` constraints en PostgreSQL.
* **`ops.reservas` (histórica):** la funcionalidad de reservas (`RN-10`) fue retirada por decisión de negocio de la stakeholder (`E2`), devolviendo `410 Gone` en sus rutas HTTP. La tabla y las migraciones de Alembic se preservan intactas para mantener el historial de esquema y el benchmark de `100 000+` filas.

---

## 3. Flujos de autenticación única (`RS256`)

### 3.1 Registro / login con correo y contraseña (`Argon2id`)

```mermaid
sequenceDiagram
    participant U as Usuario (React)
    participant DJ as Django (/api/auth)
    participant DB as PostgreSQL (core)
    participant FL as Flask (/api/*)

    U->>DJ: POST /api/auth/login {email, password}
    DJ->>DB: Buscar usuario activo por email
    DJ->>DJ: Verificar rate limit (429) y Argon2id
    DJ->>DJ: Firmar access_token (RS256, 20m) + refresh_token (7d) con jwt_private.pem
    DJ-->>U: 200 {usuario, access_token} + Set-Cookie refresh_token (HttpOnly, path=/api/auth)
    U->>FL: GET /api/ferias (Authorization: Bearer access_token)
    FL->>FL: Verificar firma RS256 con jwt_public.pem + validar rol
    FL-->>U: 200 {items, meta} (o 401/403)
```

### 3.2 Login con GitHub OAuth (`Authorization Code` + `exchange` efímero)

```mermaid
sequenceDiagram
    participant U as Usuario (React)
    participant DJ as Django (/api/auth/oauth/github)
    participant GH as GitHub OAuth
    participant DB as PostgreSQL (core)

    U->>DJ: GET /api/auth/oauth/github/login
    DJ-->>U: 302 Redirect a GitHub (?client_id, scope, state JWT 5m)
    U->>GH: Autoriza acceso
    GH-->>U: 302 Redirect a /api/auth/oauth/github/callback?code&state
    U->>DJ: GET callback?code&state
    DJ->>DJ: Validar state JWT (anti-CSRF)
    DJ->>GH: Intercambiar code por access_token + consultar /user y /user/emails
    DJ->>DB: Buscar/vincular core.identidades_oauth + core.usuarios (rol CLIENTE si es nuevo)
    DJ-->>U: 302 Redirect a FRONTEND_URL/auth/callback?code=<exchange_code_60s>
    U->>DJ: POST /api/auth/oauth/exchange {code}
    DJ->>DJ: Verificar uso único (jti en cache) y emitir access + refresh RS256
    DJ-->>U: 200 {usuario, access_token} + Set-Cookie refresh_token (HttpOnly)
```

### 3.3 Login con Google OAuth (`Authorization Code` + `exchange` efímero)

```mermaid
sequenceDiagram
    participant U as Usuario (React)
    participant DJ as Django (/api/auth/oauth/google)
    participant GG as Google OAuth / OIDC
    participant DB as PostgreSQL (core)

    U->>DJ: GET /api/auth/oauth/google/login
    DJ-->>U: 302 Redirect a accounts.google.com (?client_id, scope=openid email profile, state)
    U->>GG: Autoriza acceso
    GG-->>U: 302 Redirect a /api/auth/oauth/google/callback?code&state
    U->>DJ: GET callback?code&state
    DJ->>DJ: Validar state JWT (anti-CSRF)
    DJ->>GG: POST oauth2.googleapis.com/token + GET openidconnect/v1/userinfo
    DJ->>DB: Verificar email_verified, buscar/vincular identidad en core.usuarios
    DJ-->>U: 302 Redirect a FRONTEND_URL/auth/callback?code=<exchange_code_60s>
    U->>DJ: POST /api/auth/oauth/exchange {code}
    DJ->>DJ: Verificar uso único (jti en cache) y emitir access + refresh RS256
    DJ-->>U: 200 {usuario, access_token} + Set-Cookie refresh_token (HttpOnly)
```

---

## 4. Contrato REST completo

### Convención de paginación en servidor (todas las listas)

**Query params:** `page` (default `1`), `page_size` (default `20`, máx. `100`), `sort` (whitelist por recurso), `order` (`asc` | `desc`).

**Respuesta estándar:**

```json
{
  "items": [],
  "meta": { "page": 1, "page_size": 20, "total_items": 100000, "total_pages": 5000 }
}
```

### 4.1 Endpoints de Django (`/api/*` · esquema `core`)

| Método y ruta | Roles | Reglas / propósito | Códigos HTTP |
|---|---|---|---|
| `GET /api/health/` | Público | Verifica conexión a `core` | `200` |
| `POST /api/auth/register` | Público | Alta `CLIENTE` con Argon2id y emisión RS256 | `201`, `400`, `409` |
| `POST /api/auth/login` | Público | Login con contraseña y rate limit | `200`, `400`, `401`, `429` |
| `GET /api/auth/oauth/{github\|google}/login` | Público | Inicia flujo OAuth con `state` firmado | `302`, `400` |
| `GET /api/auth/oauth/{github\|google}/callback` | Público | Valida proveedor y redirige con `exchange_code` | `302`, `400`, `401` |
| `POST /api/auth/oauth/exchange` | Público | Canjea `exchange_code` de un solo uso por tokens | `200`, `400`, `401` |
| `POST /api/auth/refresh` | Cookie HttpOnly | Renueva `access_token` validando `token_version` | `200`, `401` |
| `POST /api/auth/logout` | Autenticado | Incrementa `token_version` y borra cookie `refresh_token` (respuesta sin cuerpo) | `204`, `401` |
| `GET /api/auth/me` | Autenticado | Perfil actual, rol y lista de permisos | `200`, `401` |
| `GET /api/catalogo/` | Público | Catálogo paginado con `imagen_url` (`RN-14`: oculta stock interno) | `200`, `400` |
| `GET /api/categorias/` | Público | Lista las 7 categorías con precio actual | `200` |
| `PATCH /api/categorias/{id}/` | `ADMIN`, `CAJERA` | Actualiza `precio_unitario` dinámicamente | `200`, `400`, `401`, `403`, `404` |
| `GET /api/disenos/` | `PRODUCTOR`, `GESTOR_INVENTARIO`, `ADMIN` | Listado interno paginado con `imagen_url` (`HU-03`) | `200`, `400`, `401`, `403` |
| `POST /api/disenos/` | `PRODUCTOR`, `GESTOR_INVENTARIO` | Alta vía `multipart/form-data` con `imagen` obligatoria (`JPEG/PNG/WEBP`, máx. `5 MB`, verificación Pillow) | `201`, `400`, `401`, `403`, `404` |
| `GET/PATCH/DELETE /api/disenos/{id}/` | `PRODUCTOR`, `GESTOR_INVENTARIO`, `ADMIN` | Detalle (`imagen_url`), edición JSON o `multipart/form-data` (conserva o reemplaza imagen) y baja lógica con `RN-01` | `200`, `204`, `400`, `401`, `403`, `404` |
| `GET/POST /api/disenos/{id}/consentimientos/` | Autor (`GET`: +`ADMIN`) | Listar u otorgar consentimiento de autoría (`RN-01`) | `200`, `201`, `400`, `403`, `404`, `409` |
| `DELETE /api/disenos/{id}/consentimientos/{cid}/` | Autor | Revoca consentimiento activo (`RN-01`) | `204`, `403`, `404` |
| `GET/POST /api/pedidos-proveedor/` | `PRODUCTOR` (`GET`: +`ADMIN`) | Pedidos externos validando plazo `RN-02` (`HU-04`) | `200`, `201`, `400`, `403`, `404`, `422` |
| `GET/POST /api/lotes-impresion/` | `PRODUCTOR` (`GET`: +`ADMIN`) | Lotes caseros validando topes `RN-07` (`HU-04`) | `200`, `201`, `400`, `403`, `404`, `422` |
| `GET /api/inventario/alertas/` | `PRODUCTOR`, `GESTOR_INVENTARIO`, `ADMIN` | Diseños con `stock_actual < stock_minimo` (`RN-07`) | `200`, `400`, `401`, `403` |
| `GET/POST /api/ferias/{id}/conteos/` | `GESTOR_INVENTARIO` (`GET`: +`ADMIN`) | Conteos pre/post feria validando `RN-13` (`HU-05`) | `200`, `201`, `400`, `403`, `404`, `409`, `422` |
| `PATCH /api/ferias/{id}/conteos/{cid}/` | `GESTOR_INVENTARIO` | Cierre de conteo post-feria (`RN-13`) | `200`, `400`, `403`, `404`, `422` |
| `GET/POST /api/mermas/` | `GESTOR_INVENTARIO` (`GET`: +`ADMIN`) | Mermas con Strategy por categoría `RN-11` (`HU-06`) | `200`, `201`, `400`, `403`, `404`, `422` |
| `POST /api/internal/inventario/movimientos/` | `X-Internal-Secret` | Movimientos atómicos de stock invocados por Flask | `200`, `400`, `401`, `404`, `422` |
| `GET /api/mis-encargos/` y `/api/mis-encargos/{id}/` | `CLIENTE` | Consulta privada (`RN-14`) con `tipo_encargo`, `cantidad`, `diseno_id`, `diseno_titulo` y `diseno_imagen_url` | `200`, `401`, `403`, `404` |
| `GET/POST /api/encargos/` | `GET`: `PRODUCTOR`, `ADMIN` · `POST`: `CLIENTE` | Modalidad `NUEVO` o `EXISTENTE` (`diseno_id` activo + `cantidad >= 1` + autodescripción opcional), filtro `RN-12` y `RN-14` (`HU-08`) | `200`, `201`, `400`, `403`, `404`, `422` |
| `PATCH /api/encargos/{id}/estado/` | `PRODUCTOR` | Aceptar (reserva `encargo.cantidad`), rechazar o entregar (descuenta `encargo.cantidad`) con `SELECT FOR UPDATE` (`RN-12`) | `200`, `400`, `403`, `404`, `409`, `422` |
| `PATCH /api/encargos/{id}/cancelar/` | `CLIENTE` (dueño), `PRODUCTOR` | Cancela y libera `encargo.cantidad` unidades si estaba `ACEPTADO` (`RN-12`, `RN-14`) | `200`, `403`, `404`, `409` |
| `GET /api/admin/inventario-ranking/` | `ADMIN` | Vista Admin 1 (`HU-10`): alertas, ventas y mermas | `200`, `400`, `401`, `403` |
| `GET /api/admin/roles/` | `ADMIN` | Catálogo de roles y matriz de permisos (`HU-12`) | `200`, `401`, `403` |
| `GET /api/admin/usuarios/` y `PATCH /api/admin/usuarios/{id}/` | `ADMIN` | Gestión de usuarios, cambio de rol/activo (`HU-12`) | `200`, `400`, `401`, `403`, `404`, `422` |

### 4.2 Endpoints de Flask (`/api/*` · esquema `ops`)

| Método y ruta | Roles | Reglas / propósito | Códigos HTTP |
|---|---|---|---|
| `GET /api/health` | Público | Verifica conexión a `ops` | `200` |
| `GET/POST /api/ferias` | `GET`: internos · `POST`: `CAJERA`, `ADMIN` | Listado paginado y alta de feria (`HU-07`) | `200`, `201`, `400`, `401`, `403` |
| `GET /api/ferias/{id}` | Internos (`CAJERA`, `GESTOR_INVENTARIO`, `PRODUCTOR`, `ADMIN`) | Detalle de feria con agregados SQL: `total_ventas_activas` (`ACTIVA` + `CAMBIADA`) y `ultimo_cierre_caja` | `200`, `401`, `403`, `404` |
| `PATCH /api/ferias/{id}/estado` | `CAJERA` | Máquina de estados secuencial `RN-03` (`HU-07`) | `200`, `400`, `403`, `404`, `422` |
| `GET /api/tipos-gasto` | `CAJERA`, `ADMIN` | Lista los 8 rubros de gasto definidos en `E2` | `200`, `401`, `403` |
| `GET/POST /api/ferias/{id}/gastos` | `GET`: `CAJERA`, `ADMIN` · `POST`: `CAJERA` | Registro paginado de gastos (bloqueado tras liquidar) | `200`, `201`, `400`, `403`, `404`, `422` |
| `POST /api/ferias/{id}/liquidar` y `GET /api/ferias/{id}/liquidacion` | `POST`: `CAJERA` · `GET`: `CAJERA`, `ADMIN` | Liquidación `RN-08` (tramos + bono/hermano) y `RN-09` (`+20%`) usando `efectivo_contado` del último cierre de caja (respaldo a suma de ventas activas) | `200`, `400`, `403`, `404`, `409`, `422` |
| `POST /api/ferias/{id}/cierres-caja` | `CAJERA` | Declara efectivo contado vs. ventas activas (`HU-12`) | `201`, `400`, `403`, `404`, `422` |
| `GET/POST /api/ferias/{id}/ventas` | `GET`: `CAJERA`, `ADMIN` · `POST`: `CAJERA` | POS rápido `RN-05` (`5×Bs 15` Strategy) y `RN-06` (`HU-01`) | `200`, `201`, `400`, `403`, `404`, `422` |
| `POST /api/ventas/{id}/anular` | `CAJERA` | Anulación o cambio solo en `EN_CURSO` `RN-04` (`HU-02`) | `200`, `400`, `403`, `404`, `409`, `422` |
| `GET /api/mis-comprobantes` y `/api/mis-comprobantes/{id}` | `CLIENTE` | Comprobantes propios + bandera `puede_devolver` (`HU-09`, `RN-14`) | `200`, `401`, `403`, `404` |
| `GET /api/admin/rentabilidad-ferias` | `ADMIN` | Vista Admin 2 (`HU-11`): comparativa `RN-08`/`RN-09` + 8 rubros | `200`, `400`, `401`, `403` |
| `GET /api/admin/auditoria-caja` | `ADMIN` | Vista Admin 3 (`HU-12`): cierres y faltantes por responsable | `200`, `400`, `401`, `403` |
| `GET /api/admin/auditoria-anulaciones` | `ADMIN` | Vista Admin 3 (`HU-12`): historial `ANULADA` / `CAMBIADA` | `200`, `400`, `401`, `403` |
| `GET/POST /api/ferias/{id}/reservas` | Retirado (`RN-10`) | Funcionalidad retirada por decisión de negocio (`E2`) | `410` (`FUNCIONALIDAD_RETIRADA`) |
| `POST /api/reservas/liberar-expiradas` | Retirado (`RN-10`) | Funcionalidad retirada por decisión de negocio (`E2`) | `410` (`FUNCIONALIDAD_RETIRADA`) |
| `PATCH /api/reservas/{id}/entregar` y `/cancelar` | Retirado (`RN-10`) | Funcionalidad retirada por decisión de negocio (`E2`) | `410` (`FUNCIONALIDAD_RETIRADA`) |
| `GET /api/mis-reservas` y `/api/mis-reservas/{id}` | Retirado (`RN-10`) | Funcionalidad retirada por decisión de negocio (`E2`) | `410` (`FUNCIONALIDAD_RETIRADA`) |
| `GET /api/ferias/disponibles` | Retirado (`RN-10`) | Selector de ferias para reservas retirado (`E2`) | `410` (`FUNCIONALIDAD_RETIRADA`) |

### 4.3 Contratos resumidos de entrada y salida (flujos principales)

| Flujo / Endpoint | Entrada esperada (Body / Multipart) | Salida exitosa (JSON / Estado) |
|---|---|---|
| `POST /api/auth/login` | `{"email": "str", "password": "str"}` | `200` · `{"usuario": {"id", "email", "nombre", "rol", "permisos": []}, "access_token": "jwt"}` + cookie `refresh_token` (`HttpOnly; Secure; SameSite=None`) |
| `POST /api/auth/oauth/exchange` | `{"code": "exchange_code_60s"}` | `200` · Mismo contrato que `/login` + cookie `refresh_token` (código de un solo uso vía `jti`) |
| `POST /api/auth/logout` | *(Sin body; requiere Bearer JWT)* | `204 No Content` **sin cuerpo** (`HttpResponse(status=204)`) + limpieza de cookie `refresh_token` |
| `POST /api/disenos/` | `multipart/form-data`: `titulo`, `categoria_id`, `tipo_popularidad`, `stock_minimo`, `imagen` (`JPEG/PNG/WEBP ≤ 5 MB`) | `201` · `{"id", "titulo", "autor_id", "categoria_id", "stock_actual", "imagen_url", "activo"}` |
| `POST /api/encargos/` | `{"tipo_encargo": "NUEVO\|EXISTENTE", "diseno_id": "int\|null", "cantidad": "int>=1", "descripcion": "str", "etiqueta_contenido": "APTO\|NSFW\|..."}` | `201` · `{"id", "cliente_id", "tipo_encargo", "cantidad", "estado": "SOLICITADO", "diseno_id", "diseno_titulo", "diseno_imagen_url"}` |
| `POST /api/ferias/{id}/ventas` | `{"monto_recibido": "decimal", "optimizar_promo": "bool", "items": [{"categoria_id", "cantidad", "sticker_regalo_id?"}]}` | `201` · `{"id", "codigo_comprobante", "subtotal", "descuento_promo", "total", "monto_recibido", "vuelto", "estado": "ACTIVA", "items": []}` |
| `POST /api/ferias/{id}/liquidar` | `{"bono_comida_especial": "decimal opcional"}` | `200` · `{"total_ventas", "base_ingresos", "total_gastos", "ganancia_neta", "asignacion_por_hermano", "fondo_comun", "porcentaje_margen", "recomendada_volver"}` |

---

## 5. Diagrama de despliegue en producción (AWS EC2 + Docker Compose)

```mermaid
flowchart TB
    User["Navegador / Celular<br/>(HTTPS :443 / HTTP :80)"]
    OAuth["Proveedores OAuth<br/>GitHub & Google"]

    subgraph EC2["AWS EC2 Ubuntu (Docker Compose Producción)"]
        subgraph ProxyNet["Red: proxy_net (bridge)"]
            Nginx["Nginx 1.27 Reverse Proxy + TLS<br/>:80 (301 + ACME) / :443 (HTTPS)<br/>stickers.chickenkiller.com<br/>admin.stickers.chickenkiller.com<br/>backend.stickers.chickenkiller.com<br/>servicios.stickers.chickenkiller.com"]
            FE["frontend (React 19 build estático)<br/>Nginx interno :80<br/>Modo: all"]
            FEAdmin["frontend-admin (React 19 build estático)<br/>Nginx interno :80<br/>Modo: admin"]
        end

        subgraph Shared["Contenedores Backend (proxy_net + backend_net)"]
            Django["backend-django (Gunicorn :8000)<br/>Auth RS256, OAuth, Catálogo,<br/>Media, Conteos, Encargos"]
            Flask["backend-flask (Gunicorn :5000)<br/>Ferias, POS, Finanzas, Auditoría<br/>Solo clave pública RS256"]
        end

        subgraph BackendNet["Red: backend_net (internal: true, sin salida pública)"]
            PG[("PostgreSQL 16<br/>:5432 interno<br/>Esquemas: core & ops<br/>100 000+ filas/tabla")]
        end

        Certbot["Certbot (perfil certbot)<br/>Webroot ACME"]
        VolCerts[("Volumen: certbot_conf<br/>& certbot_www")]
        VolMedia[("Volumen: django_media<br/>/media/")]
        VolPG[("Volumen: pgdata")]
        Secrets["Bind mount :ro<br/>jwt_private.pem (solo Django)<br/>jwt_public.pem (Django y Flask)"]
    end

    User -->|HTTPS 4 Subdominios| Nginx
    Nginx -->|stickers.*| FE
    Nginx -->|admin.stickers.*| FEAdmin
    Nginx -->|backend.stickers.* y /conteos| Django
    Nginx -->|servicios.stickers.*| Flask
    Nginx -->|/media/| VolMedia
    Nginx -.->|TLS + ACME| VolCerts
    Certbot -.-> VolCerts

    Django <-->|OAuth 2.0 HTTPS| OAuth
    Flask -->|API interna + INTERNAL_API_SECRET| Django
    Django -->|TCP :5432| PG
    Flask -->|TCP :5432| PG
    Django --> VolMedia
    Django -.-> Secrets
    Flask -.-> Secrets
    PG --- VolPG
```

### Direcciones de producción y configuración operativa

| Servicio | URL pública HTTPS | Contenedor / Puerto interno |
|---|---|---|
| Frontend general (`VITE_APP_MODE=all`) | `https://stickers.chickenkiller.com` | `stickers_frontend:80` |
| Panel de administración (`VITE_APP_MODE=admin`) | `https://admin.stickers.chickenkiller.com` | `stickers_frontend_admin:80` |
| API Django (`core` + Auth RS256 + Media) | `https://backend.stickers.chickenkiller.com` | `stickers_django:8000` |
| API Flask (`ops` + POS + Finanzas + Auditoría) | `https://servicios.stickers.chickenkiller.com` | `stickers_flask:5000` |

* **Aislamiento de red:** únicamente Nginx publica los puertos `80` y `443`. PostgreSQL (`:5432`) vive en `backend_net` (`internal: true`), sin puertos publicados ni salida directa a internet.
* **Proxy, CORS y cookies entre subdominios:** Nginx reenvía `Host`, `X-Real-IP`, `X-Forwarded-For` y `X-Forwarded-Proto`; Django activa `SECURE_PROXY_SSL_HEADER` y Flask aplica `ProxyFix`. La cookie `refresh_token` usa `HttpOnly`, `Secure` y `SameSite=None` para renovaciones válidas entre `stickers.*`, `admin.stickers.*` y `backend.stickers.*`, con `CORS_ALLOWED_ORIGINS` estricto por subdominio.
* **Ajuste de recursos en EC2:** Gunicorn opera con `GUNICORN_WORKERS=1` y `GUNICORN_THREADS=2` en instancias de ~1 GB de RAM, respaldado por archivo swap y volumen EBS ampliado a 16 GiB para el sembrado masivo.

### Comandos oficiales de producción

```bash
# 1. Construir y levantar todos los servicios en producción
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build

# 2. Poblar la base con el benchmark reproducible de 100 000+ registros por tabla
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend-django \
  python /app/scripts/seed_100k.py --truncate
```
