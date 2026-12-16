# Decisión 06: Sesión JWT RS256 en memoria con cookie HttpOnly, formularios resilientes, accesibilidad y delegación de reglas al backend

- **Estado:** Aceptada e implementada
- **Contexto del proyecto:** Requisitos #1 (Autenticación única), #4 (Reglas en un solo lugar del backend), #10 (Logout hermético, formularios resilientes, móvil y teclado) y revisión con stakeholder (`E2`)

## Contexto y problema

La SPA se comunica con dos backends independientes (Django y Flask) bajo un único inicio de sesión (contraseña, GitHub OAuth y Google OAuth). En un entorno de feria, varios hermanos pueden turnarse en el mismo dispositivo o celular, por lo que cerrar sesión debe ser hermético, los formularios no deben borrar el trabajo escrito ante rechazos de negocio (`400`/`409`/`422`) y la interfaz debe poder operarse íntegramente con teclado o en pantalla móvil.

## Decisión adoptada

1. **Modelo de sesión seguro y logout hermético (`tokenStore.js`, `httpClient.js`, `AuthContext.jsx`):**
   - El `access_token` JWT (firmado `RS256` por Django y validado con clave pública por Flask) se almacena **exclusivamente en memoria JavaScript** (nunca en `localStorage`).
   - El `refresh_token` reside en una cookie `HttpOnly` gestionada por Django; al recargar la app o recibir un `401`, `httpClient.js` coordina la renovación silenciosa con `credentials: 'include'`.
   - Al ejecutar `logout()` (`POST /api/auth/logout` con respuesta `204` vacía), `AuthContext` ejecuta `clearAccessToken()`, `queryClient.clear()` y `sessionStorage.clear()`, garantizando que no quede ningún dato ni caché del usuario anterior al entrar con otro rol.
2. **Reglas de negocio en el servidor y formularios resilientes:**
   - El frontend aplica prevalidación por campo para retroalimentación inmediata (incluyendo MIME `JPG`/`PNG`/`WebP` y ≤ 5 MB en imágenes), pero nunca decide reglas del dominio: **Caja Rápida** envía cantidades y `categoria_id` a Flask y muestra el comprobante oficial (`RN-05`, `RN-06`); los precios y liquidaciones (`RN-08`, `RN-09`) se calculan exclusivamente en el servidor.
   - Ante cualquier rechazo `400`/`403`/`409`/`422`, `applyApiFormError` mapea `{ error: { codigo, mensaje, campo } }` directamente al campo correspondiente preservando intacto todo lo escrito o cargado en el carrito.
3. **Estilos encapsulados, diseño móvil y operación solo por teclado:**
   - Se adoptó **CSS Modules** (soporte nativo en Vite) con variables CSS globales para evitar colisiones de clases sin dependencias pesadas.
   - Las tablas colapsan a diseño responsivo en celular, **Caja Rápida** pasa a una columna bajo `920px`, las pestañas usan `role="tablist"`/`role="tab"`, los modales implementan trampa de foco y cierre con `Escape`, y `AsyncCombobox` implementa navegación `↑`/`↓`/`Enter`/`Escape` (el primer `Escape` cierra el desplegable sin cerrar el modal padre).
4. **Adaptación trazable a cambios de la stakeholder (`E2`):**
   - Tras pruebas reales con Camille, se retiró la funcionalidad de reservas (`RN-10`), se renombró el POS a **Caja Rápida** (filtrado estrictamente a ferias `EN_CURSO`), se ordenó el flujo de cierre financiero sobre ferias `VENTAS_CERRADAS` (`Registrar gasto` → `Declarar cierre de caja` → `Liquidar feria`), se incorporaron imágenes (`FormData` en `httpClient.js` sin sobrescribir el header `multipart/form-data`) y se amplió `EncargoModal` a modalidad `NUEVO` vs. `EXISTENTE`.

## Alternativas descartadas

| Alternativa | Por qué se descartó |
|---|---|
| **Guardar el `access_token` en `localStorage`** | Aunque simplifica la persistencia tras `F5`, deja el token expuesto a exfiltración ante cualquier vulnerabilidad XSS; mantenerlo en memoria + cookie `HttpOnly` reduce esa superficie de ataque. |
| **Duplicar cálculo de promo `5×Bs 15` o liquidación `RN-08`/`RN-09` en React** | Viola el requisito #4 (si cambia un tramo o porcentaje habría que editar frontend y backend) y permite manipular totales desde el navegador. |
| **Frameworks UI pesados (MUI / Ant Design) o CSS global plano** | Las librerías pesadas aumentan el tamaño del bundle y ocultan el control fino de foco/teclado en modales y comboboxes; CSS global sin encapsulación genera colisiones entre los 5 roles. |
| **Usar `JSON.stringify` fijo en el cliente HTTP** | Impedía subir archivos de diseño (`POST`/`PATCH /api/disenos/`); se adaptó `httpClient.js` para detectar `FormData` y delegar el boundary `multipart/form-data` al navegador. |

## Consecuencias y verificación

- **Trade-off:** recargar la página o abrir una pestaña nueva requiere una petición inicial a `/api/auth/refresh/` para rehidratar el token en memoria, lo que exige configurar correctamente cookies `SameSite`/`Secure` y CORS con credenciales en producción.
- **Verificación:** pruebas automatizadas en `frontend/src/tests/AuthLogout.test.jsx` (verifica `getAccessToken() === null`, `queryClient` vacío y `sessionStorage` limpio tras `logout`) y `DataTableAndModal.test.jsx` (cierre de `Modal` por tecla `Escape`), complementadas con pruebas manuales E2E en los 5 roles.