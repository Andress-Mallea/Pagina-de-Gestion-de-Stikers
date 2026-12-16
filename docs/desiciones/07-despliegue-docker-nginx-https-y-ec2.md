# Decisión 07 · Despliegue en Producción (Docker Compose, Nginx HTTPS, 4 Subdominios y Afinamiento en AWS EC2)

- **Estado:** Aceptada, desplegada y verificada en internet
- **Fecha:** 2026-12-16
- **Alcance:** Requisito #9 (PostgreSQL y Docker Compose en dos comandos) y Requisito #11 (Despliegue en internet con HTTPS, subdominios y OAuth operativo)

---

## 1. Contexto y problema

El sistema debía pasar de desarrollo local a producción real en internet sobre una instancia **AWS EC2 Ubuntu** con recursos limitados (~908 MiB de RAM y volumen raíz inicial de 8 GiB, además de ciclo de vida efímero por entorno de laboratorio). El despliegue debía cumplir cuatro exigencias simultáneas:

1. Separar en **4 subdominios sobre HTTPS** la aplicación principal (`stickers.*`), el panel de administración propio (`admin.stickers.*`), la API Django (`backend.stickers.*`) y la API Flask (`servicios.stickers.*`).
2. Operar con servidores de producción (Gunicorn + builds estáticos de React servidos por Nginx) y aislar PostgreSQL sin puertos públicos.
3. Mantener operativos sobre HTTPS los tres métodos de ingreso (contraseña, GitHub OAuth y Google OAuth), las renovaciones de sesión entre subdominios y el servicio de imágenes `/media/`.
4. Soportar la carga reproducible del benchmark de **100 000+ registros por tabla** (~1.64 millones de filas) y la reconstrucción rápida en dos comandos.

## 2. Decisión adoptada

1. **Topología de red aislada y proxy inverso Nginx 1.27 (`docker-compose.prod.yml`):**
   - Únicamente `stickers_nginx` publica los puertos `80` (redirección `301` a HTTPS + desafío `/.well-known/acme-challenge/`) y `443` (TLS).
   - Se separan dos redes Docker: `proxy_net` (bridge para Nginx, frontends estáticos, backends y Certbot) y `backend_net` (`internal: true`, sin salida ni puertos expuestos) exclusiva para la comunicación con `stickers_postgres:5432`.
   - Enrutamiento por subdominio con regla prioritaria regex para `/api/ferias/*/conteos` hacia Django y servicio directo de `/media/*` desde el volumen compartido `django_media` en modo solo lectura (`/var/www/media:ro`), sin pasar por Gunicorn.
2. **Emisión TLS en dos etapas y respaldo portátil de certificados:**
   - Se utiliza Certbot con desafío `--webroot` (perfil `certbot`) arrancando primero Nginx con `http-bootstrap.conf.template` y conmutando a `prod-https.conf.template` tras emitir el certificado `stickers-prod` para los 4 subdominios de FreeDNS.
   - El volumen `certbot_conf` se empaqueta en `certs-backup.tar.gz` junto a `.env.prod` y `secrets/` fuera de Git para restaurar HTTPS en minutos en una nueva instancia EC2 sin agotar límites de tasa de Let's Encrypt.
3. **Hardening HTTP, CORS y sesiones multi-subdominio:**
   - Nginx reenvía `Host`, `X-Real-IP`, `X-Forwarded-For` y `X-Forwarded-Proto`; Django activa `SECURE_PROXY_SSL_HEADER` y Flask aplica `ProxyFix`.
   - `CORS_ALLOWED_ORIGINS` restringido estrictamente a los subdominios reales (sin `*`), `refresh_token` con `HttpOnly`, `Secure` y `SameSite=None` (necesario al estar `chickenkiller.com` en la Public Suffix List), y `POST /api/auth/logout` devolviendo `204 No Content` sin cuerpo (`HttpResponse(status=204)`).
   - Mínimo privilegio en secretos: `secrets/jwt_private.pem` (`chmod 600`) solo se monta en Django; Flask únicamente monta `jwt_public.pem` (`:ro`).
4. **Dimensionamiento de recursos en EC2 y orquestación en dos comandos:**
   - Ampliación del volumen EBS raíz de `8 GiB` a **`16 GiB`** (`growpart` + `resize2fs`), archivo **swap** (`512 MiB`–`1 GiB`), limpieza de caché de compilación (`docker builder prune -af`) y afinamiento de Gunicorn a `GUNICORN_WORKERS=1` y `GUNICORN_THREADS=2` para evitar caídas por `OOMKilled` y `DiskFull` durante el `COPY` masivo.
   - Orquestación oficial documentada en dos comandos: `docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build` y `docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend-django python /app/scripts/seed_100k.py --truncate`.

## 3. Alternativas descartadas y por qué

| Alternativa | Por qué se descartó |
|---|---|
| **Ejecutar servidores de desarrollo (`runserver`, `flask run`, `vite dev`) o exponer los puertos `5432`/`8000`/`5000`** | Incumple las reglas de producción, expone la base de datos a internet y no soporta concurrencia ni terminación TLS limpia. |
| **Un único dominio con prefijos de ruta (`/admin`, `/django`, `/flask`)** | Incumple el requisito de subdominios separados y no prueba el comportamiento real de CORS, cookies y callbacks OAuth entre orígenes distintos. |
| **Desplegar en PaaS gratuitos separados (Vercel + Render + BD externa)** | Introduce *cold starts*, fragmenta la red interna (`POST /api/internal/inventario/movimientos/` viajaría por internet público) y complica cumplir el levantamiento unificado con Docker Compose. |
| **Servir `/media/` a través de Django/Gunicorn o migrar a S3** | Servir archivos binarios desde Gunicorn desperdicia el único worker disponible en EC2; S3 añade dependencias IAM/facturación innecesarias cuando un volumen Docker compartido con Nginx en `:ro` resuelve el caso de forma limpia y reproducible. |
| **Mantener EBS de `8 GiB`, `0 B` de swap y cookies `SameSite=Lax`** | Causó `OOMKilled` (signal 9) y `DiskFull` en EC2 durante `seed_100k.py`, y bloqueaba el envío de `refresh_token` entre `stickers.*` y `backend.stickers.*` sobre HTTPS. |

## 4. Consecuencias y verificación

- **Trade-off:** correr con `GUNICORN_WORKERS=1` y `GUNICORN_THREADS=2` prioriza la estabilidad de memoria en instancias de ~1 GB de RAM frente a paralelismo de CPU intensivo, escalable subiendo `GUNICORN_WORKERS` en `.env.prod` si crece la instancia.
- **Verificación en producción:** `curl` sobre los 4 subdominios HTTPS (redirección `301` desde `:80`, `200` en `/api/health`, prioridad de `/api/ferias/1/conteos/` hacia Django), `ss -tlnp` confirmando solo `:80` y `:443` abiertos, `psql` verificando `100 000`–`120 000` filas en las 16 tablas de dominio y pruebas E2E en navegador con contraseña, GitHub OAuth, Google OAuth, `F5` (refresh por cookie) y `logout` (`204` vacío).