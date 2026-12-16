# Decisión 02 · Autenticación única compartida (JWT RS256, Contraseña, GitHub y Google OAuth)

- **Estado:** Aceptada e implementada
- **Fecha:** 2026-12-15
- **Alcance:** Inicio de sesión único y control de acceso por rol/dueño en Django y Flask

---

## 1. Contexto
El usuario debe iniciar sesión **una sola vez** (con correo/contraseña, GitHub OAuth o Google OAuth) y operar de forma transparente contra endpoints de **Django** y **Flask**, compartiendo la misma identidad, los 5 roles (`PRODUCTOR`, `CAJERA`, `GESTOR_INVENTARIO`, `CLIENTE`, `ADMIN`) y el mismo aislamiento de privacidad (`RN-14`), diferenciando estrictamente `401` (no autenticado) de `403` (sin permisos).

## 2. Decisión
Centralizar la **emisión de identidad en Django** (`apps/identidad`) y verificar los tokens de forma **asimétrica (`JWT RS256`)** en ambos backends:
- **Par de llaves RSA-2048 (`secrets/` fuera de Git):** solo **Django** monta `jwt_private.pem` para firmar tokens; **Flask** únicamente monta `jwt_public.pem` para verificar firmas, `iss`, `aud`, `exp` y `type="access"` sin llamadas HTTP por petición hacia Django.
- **Tres métodos sobre una sola tabla de usuarios (`core.usuarios` + `core.identidades_oauth`):**
  1. *Contraseña:* hash con **Argon2id** y rate limiting de inicio de sesión (`429 LOGIN_RATE_LIMIT`).
  2. *GitHub OAuth* y *Google OAuth:* flujo **Authorization Code** con `state` firmado de 5 minutos contra CSRF; si el correo verificado ya existe en `core.usuarios`, se vincula el proveedor a la misma cuenta sin duplicar roles. El callback redirige al frontend con un `exchange_code` efímero de un solo uso (60 s) que React intercambia por `POST /api/auth/oauth/exchange` para nunca exponer el JWT en la URL ni en el historial del navegador.
- **Sesiones y revocación:** `access_token` de vida corta (`20 min`) enviado por `Authorization: Bearer` y `refresh_token` en cookie `HttpOnly` (`SameSite=None; Secure`, `path=/api/auth`), necesario para que el navegador envíe la cookie entre los orígenes `stickers.*`, `admin.stickers.*` y `backend.stickers.*` sobre HTTPS. Estos valores coinciden con la configuración de producción (`.env.prod`). Al cerrar sesión (`/api/auth/logout`) o cuando `ADMIN` modifica rol o desactiva una cuenta (`PATCH /api/admin/usuarios/{id}/`), Django incrementa `token_version`, invalidando de inmediato renovaciones previas.
- **Autorización por capas:** `@require_roles` (Django) y `@requires_auth` (Flask) verifican autenticación (`401`) y rol (`403`); la propiedad de recurso (`RN-01`, `RN-14`) se valida en la capa de servicios.

## 3. Alternativas descartadas y por qué
1. **JWT simétrico con `HS256` (misma clave secreta en Django y Flask):**
   - *Por qué se descartó:* viola el principio de mínimo privilegio; un compromiso en Flask permitiría falsificar tokens de `ADMIN` para Django. Con `RS256`, Flask solo puede verificar, nunca emitir.
2. **Sesiones de Django en BD con introspección HTTP en cada petición desde Flask:**
   - *Por qué se descartó:* agrega un salto de red interno y una consulta SQL por cada request al POS rápido en feria, creando un cuello de botella y acoplamiento fuerte en lectura.
3. **Autenticación independiente (dos tablas de usuarios o dos logins separados):**
   - *Por qué se descartó:* rompe el requisito de inicio de sesión único y desincroniza roles/permisos entre ambos backends.
4. **Enviar el `access_token` en query string al volver de GitHub/Google OAuth:**
   - *Por qué se descartó:* filtra el token en logs de Nginx, historial del navegador y cabeceras `Referer`.

## 4. Consecuencias y compromisos
- **Ventajas:** verificación en Flask en microsegundos sin consultar BD ni llamar a Django, un solo emisor confiable y flujo OAuth seguro frente a CSRF y filtración en URL.
- **Compromiso asumido:** un `access_token` ya emitido sigue siendo válido hasta expirar (`20 min`) tras un cambio de rol, mientras que el `refresh_token` queda revocado al instante por `token_version`. Para el tamaño y modelo de amenaza del negocio, una ventana máxima de 20 minutos es aceptable frente al costo de mantener una lista negra compartida en Redis.