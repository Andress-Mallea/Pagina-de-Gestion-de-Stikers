# Decisión 05: Arquitectura por features, aislamiento estricto de 5 roles y panel de administración propio multi-subdominio

- **Estado:** Aceptada e implementada
- **Contexto del proyecto:** Requisitos #2 (Autorización en backends), #3 (4+ roles con vistas propias), #7 (Panel de administración propio de 3+ vistas) y #11 (Subdominio `admin.*` separado)

## Contexto y problema

A partir de las entrevistas del dominio (`E1`, `E2`, `E3`) se definieron 5 roles con responsabilidades disjuntas: `PRODUCTOR`, `CAJERA`, `GESTOR_INVENTARIO`, `CLIENTE` y `ADMIN`. El proyecto prohíbe reutilizar el panel admin por defecto de Django y exige un panel propio de al menos 3 vistas que además debe poder servirse en un subdominio dedicado (`admin.*`), consumiendo datos tanto de Django (`core`) como de Flask (`ops`).

## Decisión adoptada

1. **Organización por funcionalidad (`features/` + `shared/` + `app/`):**
   - `frontend/src/app/`: punto de composición (`router.jsx`, `roleConfig.js`, `Layout.jsx`).
   - `frontend/src/features/{auth,cliente,productor,inventario,cajera,admin}/`: cada rol encapsula sus propias `pages/`, `components/`, `api/` y `styles/`. Ninguna feature importa archivos internos de otra.
   - `frontend/src/shared/`: piezas transversales sin lógica de negocio (`httpClient.js`, `endpoints.js`, `DataTable`, `Modal`, `AsyncCombobox`, `ImageThumbnail`, `useServerTableParams`, `formErrors.js`).
2. **Aislamiento de rutas y *code splitting* (`React.lazy` + `Suspense`):**
   - Cada rama de rol en React Router 7 (`/productor/*`, `/cajera/*`, `/inventario/*`, `/cliente/*`, `/admin/*`) está envuelta por `ProtectedRoute` y `RoleGuard`. Si un usuario intenta navegar manualmente a la URL de otro rol, recibe una vista de bloqueo `403` sin montar el componente ni disparar sus consultas.
   - Todas las páginas se cargan con `React.lazy`, de modo que un `CLIENTE` nunca descarga el bundle de **Caja Rápida** ni del panel `ADMIN`.
   - Se mantiene como principio explícito que `RoleGuard` y `ROLE_NAVIGATION` solo aíslan la interfaz: toda autorización real (rol y propiedad del recurso) se valida en Django y Flask (`401`/`403`).
3. **Panel de administración propio en 3 vistas unificadas y soporte `VITE_APP_MODE`:**
   - **Admin 1 (`/admin/inventario-ranking`, `HU-10`):** comparativa de stock, mermas, alertas y ranking paginado contra Django (`GET /api/admin/inventario-ranking/`).
   - **Admin 2 (`/admin/rentabilidad`, `HU-11`):** rentabilidad por feria, reparto `RN-08`, indicador `+20%` (`RN-09`) y modal de desglose de 8 rubros contra Flask (`GET /api/admin/rentabilidad-ferias`).
   - **Admin 3 (`/admin/auditoria-usuarios`, `HU-12`):** cuadre de caja y bitácora de anulaciones (Flask) junto con matriz de roles y gestión de usuarios sincronizada por JWT RS256 (Django).
   - El mismo proyecto React y `frontend/Dockerfile` multi-stage (`node:22-alpine` → `nginx:1.27-alpine`) aceptan `ARG VITE_APP_MODE` (`all` o `admin`) junto con `isAdminSubdomain()` para servir la app operativa y `admin.*` sin duplicar código.

## Alternativas descartadas

| Alternativa | Por qué se descartó |
|---|---|
| **Carpetas planas por tipo (`pages/`, `components/`, `api/`)** | Con 5 roles, 14 vistas y ~15 modales se mezclan archivos de distintos actores, dificultando garantizar el aislamiento y el mantenimiento. |
| **Dos proyectos React separados (`frontend-app` y `frontend-admin`)** | Duplicaría `AuthContext`, `httpClient`, `DataTable`, `Modal`, `AsyncCombobox` y el sistema de diseño; cualquier arreglo de sesión o CSS tendría que replicarse en dos repositorios. |
| **Personalizar el Admin nativo de Django** | Prohibido por el requisito #7 y técnicamente insuficiente para consultar el esquema `ops` y la analítica financiera que viven en Flask. |
| **Vistas compartidas ocultando botones según rol** | Incumple el requisito #3 de vistas separadas por rol y aumenta el riesgo de filtrar fragmentos visuales o endpoints de un rol a otro. |

## Consecuencias y verificación

- **Trade-off:** requiere mantener actualizada la frontera entre `features/` y `shared/` y construir dos imágenes/builds de Nginx en despliegue cuando se separa el subdominio `admin.*` mediante `VITE_APP_MODE`.
- **Verificación:** pruebas automatizadas en `frontend/src/tests/RoleGuard.test.jsx` (bloqueo `403` para `CLIENTE` y `CAJERA` sobre `/admin/*`, acceso exclusivo para `ADMIN`) y validación manual navegando entre los 5 roles.