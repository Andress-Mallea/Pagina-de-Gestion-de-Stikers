# Sistema de Gestión para Negocio de Stickers y Arte en Ferias

Proyecto final desarrollado con arquitectura **Django + Flask + React + PostgreSQL**. El sistema resuelve los dolores operativos reales de un emprendimiento familiar de venta de stickers, prints, pines y llaveros en ferias de arte: cobro rápido con promociones automáticas, control de inventario pre/post feria, límites de producción y proveedores, autoría de diseños, liquidación financiera y transparencia para clientes.

> **Regla de trazabilidad:** Todo rol, regla de negocio (`REGLAS.md`), historia de usuario, vista y endpoint está respaldado por entrevistas reales del dominio.

---

## 1. Evidencia de levantamiento (Entrevistas)

| ID | Entrevistado | Rol real en el dominio | Foco principal | Archivo de evidencia |
|---|---|---|---|---|
| **E1** | Leonardo Mallea | Productor y Diseñador Principal | Preparación de ferias, plazos a proveedores, lotes de impresión, stock mínimo, mermas, autoría de diseños y conteos. | `E1_Entrevista_Leonardo.docx` |
| **E2** | Camille Mallea | Tesorera y Cajera | Cobro rápido por categorías, promo `5 × Bs 15`, estados de feria, anulaciones, gastos, reparto por tramos, umbral `+20%` y cuadre de caja. | `E2_Entrevista_Camille.docx` |
| **E3** | Cliente frecuente | Comprador en ferias de arte | Experiencia en stand, expectativas de encargos, comprobantes de compra para cambios, privacidad y límites de acceso. | `E3_Entrevista_Cliente.docx` |

---

## 2. Mapa de Roles y Aislamiento de Vistas

| Rol | Entrevista de origen | Qué puede hacer | Qué tiene bloqueado (`403` en ambos backends) | Vistas propias en React |
|---|---|---|---|---|
| **`PRODUCTOR`** *(Leonardo)* | `E1` (2.a, 2.b, 1.a, 3.a–3.c) | Crear/editar/bajar **sus propios** diseños (con imagen obligatoria) y otorgar consentimientos (`RN-01`); registrar lotes de impresión (`RN-07`) y pedidos a proveedores (`RN-02`); aprobar/rechazar/entregar encargos según contenido (`RN-12`). | Editar diseños ajenos sin consentimiento; registrar ventas, anulaciones, gastos o liquidaciones de caja; panel admin. | `Mis Diseños y Autoría`, `Lotes y Proveedores`, `Encargos` |
| **`CAJERA`** *(Camille)* | `E2` (1.a–4.b) | Operar POS rápido por 7 categorías con promo automática y vuelto (`RN-05`, `RN-06`); cambiar estado de feria (`RN-03`); anular/cambiar ventas en `EN_CURSO` (`RN-04`); registrar gastos, cierre de caja y liquidar feria (`RN-08`, `RN-09`). | Editar/bajar diseños ajenos; modificar lotes de impresión o conteos de inventario de producción; panel admin. | `POS Feria`, `Gestión de Ferias y Anulaciones`, `Gastos y Liquidación` |
| **`GESTOR_INVENTARIO`** *(Andrés)* | `E1` (1.b, 2.a, 2.b, 3.b, 4.a, 4.b), `E2` (2.c) | Gestionar **sus propios** diseños (`RN-01`); registrar conteos pre/post feria (`RN-13`); registrar mermas por categoría (`RN-11`). *(La gestión operativa de reservas `RN-10` fue retirada el 2026-12-15.)* | Editar diseños de otro autor sin consentimiento; liquidar finanzas o modificar ventas/gastos; panel admin. | `Conteos Pre/Post Feria`, `Mermas y Stock`, `Mis Diseños y Autoría` |
| **`CLIENTE`** *(Comprador)* | `E3` (2.a–2.d, 3.b–3.c, 4.a–4.b) | Ver catálogo público con imágenes y reglas de contenido del artista; crear y consultar **solo sus propios** encargos (`NUEVO` o `EXISTENTE`, `RN-12`); consultar **solo sus propios** comprobantes de compra (`RN-14`). | Ver pedidos o comprobantes de otros clientes; ver movimientos internos, stock interno, costos, gastos o reportes (`403`). | `Catálogo y Reglas`, `Mis Encargos`, `Mis Comprobantes` |
| **`ADMIN`** *(Panel propio)* | `E1` (4.a), `E2` (3.b, 4.a, 4.b) | Acceder a las **3 vistas propias de administración** en subdominio dedicado: comparativa de inventario y ranking; gastos vs. ganancias e indicador `+20%`; auditoría de cuadre de caja, anulaciones y gestión de usuarios/roles. | No reemplaza la autoría de diseños ajenos sin consentimiento (`RN-01`); el admin por defecto de Django queda deshabilitado. | `Admin: Inventario y Ranking`, `Admin: Rentabilidad Ferias`, `Admin: Auditoría y Usuarios` |

---

## 3. Historias de Usuario (para GitHub Projects)

| ID | Rol | Historia (Necesidad y propósito) | Criterios de aceptación | Origen | GitHub Projects |
|---|---|---|---|---|---|
| **HU-01** | `CAJERA` | Quiero registrar ventas rápidas seleccionando solo la categoría del producto para cobrar sin errores en stand lleno y calcular el vuelto automáticamente. | • Soporta los 7 tipos de producto sin elegir diseño.<br>• Aplica `5 × Bs 15` en servidor excluyendo paquetes.<br>• Descuenta sticker regalo con arte grande (`RN-06`).<br>• Emite comprobante con código único y calcula vuelto. | `E2` (1.a, 1.b) | Issue `#HU-01` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-02** | `CAJERA` | Quiero anular o cambiar una venta únicamente mientras la feria está en curso para atender arrepentimientos o productos dañados con registro del responsable. | • Permite anulación/cambio solo en `EN_CURSO`.<br>• Responde `422` fuera de `EN_CURSO` (`RN-04`).<br>• Registra usuario responsable y reingresa/reemplaza stock. | `E2` (2.b), `E3` (3.c) | Issue `#HU-02` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-03** | `PRODUCTOR` | Quiero gestionar mis diseños (con imagen) y otorgar/revocar consentimientos de autoría para impedir que otro edite o dé de baja mi arte sin autorización. | • CRUD completo sobre diseños propios con imagen validada.<br>• Intento ajeno sin consentimiento responde `403` (`RN-01`).<br>• Lista paginada/filtrada/ordenada en servidor. | `E1` (2.a, 2.b) | Issue `#HU-03` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-04** | `PRODUCTOR` | Quiero registrar lotes de impresión y pedidos a proveedores validando límites y plazos previos a la feria para evitar sobreproducción y retrasos. | • Rechaza con `422` pedidos `<30` días (pines/llaveros) o `<7` días (artes grandes) (`RN-02`).<br>• Rechaza lotes sobre el máximo de `REGULAR`/`FAVORITO` (`RN-07`).<br>• Alerta diseños bajo stock mínimo. | `E1` (1.a, 3.a) | Issue `#HU-04` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-05** | `GESTOR_INVENTARIO` | Quiero registrar conteos de stock antes y después de cada feria para calcular unidades vendidas por diferencia sin errores de sobrante. | • Registra conteo inicial y final por producto.<br>• Rechaza con `422` si `final > inicial + reimpresiones` (`RN-13`).<br>• Calcula diferencia vendida automáticamente. | `E1` (1.a, 1.b, 4.b) | Issue `#HU-05` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-06** | `GESTOR_INVENTARIO` | Quiero registrar mermas y defectos aplicando las reglas de precio o pérdida por categoría para mantener stock real y evitar vender artes dañados. | • Stickers vendibles a `Bs 1`; pines/llaveros hasta `80%` desc.<br>• Rechaza con `422` vender arte dañado con descuento (`RN-11`). | `E1` (3.b) | Issue `#HU-06` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-07** | `CAJERA` | Quiero gestionar los estados de una feria, registrar los 8 rubros de gasto y liquidarla para obtener la ganancia neta y el reparto personal por tramos. | • Valida transiciones de estado (`RN-03`).<br>• Registra los 8 tipos de gasto.<br>• Calcula ganancia neta, reparto (`>1800`, `1500–1800`, `≤1500`) y fondo común (`RN-08`). | `E2` (2.a, 3.a) | Issue `#HU-07` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-08** | `CLIENTE` | Quiero consultar el catálogo con las reglas del artista y crear/ver solo mis encargos (`NUEVO` o `EXISTENTE`) sin exponer mis datos. | • Encargo con contenido prohibido devuelve `422` (`RN-12`).<br>• Acceso a encargos ajenos devuelve `403` (`RN-14`).<br>• Rutas históricas de reservas responden `410 Gone` por retiro (`RN-10`). | `E3` (2.a, 2.b, 2.d, 4.a, 4.b), `E2` (2.c), `E1` (3.c) | Issue `#HU-08` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-09** | `CLIENTE` | Quiero ver únicamente mis comprobantes de compra en feria para respaldar cambios o devoluciones mientras el evento sigue activo. | • Lista solo comprobantes del usuario autenticado (`RN-14`).<br>• Muestra si la feria sigue `EN_CURSO` para devolución (`RN-04`).<br>• Bloquea con `403` cualquier ruta de costos, gastos o movimientos. | `E3` (3.b, 3.c, 4.a, 4.b) | Issue `#HU-09` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-10** | `ADMIN` *(Vista 1)* | Quiero ver la comparativa de inventario antes/después por feria y el ranking de productos para decidir qué diseños reimprimir. | • Paginación, filtrado y ordenamiento en servidor (100 000+ filas).<br>• Agrupa productos en más vendidos, movimiento medio y sin movimiento. | `E1` (4.a) | Issue `#HU-10` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-11** | `ADMIN` *(Vista 2)* | Quiero ver gastos frente a ganancias por feria con el indicador del `+20%` para decidir a qué ferias vale la pena volver. | • Lista detallada de gastos y ventas por feria.<br>• Calcula margen y bandera `recomendada_volver` (`RN-09`). | `E2` (3.a, 3.b) | Issue `#HU-11` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-12** | `ADMIN` *(Vista 3)* | Quiero auditar el cuadre de caja (ventas registradas por usuario vs. efectivo contado) y administrar usuarios y roles para detectar faltantes y controlar accesos. | • Compara suma de ventas registradas vs. caja declarada por responsable.<br>• Permite asignar/cambiar roles sincronizados entre Django y Flask.<br>• Muestra bitácora de anulaciones y ajustes de stock. | `E2` (4.a, 4.b) | Issue `#HU-12` · Inicio: `12/14/2026` · Límite: `12/16/2026` |

---

## 4. Matriz de Trazabilidad Completa

*(Reparto de servicios implementado: **Django** gestiona identidad RS256/OAuth, catálogo, media, autoría, producción, inventario, conteos, encargos y administración de usuarios/stock en esquema `core`; **Flask** gestiona operación en vivo de ferias, POS rápido, anulaciones, gastos, liquidación, comprobantes y auditoría financiera en esquema `ops`.)*

| Entrevista | HU | Regla / Rol | Issue | Endpoint (Backend real) | Prueba automática (`pytest`) |
|---|---|---|---|---|---|
| `E1` (2.a, 2.b) | `HU-03` | `RN-01` · `PRODUCTOR` / `GESTOR_INVENTARIO` | `#HU-03` | **Django:** `PATCH /api/disenos/{id}/`, `POST /api/disenos/{id}/consentimientos/` | `django/tests/test_reglas_disenos.py::test_rn01_bloquea_edicion_ajena_sin_consentimiento` |
| `E1` (1.a) | `HU-04` | `RN-02` · `PRODUCTOR` | `#HU-04` | **Django:** `POST /api/pedidos-proveedor/` | `django/tests/test_reglas_produccion.py::test_rn02_rechaza_pedido_fuera_de_plazo` |
| `E2` (2.a), `E1` (4.b) | `HU-07` | `RN-03` · `CAJERA` | `#HU-07` | **Flask:** `PATCH /api/ferias/{id}/estado` | `flask/tests/test_reglas_ferias.py::test_rn03_bloquea_transicion_y_venta_tras_liquidar` |
| `E2` (2.b), `E3` (3.b, 3.c) | `HU-02`, `HU-09` | `RN-04` · `CAJERA` / `CLIENTE` | `#HU-02` | **Flask:** `POST /api/ventas/{id}/anular` | `flask/tests/test_reglas_ventas.py::test_rn04_rechaza_anulacion_en_feria_cerrada` |
| `E2` (1.a, 1.b, 4.b) | `HU-01` | `RN-05` · `CAJERA` | `#HU-01` | **Flask:** `POST /api/ferias/{id}/ventas` | `flask/tests/test_reglas_ventas.py::test_rn05_calcula_promo_5x15_automatica_y_excluye_paquetes` |
| `E2` (1.b), `E1` (3.b) | `HU-01` | `RN-06` · `CAJERA` | `#HU-01` | **Flask:** `POST /api/ferias/{id}/ventas` | `flask/tests/test_reglas_ventas.py::test_rn06_descuenta_sticker_regalo_atomicamente` |
| `E1` (3.a) | `HU-04` | `RN-07` · `PRODUCTOR` | `#HU-04` | **Django:** `POST /api/lotes-impresion/`, `GET /api/inventario/alertas/` | `django/tests/test_reglas_produccion.py::test_rn07_valida_limites_lote_regular_y_favorito` |
| `E2` (3.a) | `HU-07` | `RN-08` · `CAJERA` | `#HU-07` | **Flask:** `POST /api/ferias/{id}/gastos`, `POST /api/ferias/{id}/liquidar` | `flask/tests/test_reglas_finanzas.py::test_rn08_calcula_reparto_por_los_tres_tramos` |
| `E2` (3.b) | `HU-11` | `RN-09` · `ADMIN` | `#HU-11` | **Flask:** `GET /api/admin/rentabilidad-ferias` | `flask/tests/test_reglas_finanzas.py::test_rn09_evalua_umbral_rentabilidad_20_porciento` |
| `E2` (2.c), `E3` (2.a, 2.b) | `HU-08` | `RN-10` · funcionalidad retirada | `#HU-08` | **Flask:** `/api/ferias/{id}/reservas`, `/api/reservas/*`, `/api/mis-reservas*` y `/api/ferias/disponibles` (`410 Gone`) | `flask/tests/test_reglas_reservas.py::test_rutas_reservas_retiradas_devuelven_410_gone_con_contrato_estandar` |
| `E1` (3.b) | `HU-06` | `RN-11` · `GESTOR_INVENTARIO` | `#HU-06` | **Django:** `POST /api/mermas/` | `django/tests/test_reglas_inventario.py::test_rn11_bloquea_venta_arte_danado_y_desc_excesivo` |
| `E1` (3.c), `E3` (2.d) | `HU-08` | `RN-12` · `CLIENTE` / `PRODUCTOR` | `#HU-08` | **Django:** `POST /api/encargos/`, `PATCH /api/encargos/{id}/estado/`, `PATCH /api/encargos/{id}/cancelar/` | `django/tests/test_reglas_encargos.py::test_rn12_rechaza_contenido_prohibido_y_devuelve_stock` |
| `E1` (1.a, 4.b) | `HU-05` | `RN-13` · `GESTOR_INVENTARIO` | `#HU-05` | **Django:** `POST /api/ferias/{id}/conteos/`, `PATCH /api/ferias/{id}/conteos/{cid}/` | `django/tests/test_reglas_inventario.py::test_rn13_rechaza_sobrante_imposible_post_feria` |
| `E3` (4.a, 4.b) | `HU-08`, `HU-09` | `RN-14` · `CLIENTE` | `#HU-08`, `#HU-09` | **Flask & Django:** `GET /api/mis-comprobantes`, `GET /api/mis-encargos/` | `flask/tests/test_autorizacion_cliente.py::test_rn14_bloquea_acceso_a_comprobantes_ajenos_y_costos` |
| `E1` (4.a) | `HU-10` | `ADMIN` (Vista 1) | `#HU-10` | **Django:** `GET /api/admin/inventario-ranking/` | `django/tests/test_admin_vistas.py::test_vista1_comparativa_y_ranking_paginado` |
| `E2` (4.a, 4.b) | `HU-12` | `ADMIN` (Vista 3) | `#HU-12` | **Flask & Django:** `GET /api/admin/auditoria-caja`, `GET /api/admin/auditoria-anulaciones`, `PATCH /api/admin/usuarios/{id}/` | `django/tests/test_admin_vistas.py::test_vista3_auditoria_y_cambio_rol_solo_admin` |

---

## 5. Despliegue en Producción (AWS EC2 + HTTPS + Docker Compose)

### 5.1 URLs en producción (HTTPS vía Let's Encrypt / Certbot)

| Componente | Subdominio HTTPS | Servicio interno |
|---|---|---|
| Aplicación principal (React 19 · modo `all`) | `https://stickers.chickenkiller.com` | `frontend:80` (build estático Nginx) |
| Panel de administración propio (React 19 · modo `admin`) | `https://admin.stickers.chickenkiller.com` | `frontend-admin:80` (build estático Nginx) |
| Backend Django (Auth RS256/OAuth, Catálogo, Media, Conteos, Encargos) | `https://backend.stickers.chickenkiller.com` | `backend-django:8000` (Gunicorn) |
| Backend Flask (Ferias, POS, Finanzas, Comprobantes, Auditoría) | `https://servicios.stickers.chickenkiller.com` | `backend-flask:5000` (Gunicorn) |

> Los tres métodos de ingreso (**usuario/contraseña con Argon2id**, **GitHub OAuth** y **Google OAuth**) emiten el mismo par de tokens `RS256` en Django y son verificados en ambos backends usando únicamente `jwt_public.pem` en Flask.

### 5.2 Comandos oficiales de producción (dos comandos)

**Requisitos previos en el servidor (fuera de Git):**

* Volumen raíz EBS de al menos **16 GiB** y archivo **swap** en instancias de 1 GB de RAM para soportar el `COPY` masivo del benchmark.
* Archivo `.env.prod` creado a partir de `.env.prod.example` con secretos reales (`POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`, `FLASK_SECRET_KEY`, `INTERNAL_API_SECRET`, credenciales OAuth de GitHub/Google) y `GUNICORN_WORKERS=1`, `GUNICORN_THREADS=2`.
* Par de claves RSA en `secrets/jwt_private.pem` (`chmod 600`) y `secrets/jwt_public.pem` (`chmod 644`), y certificados TLS emitidos en el volumen `certbot_conf`.

```bash
# Comando 1: construir y levantar PostgreSQL, Django, Flask, React (general + admin) y Nginx HTTPS
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build

# Comando 2: poblar el benchmark reproducible de 100 000+ registros por tabla de dominio
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend-django \
  python /app/scripts/seed_100k.py --truncate
```

> **Nota para instancias de 1 GB de RAM:** para minimizar la presión de memoria durante el sembrado inicial, se pueden detener temporalmente los servicios de aplicación, ejecutar el sembrado con `run --rm --no-deps` y luego reactivar con `up -d`:
>
> ```bash
> docker compose --env-file .env.prod -f docker-compose.prod.yml run --rm --no-deps \
>   --entrypoint python backend-django /app/scripts/seed_100k.py --truncate
> ```

### 5.3 Documentación técnica relacionada

* Especificaciones técnicas, diagramas y contrato REST: [`especificaciones-tecnicas-sistema-ferias.md`](./especificaciones-tecnicas-sistema-ferias.md)
* Decisiones arquitectónicas (reparto Django/Flask, auth compartida RS256, generación de 100k registros): carpeta `docs/`

---

## 6. `REGLAS.md` — Reglas de negocio complejas y trazabilidad

Este documento centraliza todas las reglas de negocio complejas del sistema de gestión para el negocio de stickers y arte en ferias. Cada regla nace de evidencia real recolectada en las entrevistas de dominio (`E1`, `E2` y `E3`) y se implementa de forma centralizada en la capa de dominio/servicios del backend correspondiente (**Django** o **Flask**), sin duplicar lógica en rutas ni en React.

### 6.1 Contrato estándar de respuestas de error

Todas las validaciones de reglas de negocio y autorización devuelven un formato JSON uniforme en ambos backends:

```json
{
  "error": {
    "codigo": "CODIGO_DE_ERROR",
    "mensaje": "Descripción clara para el usuario o cliente de la API.",
    "campo": "nombre_del_campo_o_null"
  }
}
```

### 6.2 Catálogo de reglas de negocio (RN-01 a RN-14)

| ID | Nombre corto | Origen | Cómo se valida (lógica centralizada) | Código y respuesta exacta de la API | Prueba automática (`pytest`) |
|---|---|---|---|---|---|
| **RN-01** | Consentimiento por autoría de diseño | E1 (2.a, 2.b) | Al editar o dar de baja un diseño, exige `diseno.autor_id == usuario.id` o un permiso de consentimiento activo emitido por el autor. | `403` · `{"error": {"codigo": "AUTORIA_SIN_CONSENTIMIENTO", "mensaje": "Solo el autor o alguien con su consentimiento explícito puede modificar este diseño.", "campo": "autor_id"}}` | `django/tests/test_reglas_disenos.py::test_rn01_bloquea_edicion_ajena_sin_consentimiento` |
| **RN-02** | Plazos de cierre a proveedores | E1 (1.a) | Al crear un pedido de proveedor para una feria, valida `(feria.fecha_inicio - hoy).days >= PLAZO_DIAS[categoria]` (30 días para pines/llaveros; 7 días para artes grandes). | `422` · `{"error": {"codigo": "PLAZO_PROVEEDOR_VENCIDO", "mensaje": "El pedido incumple el plazo mínimo previo a la feria para esta categoría.", "campo": "fecha_pedido"}}` | `django/tests/test_reglas_produccion.py::test_rn02_rechaza_pedido_fuera_de_plazo` |
| **RN-03** | Máquina de estados de la feria | E2 (2.a), E1 (4.b) | Transiciones válidas estrictas: `POSTULADA → CONFIRMADA → EN_CURSO → VENTAS_CERRADAS → LIQUIDADA`. Solo permite registrar ventas en `EN_CURSO` y `VENTAS_CERRADAS`; bloquea ventas en `POSTULADA`, `CONFIRMADA` y `LIQUIDADA`. | `422` · `{"error": {"codigo": "TRANSICION_FERIA_INVALIDA", "mensaje": "La transición solicitada o el registro de ventas no es válido en el estado actual de la feria.", "campo": "estado"}}` | `flask/tests/test_reglas_ferias.py::test_rn03_bloquea_transicion_y_venta_tras_liquidar` |
| **RN-04** | Ventana de anulación y cambio de ventas | E2 (2.b), E3 (3.b, 3.c) | Solo permite anular o cambiar una venta cuando `venta.feria.estado == EN_CURSO`. Registra motivo (`ARREPENTIMIENTO`, `DANIO`), usuario responsable y reingreso o reemplazo de stock. | `422` · `{"error": {"codigo": "ANULACION_FUERA_DE_FERIA", "mensaje": "No se permiten anulaciones ni devoluciones fuera de una feria en curso.", "campo": "feria_id"}}` | `flask/tests/test_reglas_ventas.py::test_rn04_rechaza_anulacion_en_feria_cerrada` |
| **RN-05** | Promo automática 5 stickers × Bs 15 sin paquetes | E2 (1.a, 1.b, 4.b) | El motor de precios agrupa stickers sueltos (`REGULAR` Bs 5 / `CHIQUITO` Bs 2) en bloques de 5 × Bs 15 y cobra el excedente a tarifa unitaria (con modo optimizado si se solicita asignar chiquitos como sobrantes). Excluye paquetes temáticos (6×15, 10×20). El precio nunca se acepta desde el cliente. | `201` (devuelve `subtotal`, `descuento_promo`, `total` y `vuelto` calculados en servidor; `422` si `monto_recibido < total`). | `flask/tests/test_reglas_ventas.py::test_rn05_calcula_promo_5x15_automatica_y_excluye_paquetes` |
| **RN-06** | Sticker promocional con arte grande | E2 (1.b), E1 (3.b) | Al vender un Arte grande con promoción activa, descuenta atómicamente 1 unidad del sticker relacionado a costo Bs 0. Rechaza la operación si no existe stock del sticker promocional. | `422` · `{"error": {"codigo": "STOCK_REGALO_INSUFICIENTE", "mensaje": "No hay stock disponible del sticker promocional asociado a este arte grande.", "campo": "sticker_regalo_id"}}` | `flask/tests/test_reglas_ventas.py::test_rn06_descuenta_sticker_regalo_atomicamente` |
| **RN-07** | Stock mínimo y límites de lote por categoría | E1 (3.a) | Valida límites configurables al crear lote: `REGULAR` (mín. stock 6, máx. lote 9) y `FAVORITO` (mín. stock 9, piezas clave 15–20, máx. lote 30). Genera alerta de reimpresión si `stock < minimo`. | `422` · `{"error": {"codigo": "LOTE_FUERA_DE_LIMITE", "mensaje": "La cantidad del lote excede el máximo permitido para esta categoría.", "campo": "cantidad"}}` | `django/tests/test_reglas_produccion.py::test_rn07_valida_limites_lote_regular_y_favorito` |
| **RN-08** | Ganancia neta y reparto por tramos al liquidar | E2 (3.a) | Calcula `ganancia_neta = base_ingresos - sum(gastos_feria)` (usa el último cierre de caja declarado, con respaldo a ventas activas). Asigna tope personal por hermano según `total_ventas`: `> 1800` → Bs 200; `1500–1800` → Bs 150 + comida especial (Bs 30–80); `≤ 1500` → Bs 150. El saldo restante pasa a fondo común. | `200` (devuelve desglose `total_ventas`, `total_gastos`, `ganancia_neta`, `asignacion_por_hermano`, `fondo_comun`). | `flask/tests/test_reglas_finanzas.py::test_rn08_calcula_reparto_por_los_tres_tramos` |
| **RN-09** | Umbral de rentabilidad de feria (+20%) | E2 (3.b) | Evalúa `total_ventas > total_gastos * (1 + MARGEN_MINIMO)` con `MARGEN_MINIMO = 0.20`. Si no supera el 20 %, marca `recomendada_volver = False`. | `200` (expone `porcentaje_margen` y booleano `recomendada_volver` en liquidación y reporte). | `flask/tests/test_reglas_finanzas.py::test_rn09_evalua_umbral_rentabilidad_20_porciento` |
| **RN-10** | Expiración de reservas sin pago y bloqueo de stock (**RETIRADA — 2026-12-15**) | E2 (2.c), E3 (2.a, 2.b) | Funcionalidad retirada por decisión explícita de la stakeholder Camille (E2). Todas las rutas de reservas (`/api/ferias/{id}/reservas`, `/api/reservas/*`, `/api/mis-reservas*`, `/api/ferias/disponibles`) devuelven `410 Gone`; se conserva `ops.reservas` y el historial de Alembic. | `410` · `{"error": {"codigo": "FUNCIONALIDAD_RETIRADA", "mensaje": "La funcionalidad de reservas (RN-10) fue retirada del sistema por decisión de negocio.", "campo": null}}` | `flask/tests/test_reglas_reservas.py::test_rutas_reservas_retiradas_devuelven_410_gone_con_contrato_estandar` |
| **RN-11** | Tratamiento de mermas por categoría | E1 (3.b) | `STICKER` defectuoso vendible → precio fijo Bs 1 (no vendible → baja como vendido). `PIN/LLAVERO` vendible → descuento máximo 80 %. `ARTE` dañado → prohibido vender con descuento; solo admite resolución `PERDIDA`. | `422` · `{"error": {"codigo": "MERMA_NO_VENDIBLE", "mensaje": "Un arte dañado no puede venderse con descuento ni excederse el 80% en pines/llaveros.", "campo": "tipo_resolucion"}}` | `django/tests/test_reglas_inventario.py::test_rn11_bloquea_venta_arte_danado_y_desc_excesivo` |
| **RN-12** | Filtro de contenido en encargos personalizados (NUEVO / EXISTENTE) | E1 (3.c), E3 (2.d) | Al crear o validar un encargo (`NUEVO` o `EXISTENTE` con cantidad ≥ 1), rechaza automáticamente si incluye etiquetas prohibidas (`NSFW`, `IMPUDICO`, `VIOLENTO`). Al aceptar o cancelar un encargo con diseño vinculado, reserva o devuelve `encargo.cantidad` unidades. | `422` · `{"error": {"codigo": "CONTENIDO_NO_APTO", "mensaje": "El encargo infringe las restricciones del artista (NSFW, impúdico o violento).", "campo": "etiqueta_contenido"}}` | `django/tests/test_reglas_encargos.py::test_rn12_rechaza_contenido_prohibido_y_devuelve_stock` |
| **RN-13** | Integridad de inventario post-feria | E1 (1.a, 4.b) | Al registrar el conteo final de una feria, valida `stock_final <= stock_inicial + reimpresiones_intermedias` por producto (no pueden sobrar unidades por encima de lo llevado). | `422` · `{"error": {"codigo": "CONTEO_FINAL_EXCEDE_INICIAL", "mensaje": "El conteo final no puede superar el stock inicial más las reimpresiones.", "campo": "cantidad_final"}}` | `django/tests/test_reglas_inventario.py::test_rn13_rechaza_sobrante_imposible_post_feria` |
| **RN-14** | Propiedad y privacidad de registros del cliente | E3 (4.a, 4.b) | Todo endpoint de encargos o comprobantes verifica `recurso.cliente_id == usuario.id` para el rol `CLIENTE`. Cualquier intento de acceder a recursos ajenos o a costos/movimientos internos devuelve `403`. | `403` · `{"error": {"codigo": "ACCESO_PRIVADO_DENEGADO", "mensaje": "No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio.", "campo": null}}` | `flask/tests/test_autorizacion_cliente.py::test_rn14_bloquea_acceso_a_comprobantes_ajenos_y_costos` |

### 6.3 Historial de conciliación y retiro de RN-10

#### Conciliación inicial de dominio

En el levantamiento inicial se detectó una diferencia real entre las expectativas del negocio y del cliente respecto a las reservas sin pagar:

- **E2 (Camille):** indicó que una reserva sin pagar se respeta durante el Día 1 y se libera el Día 2.
- **E3 (Cliente frecuente):** indicó que un plazo justo de espera sin pago es de 1 hora a 1 hora y media.

Inicialmente, la regla se parametrizó mediante la constante centralizada `RESERVA_IMPAGA_TTL_MINUTOS = 90` (con tope máximo al cierre del Día 1 de la feria).

#### Retiro de alcance (2026-12-15)

Tras validar el sistema operando de extremo a extremo con la stakeholder real (Camille, E2), se decidió retirar por completo la funcionalidad de reservas (`RN-10`):

- **Motivo de negocio:** en la operación real del stand, apartar unidades mediante reservas duplicaba esfuerzo frente al flujo de encargos, que se amplió para admitir tanto diseños `NUEVO` como pedidos de diseños `EXISTENTE` con cantidad configurable y reserva/liberación proporcional de stock (`backend-django`).
- **Decisión técnica:** todos los endpoints de reservas en Flask responden `410 Gone` (`FUNCIONALIDAD_RETIRADA`) con el contrato estándar de error. Se conservan intactos la tabla histórica `ops.reservas`, las migraciones de Alembic y `scripts/seed_100k.py` para no romper la trazabilidad ni el volumen de 100 000+ registros.
