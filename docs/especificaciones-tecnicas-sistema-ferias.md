# Especificaciones Técnicas · Sistema de Gestión de Stickers y Arte en Ferias

## 1. Arquitectura de Componentes y Comunicación (`React ↔ Django ↔ Flask ↔ PostgreSQL`)

```mermaid
flowchart LR
    subgraph Cliente["Navegador (React SPA)"]
        UI[React Router + Vistas por Rol]
    end

    subgraph Proxy["Nginx Reverse Proxy (HTTPS)"]
        NGX["/api/* routing"]
    end

    subgraph Backends["Servicios Backend (Gunicorn)"]
        DJ["Django API (:8000)<br/>Identidad RS256 · Catálogo · Producción<br/>Inventario · Encargos · Admin 1 & Usuarios"]
        FL["Flask API (:5000)<br/>Ferias · POS · Anulaciones · Finanzas<br/>Reservas · Comprobantes · Admin 2 & 3"]
    end

    subgraph DB["PostgreSQL 16"]
        CORE[("Esquema core<br/>(escritura: Django)")]
        OPS[("Esquema ops<br/>(escritura: Flask)")]
    end

    OAUTH["GitHub OAuth / Google OAuth"]

    UI -->|HTTPS JSON + Bearer JWT RS256| NGX
    NGX -->|"/api/auth/*, /api/catalogo/*, /api/disenos/*,<br/>/api/produccion, /api/inventario, /api/encargos,<br/>/api/admin/(inventario-ranking|usuarios|roles)"| DJ
    NGX -->|"/api/ferias/*, /api/ventas/*, /api/reservas/*,<br/>/api/mis-(reservas|comprobantes), /api/tipos-gasto,<br/>/api/admin/(rentabilidad-ferias|auditoria-*)"| FL

    DJ <-->|Authorization Code OAuth| OAUTH
    DJ -->|Escritura + Lectura| CORE
    DJ -.->|Solo lectura ops.ferias| OPS
    FL -->|Escritura + Lectura| OPS
    FL -.->|Solo lectura core.usuarios/categorias/disenos| CORE
    FL -->|"POST /api/internal/inventario/movimientos/<br/>(X-Internal-Secret)"| DJ
```

### Arquitectura interna por capas (ambos backends)

**Presentación** (views.py / routes/*.py): valida verbos HTTP, aplica decoradores @require_roles / @requires_auth, construye DTOs y delega al servicio. No realiza consultas a BD.

**Servicios** (`services.py` / `strategies.py` / `feria_state.py`): implementa casos de uso, reglas de negocio parametrizables (rules_config.py), validaciones de propiedad (RN-01, RN-14) y transacciones atómicas. No importa objetos HTTP.

**Repositorios** (`repositories.py`): encapsula ORM/SQL, paginación (page, page_size, sort, order), filtros y agregaciones en PostgreSQL.

**Manejador de errores centralizado:** toda excepción de dominio (ValidationError 400, AuthError 401, ForbiddenError 403, NotFoundError 404, ConflictError 409, BusinessRuleError 422, RateLimitError 429) serializa exactamente:

```json
{
  "error": {
    "codigo": "CODIGO_ESTABLE",
    "mensaje": "Descripción clara para el usuario.",
    "campo": "nombre_campo_o_null"
  }
}
```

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
    CORE_DISENOS ||--o{ CORE_ENCARGOS : "reserva_opcional"

    OPS_FERIAS ||--o{ OPS_GASTOS_FERIA : "incurre"
    OPS_TIPOS_GASTO ||--o{ OPS_GASTOS_FERIA : "rubro"
    OPS_FERIAS ||--o| OPS_LIQUIDACIONES_FERIA : "liquida"
    OPS_FERIAS ||--o{ OPS_CIERRES_CAJA : "declara_caja"
    OPS_FERIAS ||--o{ OPS_VENTAS : "registra"
    OPS_VENTAS ||--o{ OPS_VENTA_ITEMS : "contiene"
    OPS_FERIAS ||--o{ OPS_RESERVAS : "aparta"

    CORE_USUARIOS ||--o{ OPS_VENTAS : "cajero / cliente"
    CORE_DISENOS ||--o{ OPS_RESERVAS : "diseno_id"
    CORE_CATEGORIAS_PRODUCTO ||--o{ OPS_VENTA_ITEMS : "categoria_id"
```

## 3. Flujos de autenticación única (RS256)

### 3.1 Registro / login con correo y contraseña (Argon2id)

```mermaid
sequenceDiagram
    participant U as Usuario (React)
    participant DJ as Django (/api/auth)
    participant DB as PostgreSQL (core)
    participant FL as Flask (/api/*)

    U->>DJ: POST /api/auth/login {email, password}
    DJ->>DB: Buscar usuario activo por email
    DJ->>DJ: Verificar rate limit (429) y Argon2id
    DJ->>DJ: Firmar access_token (RS256, 15m) + refresh_token (7d) con jwt_private.pem
    DJ-->>U: 200 {usuario, access_token} + Set-Cookie refresh_token (HttpOnly)
    U->>FL: GET /api/ferias (Authorization: Bearer access_token)
    FL->>FL: Verificar firma RS256 con jwt_public.pem + validar rol
    FL-->>U: 200 {items, meta} (o 401/403)
```

### 3.2 Login con GitHub OAuth (Authorization Code + exchange efímero)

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

### 3.3 Login con Google OAuth (Authorization Code + exchange efímero)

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
    DJ->>GG: POST [oauth2.googleapis.com/token](https://oauth2.googleapis.com/token) + GET openidconnect/v1/userinfo
    DJ->>DB: Verificar email_verified, buscar/vincular identidad en core.usuarios
    DJ-->>U: 302 Redirect a FRONTEND_URL/auth/callback?code=<exchange_code_60s>
    U->>DJ: POST /api/auth/oauth/exchange {code}
    DJ-->>U: 200 {usuario, access_token} + Set-Cookie refresh_token (HttpOnly)
```

## 4. Contrato REST completo

### Convención de paginación en servidor (todas las listas)

**Query params:** page (default 1), page_size (default 20, máx. 100), sort (whitelist por recurso), order (asc | desc).Respuesta estándar:

```json
{
  "items": [],
  "meta": { "page": 1, "page_size": 20, "total_items": 100000, "total_pages": 5000 }
}
```

### 4.1 Endpoints de Django (`/api/*` · esquema `core`)

| Método y ruta | Roles | Reglas / propósito | Códigos HTTP |
|---|---|---|---|
| GET `/api/health/` | Público | Verifica conexión a `core` | 200 |
| POST `/api/auth/register` | Público | Alta `CLIENTE` con Argon2id y emisión RS256 | 201, 400, 409 |
| POST `/api/auth/login` | Público | Login con contraseña y rate limit | 200, 400, 401, 429 |
| GET `/api/auth/oauth/{github|google}/login` | Público | Inicia flujo OAuth con `state` firmado | 302, 400 |
| GET `/api/auth/oauth/{github|google}/callback` | Público | Valida proveedor y redirige con `exchange_code` | 302, 400, 401 |
| POST `/api/auth/oauth/exchange` | Público | Canjea `exchange_code` de un solo uso por tokens | 200, 400, 401 |
| POST `/api/auth/refresh` | Cookie HttpOnly | Renueva `access_token` validando `token_version` | 200, 401 |
| POST `/api/auth/logout` | Autenticado | Incrementa `token_version` y borra cookie | 204, 401 |
| GET `/api/auth/me` | Autenticado | Perfil actual, rol y lista de permisos | 200, 401 |
| GET `/api/catalogo/` | Público | Catálogo paginado (RN-14: oculta stock interno) | 200, 400 |
| GET `/api/categorias/` | Público | Lista las 7 categorías con precio actual | 200 |
| PATCH `/api/categorias/{id}` | ADMIN, CAJERA | Actualiza `precio_unitario` dinámicamente | 200, 400, 401, 403, 404 |
| GET/POST `/api/disenos/` | PRODUCTOR, GESTOR_INVENTARIO (GET: +ADMIN) | Listado paginado / alta de diseño (HU-03) | 200, 201, 400, 401, 403 |
| GET/PATCH/DELETE `/api/disenos/{id}` | PRODUCTOR, GESTOR_INVENTARIO, ADMIN | Detalle / edición / baja lógica con RN-01 | 200, 204, 400, 401, 403, 404 |
| GET/POST `/api/disenos/{id}/consentimientos/` | Autor (GET: +ADMIN) | Listar u otorgar consentimiento de autoría (RN-01) | 200, 201, 400, 403, 404, 409 |
| DELETE `/api/disenos/{id}/consentimientos/{cid}` | Autor | Revoca consentimiento activo (RN-01) | 204, 403, 404 |
| GET/POST `/api/pedidos-proveedor/` | PRODUCTOR (GET: +ADMIN) | Pedidos externos validando plazo RN-02 (HU-04) | 200, 201, 400, 403, 404, 422 |
| GET/POST `/api/lotes-impresion/` | PRODUCTOR (GET: +ADMIN) | Lotes caseros validando topes RN-07 (HU-04) | 200, 201, 400, 403, 404, 422 |
| GET `/api/inventario/alertas/` | PRODUCTOR, GESTOR_INVENTARIO, ADMIN | Diseños con `stock_actual < stock_minimo` (RN-07) | 200, 400, 401, 403 |
| GET/POST `/api/ferias/{id}/conteos/` | GESTOR_INVENTARIO (GET: +ADMIN) | Conteos pre/post feria validando RN-13 (HU-05) | 200, 201, 400, 403, 404, 409, 422 |
| PATCH `/api/ferias/{id}/conteos/{cid}/` | GESTOR_INVENTARIO | Cierre de conteo post-feria (RN-13) | 200, 400, 403, 404, 422 |
| GET/POST `/api/mermas/` | GESTOR_INVENTARIO (GET: +ADMIN) | Mermas con Strategy por categoría RN-11 (HU-06) | 200, 201, 400, 403, 404, 422 |
| POST `/api/internal/inventario/movimientos/` | `X-Internal-Secret` | Movimientos atómicos de stock invocados por Flask | 200, 400, 401, 404, 422 |
| GET `/api/mis-encargos/` y `/api/mis-encargos/{id}` | CLIENTE | Consulta privada de encargos propios (RN-14) | 200, 401, 403, 404 |
| GET/POST `/api/encargos/` | GET: PRODUCTOR, ADMIN · POST: CLIENTE | Alta con filtro de contenido RN-12 (HU-08) | 200, 201, 400, 403, 404, 422 |
| PATCH `/api/encargos/{id}/estado/` | PRODUCTOR | Aceptar (reserva stock), rechazar o entregar (RN-12) | 200, 400, 403, 404, 409, 422 |
| PATCH `/api/encargos/{id}/cancelar/` | CLIENTE (dueño), PRODUCTOR | Cancela y devuelve stock reservado (RN-12, RN-14) | 200, 403, 404, 409 |
| GET `/api/admin/inventario-ranking/` | ADMIN | Vista Admin 1 (HU-10): alertas, ventas y mermas | 200, 400, 401, 403 |
| GET `/api/admin/roles/` | ADMIN | Catálogo de roles y matriz de permisos (HU-12) | 200, 401, 403 |
| GET `/api/admin/usuarios/` y `PATCH /api/admin/usuarios/{id}` | ADMIN | Gestión de usuarios, cambio de rol/activo (HU-12) | 200, 400, 401, 403, 404, 422 |

| Método y ruta | Roles | Reglas / propósito | Códigos HTTP |
|---|---|---|---|
| GET `/api/health` | Público | Verifica conexión a `ops` | 200 |
| GET/POST `/api/ferias` y GET `/api/ferias/{id}` | GET: internos · POST: CAJERA, ADMIN | Listado paginado y alta de feria (HU-07) | 200, 201, 400, 401, 403, 404 |
| PATCH `/api/ferias/{id}/estado` | CAJERA | Máquina de estados secuencial RN-03 (HU-07) | 200, 400, 403, 404, 422 |
| GET `/api/tipos-gasto` | CAJERA, ADMIN | Lista los 8 rubros de gasto definidos en E2 | 200, 401, 403 |
| GET/POST `/api/ferias/{id}/gastos` | GET: CAJERA, ADMIN · POST: CAJERA | Registro paginado de gastos (bloqueado tras liquidar) | 200, 201, 400, 403, 404, 422 |
| POST `/api/ferias/{id}/liquidar` y GET `/api/ferias/{id}/liquidacion` | POST: CAJERA · GET: CAJERA, ADMIN | Liquidación RN-08 (tramos + bono/hermano) y RN-09 (+20%) | 200, 400, 403, 404, 409, 422 |
| POST `/api/ferias/{id}/cierres-caja` | CAJERA | Declara efectivo contado vs. ventas activas (HU-12) | 201, 400, 403, 404, 422 |
| GET/POST `/api/ferias/{id}/ventas` | GET: CAJERA, ADMIN · POST: CAJERA | POS rápido RN-05 (5×Bs 15 Strategy) y RN-06 (HU-01) | 200, 201, 400, 403, 404, 422 |
| POST `/api/ventas/{id}/anular` | CAJERA | Anulación o cambio solo en EN_CURSO RN-04 (HU-02) | 200, 400, 403, 404, 409, 422 |
| GET/POST `/api/ferias/{id}/reservas` | GET: GESTOR, CAJERA, ADMIN · POST: CLIENTE, GESTOR | Alta y listado de reservas pagadas/impagas RN-10 (HU-08) | 200, 201, 400, 403, 404, 422 |
| POST `/api/reservas/liberar-expiradas` | GESTOR_INVENTARIO, ADMIN | Expira impagas vencidas y libera stock en Django (RN-10) | 200, 401, 403 |
| PATCH `/api/reservas/{id}/entregar` | GESTOR_INVENTARIO, CAJERA | Marca entregada y descuenta stock en Django | 200, 403, 404, 409, 422 |
| PATCH `/api/reservas/{id}/cancelar` | CLIENTE (dueño), GESTOR_INVENTARIO | Cancela y libera stock en Django (RN-10, RN-14) | 200, 403, 404, 409 |
| GET `/api/mis-reservas` y `/api/mis-reservas/{id}` | CLIENTE | Reservas propias con aislamiento RN-14 (HU-08) | 200, 401, 403, 404 |
| GET `/api/mis-comprobantes` y `/api/mis-comprobantes/{id}` | CLIENTE | Comprobantes propios + bandera `puede_devolver` (HU-09, RN-14) | 200, 401, 403, 404 |
| GET `/api/admin/rentabilidad-ferias` | ADMIN | Vista Admin 2 (HU-11): comparativa RN-08/RN-09 + 8 rubros | 200, 400, 401, 403 |
| GET `/api/admin/auditoria-caja` | ADMIN | Vista Admin 3 (HU-12): cierres y faltantes por responsable | 200, 400, 401, 403 |
| GET `/api/admin/auditoria-anulaciones` | ADMIN | Vista Admin 3 (HU-12): historial ANULADA / CAMBIADA | 200, 400, 401, 403 |

### Verificación final, limpieza de temporales, Commit 3 y `push` del PR 9

Antes de commitear, elimina los dos `.txt` temporales del benchmark (sus datos ya viven en `docs/decisiones/03-generacion-datos-100k-e-indices.md`) y verifica por última vez ambas suites `pytest`:

```powershell
# 1. Borrar archivos temporales de benchmark si están en la raíz
Remove-Item explain_antes.txt, explain_despues.txt -ErrorAction SilentlyContinue

# 2. Verificación final de ambas suites de pruebas
docker compose exec backend-django pytest
docker compose exec backend-flask pytest

# 3. Commit 3 y push del PR 9
git status
git add docs/decisiones/ docs/especificaciones-tecnicas.md
git commit -m "docs(arquitectura): agregar 3 documentos de decisiones con EXPLAIN ANALYZE y especificaciones tecnicas"
git push -u origin feat/seed-100k-indices-y-decisiones
```
## Título y descripción para el merge del PR 9 en GitHub

### Título del PR / merge

```text
feat(db-docs): seed masivo 100k con COPY, indices EXPLAIN ANALYZE, decisiones y especificaciones tecnicas
```

### Descripción para el PR / merge

```markdown
## Resumen

Cierra la **Fase 2 (Backends Django + Flask + PostgreSQL)** incorporando el generador reproducible de datos masivos (`≥ 100 000` registros por tabla de dominio mediante `COPY`), índices en PostgreSQL justificados empíricamente con `EXPLAIN (ANALYZE, BUFFERS)` antes y después, los 3 documentos de Decisiones con alternativas descartadas y las Especificaciones Técnicas con contrato REST y diagramas Mermaid.

## Cambios principales

- **Carga masiva reproducible (`scripts/seed_100k.py`, `scripts/benchmark_explain.sql`):**
  - Inserta entre `100 000` y `120 000` registros coherentes en las **16 tablas de dominio** (`~1.64M` filas) respetando las reglas `RN-01` a `RN-14` y conservando intactos los 3 catálogos fijos (`core.roles`, `core.categorias_producto`, `ops.tipos_gasto`).
  - Incluye 5 cuentas demo (una por rol) y sincronización de secuencias + `ANALYZE`.
- **Índices justificados con `EXPLAIN ANALYZE` (`core` + `ops`):**
  - Django (`apps/catalogo/migrations/0004_indices_rendimiento_100k.py`): `idx_disenos_alertas_deficit` y `idx_disenos_titulo_trgm` (`pg_trgm`).
  - Flask/Alembic (`indices rendimiento 100k`): `idx_ventas_anulaciones_fecha`, `idx_cierres_con_diferencia_fecha`, `idx_reservas_feria_fecha`, `idx_ferias_nombre_trgm` y `idx_ferias_ciudad_trgm`.
  - Mejoras reales medidas sobre 100k–120k filas: **Q1** `10.827 ms → 0.159 ms` (`68.1×`), **Q2** `38.750 ms → 2.894 ms` (`13.4×`), **Q3** `23.462 ms → 0.131 ms` (`179.1×`), **Q4** `1.294 ms → 0.122 ms` (`10.6×`), **Q5** `6.259 ms → 0.121 ms` (`51.7×`), **Q6** `45.670 ms → 1.834 ms` (`24.9×`).
- **Documentación de arquitectura (`docs/`):**
  - `docs/decisiones/01-reparto-django-flask.md`
  - `docs/decisiones/02-autenticacion-compartida-rs256.md`
  - `docs/decisiones/03-generacion-datos-100k-e-indices.md`
  - `docs/especificaciones-tecnicas.md` (contrato REST completo + diagramas Mermaid de componentes, modelo ER y flujos de autenticación por contraseña, GitHub OAuth y Google OAuth).

## Verificación

- [x] Conteo verificado en PostgreSQL: 16 tablas de dominio con `100 000–120 000` filas y 3 catálogos fijos.
- [x] `EXPLAIN (ANALYZE, BUFFERS)` ejecutado antes y después de las migraciones de índices.
- [x] `docker compose exec backend-django pytest` (`25 passed`).
- [x] `docker compose exec backend-flask pytest` (`27 passed`).
```
