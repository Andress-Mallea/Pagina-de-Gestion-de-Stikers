# Sistema de Gestión para Negocio de Stickers y Arte en Ferias

Proyecto final desarrollado con arquitectura **Django + Flask + React + PostgreSQL**. El sistema resuelve los dolores operativos reales de un emprendimiento familiar de venta de stickers, prints, pines y llaveros en ferias de arte: cobro rápido con promociones automáticas, control de inventario pre/post feria, límites de producción y proveedores, autoría de diseños, liquidación financiera y transparencia para clientes.

> **Regla de trazabilidad:** Todo rol, regla de negocio (`REGLAS.md`), historia de usuario, vista y endpoint está respaldado por entrevistas reales del dominio.

---

## 1. Evidencia de levantamiento (Entrevistas)

| ID | Entrevistado | Rol real en el dominio | Foco principal | Archivo de evidencia |
|---|---|---|---|---|
| **E1** | Leonardo Mallea | Productor y Diseñador Principal | Preparación de ferias, plazos a proveedores, lotes de impresión, stock mínimo, mermas, autoría de diseños y conteos. | `E1_Entrevista_Leonardo.docx` |
| **E2** | Camille Mallea | Tesorera y Cajera | Cobro rápido por categorías, promo `5 × Bs 15`, estados de feria, anulaciones, gastos, reparto por tramos, umbral `+20%` y cuadre de caja. | `E2_Entrevista_Camille.docx` |
| **E3** | Cliente frecuente | Comprador en ferias de arte | Experiencia en stand, expectativas de reservas/encargos, comprobantes de compra para cambios, privacidad y límites de acceso. | `E3_Entrevista_Cliente.docx` |

---

## 2. Mapa de Roles y Aislamiento de Vistas

| Rol | Entrevista de origen | Qué puede hacer | Qué tiene bloqueado (`403` en ambos backends) | Vistas propias en React |
|---|---|---|---|---|
| **`PRODUCTOR`** *(Leonardo)* | `E1` (2.a, 2.b, 1.a, 3.a–3.c) | Crear/editar/bajar **sus propios** diseños y otorgar consentimientos (`RN-01`); registrar lotes de impresión (`RN-07`) y pedidos a proveedores (`RN-02`); aprobar/rechazar encargos según contenido (`RN-12`). | Editar diseños ajenos sin consentimiento; registrar ventas, anulaciones, gastos o liquidaciones de caja; panel admin. | `Mis Diseños y Autoría`, `Lotes y Proveedores`, `Encargos` |
| **`CAJERA`** *(Camille)* | `E2` (1.a–4.b) | Operar POS rápido por 7 categorías con promo automática y vuelto (`RN-05`, `RN-06`); cambiar estado de feria (`RN-03`); anular/cambiar ventas en `EN_CURSO` (`RN-04`); registrar gastos y liquidar feria (`RN-08`, `RN-09`). | Editar/bajar diseños ajenos; modificar lotes de impresión o conteos de inventario de producción; panel admin. | `POS Feria`, `Gestión de Ferias y Anulaciones`, `Gastos y Liquidación` |
| **`GESTOR_INVENTARIO`** *(Andrés)* | `E1` (1.b, 2.a, 2.b, 3.b, 4.a, 4.b), `E2` (2.c) | Gestionar **sus propios** diseños (`RN-01`); registrar conteos pre/post feria (`RN-13`); registrar mermas por categoría (`RN-11`); liberar/gestionar stock de reservas (`RN-10`). | Editar diseños de otro autor sin consentimiento; liquidar finanzas o modificar ventas/gastos; panel admin. | `Conteos Pre/Post Feria`, `Mermas y Stock`, `Reservas en Stand` |
| **`CLIENTE`** *(Comprador)* | `E3` (2.a–2.d, 3.b–3.c, 4.a–4.b) | Ver catálogo público y reglas de contenido del artista; crear y consultar **solo sus propias** reservas (`RN-10`) y encargos (`RN-12`); consultar **solo sus propios** comprobantes de compra (`RN-14`). | Ver precios/pedidos/reservas de otros clientes; ver movimientos internos, stock interno, costos, gastos o reportes (`403`). | `Catálogo y Reglas`, `Mis Reservas y Encargos`, `Mis Comprobantes` |
| **`ADMIN`** *(Panel propio)* | `E1` (4.a), `E2` (3.b, 4.a, 4.b) | Acceder a las **3 vistas propias de administración**: comparativa de inventario y ranking; gastos vs. ganancias e indicador `+20%`; auditoría de cuadre de caja y gestión de usuarios/roles. | No reemplaza la autoría de diseños ajenos sin consentimiento (`RN-01`); el admin por defecto de Django queda deshabilitado. | `Admin: Inventario y Ranking`, `Admin: Rentabilidad Ferias`, `Admin: Auditoría y Usuarios` |

---

## 3. Historias de Usuario (para GitHub Projects)

| ID | Rol | Historia (Necesidad y propósito) | Criterios de aceptación | Origen | GitHub Projects |
|---|---|---|---|---|---|
| **HU-01** | `CAJERA` | Quiero registrar ventas rápidas seleccionando solo la categoría del producto para cobrar sin errores en stand lleno y calcular el vuelto automáticamente. | • Soporta los 7 tipos de producto sin elegir diseño.<br>• Aplica `5 × Bs 15` en servidor excluyendo paquetes.<br>• Descuenta sticker regalo con arte grande (`RN-06`).<br>• Emite comprobante con código único y calcula vuelto. | `E2` (1.a, 1.b) | Issue `#HU-01` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-02** | `CAJERA` | Quiero anular o cambiar una venta únicamente mientras la feria está en curso para atender arrepentimientos o productos dañados con registro del responsable. | • Permite anulación/cambio solo en `EN_CURSO`.<br>• Responde `422` fuera de `EN_CURSO` (`RN-04`).<br>• Registra usuario responsable y reingresa/reemplaza stock. | `E2` (2.b), `E3` (3.c) | Issue `#HU-02` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-03** | `PRODUCTOR` | Quiero gestionar mis diseños y otorgar/revocar consentimientos de autoría para impedir que otro edite o dé de baja mi arte sin autorización. | • CRUD completo sobre diseños propios.<br>• Intento ajeno sin consentimiento responde `403` (`RN-01`).<br>• Lista paginada/filtrada/ordenada en servidor. | `E1` (2.a, 2.b) | Issue `#HU-03` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-04** | `PRODUCTOR` | Quiero registrar lotes de impresión y pedidos a proveedores validando límites y plazos previos a la feria para evitar sobreproducción y retrasos. | • Rechaza con `422` pedidos `<30` días (pines/llaveros) o `<7` días (artes grandes) (`RN-02`).<br>• Rechaza lotes sobre el máximo de `REGULAR`/`FAVORITO` (`RN-07`).<br>• Alerta diseños bajo stock mínimo. | `E1` (1.a, 3.a) | Issue `#HU-04` · Inicio: `12/14/2026` · Límite: `12/16/2026`  |
| **HU-05** | `GESTOR_INVENTARIO` | Quiero registrar conteos de stock antes y después de cada feria para calcular unidades vendidas por diferencia sin errores de sobrante. | • Registra conteo inicial y final por producto.<br>• Rechaza con `422` si `final > inicial + reimpresiones` (`RN-13`).<br>• Calcula diferencia vendida automáticamente. | `E1` (1.a, 1.b, 4.b) | Issue `#HU-05` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-06** | `GESTOR_INVENTARIO` | Quiero registrar mermas y defectos aplicando las reglas de precio o pérdida por categoría para mantener stock real y evitar vender artes dañados. | • Stickers vendibles a `Bs 1`; pines/llaveros hasta `80%` desc.<br>• Rechaza con `422` vender arte dañado con descuento (`RN-11`). | `E1` (3.b) | Issue `#HU-06` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-07** | `CAJERA` | Quiero gestionar los estados de una feria, registrar los 8 rubros de gasto y liquidarla para obtener la ganancia neta y el reparto personal por tramos. | • Valida transiciones de estado (`RN-03`).<br>• Registra los 8 tipos de gasto.<br>• Calcula ganancia neta, reparto (`>1800`, `1500–1800`, `≤1500`) y fondo común (`RN-08`). | `E2` (2.a, 3.a) | Issue `#HU-07` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-08** | `CLIENTE` | Quiero consultar el catálogo con las reglas del artista y crear/ver solo mis reservas y encargos para apartar piezas con plazo claro y sin exponer mis datos. | • Reserva pagada bloquea stock; impaga expira tras `TTL` y libera stock (`RN-10`).<br>• Encargo con contenido prohibido devuelve `422` (`RN-12`).<br>• Acceso a reservas/encargos ajenos devuelve `403` (`RN-14`). | `E3` (2.a, 2.b, 2.d, 4.a, 4.b), `E2` (2.c), `E1` (3.c) | Issue `#HU-08` · Inicio: `12/14/2026` · Límite: `12/16/2026`  |
| **HU-09** | `CLIENTE` | Quiero ver únicamente mis comprobantes de compra en feria para respaldar cambios o devoluciones mientras el evento sigue activo. | • Lista solo comprobantes del usuario autenticado (`RN-14`).<br>• Muestra si la feria sigue `EN_CURSO` para devolución (`RN-04`).<br>• Bloquea con `403` cualquier ruta de costos, gastos o movimientos. | `E3` (3.b, 3.c, 4.a, 4.b) | Issue `#HU-09` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-10** | `ADMIN` *(Vista 1)* | Quiero ver la comparativa de inventario antes/después por feria y el ranking de productos para decidir qué diseños reimprimir. | • Paginación, filtrado y ordenamiento en servidor (100 000+ filas).<br>• Agrupa productos en más vendidos, movimiento medio y sin movimiento. | `E1` (4.a) | Issue `#HU-10` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-11** | `ADMIN` *(Vista 2)* | Quiero ver gastos frente a ganancias por feria con el indicador del `+20%` para decidir a qué ferias vale la pena volver. | • Lista detallada de gastos y ventas por feria.<br>• Calcula margen y bandera `recomendada_volver` (`RN-09`). | `E2` (3.a, 3.b) | Issue `#HU-11` · Inicio: `12/14/2026` · Límite: `12/16/2026` |
| **HU-12** | `ADMIN` *(Vista 3)* | Quiero auditar el cuadre de caja (ventas registradas por usuario vs. efectivo contado) y administrar usuarios y roles para detectar faltantes y controlar accesos. | • Compara suma de ventas registradas vs. caja declarada por responsable.<br>• Permite asignar/cambiar roles sincronizados entre Django y Flask.<br>• Muestra bitácora de anulaciones y ajustes de stock. | `E2` (4.a, 4.b) | Issue `#HU-12` · Inicio: `12/14/2026` · Límite: `12/16/2026`  |

---

## 4. Matriz de Trazabilidad Completa

*(Reparto de servicios propuesto: **Django** gestiona identidad, catálogo, autoría, producción, inventario y administración de usuarios/stock; **Flask** gestiona operación en vivo de ferias, POS rápido, reservas, gastos, liquidación y auditoría financiera).*

| Entrevista | HU | Regla / Rol | Issue | Endpoint (Backend) | Prueba automática (`pytest`) |
|---|---|---|---|---|---|
| `E1` (2.a, 2.b) | `HU-03` | `RN-01` · `PRODUCTOR` / `GESTOR_INVENTARIO` | `#HU-03` | **Django:** `PATCH /api/disenos/{id}/`, `POST /api/disenos/{id}/consentimientos/` | `django/tests/test_reglas_disenos.py::test_rn01_bloquea_edicion_ajena_sin_consentimiento` |
| `E1` (1.a) | `HU-04` | `RN-02` · `PRODUCTOR` | `HU-04` | **Django:** `POST /api/pedidos-proveedor/` | `django/tests/test_reglas_produccion.py::test_rn02_rechaza_pedido_fuera_de_plazo` |
| `E2` (2.a), `E1` (4.b) | `HU-07` | `RN-03` · `CAJERA` | `#HU-07` | **Flask:** `PATCH /api/ferias/{id}/estado` | `flask/tests/test_reglas_ferias.py::test_rn03_bloquea_transicion_y_venta_tras_liquidar` |
| `E2` (2.b), `E3` (3.b, 3.c) | `HU-02`, `HU-09` | `RN-04` · `CAJERA` / `CLIENTE` | `#HU-02` | **Flask:** `POST /api/ventas/{id}/anular` | `flask/tests/test_reglas_ventas.py::test_rn04_rechaza_anulacion_en_feria_cerrada` |
| `E2` (1.a, 1.b, 4.b) | `HU-01` | `RN-05` · `CAJERA` | `#HU-01` | **Flask:** `POST /api/ferias/{id}/ventas` | `flask/tests/test_reglas_ventas.py::test_rn05_calcula_promo_5x15_automatica_y_excluye_paquetes` |
| `E2` (1.b), `E1` (3.b) | `HU-01` | `RN-06` · `CAJERA` | `#HU-01` | **Flask:** `POST /api/ferias/{id}/ventas` | `flask/tests/test_reglas_ventas.py::test_rn06_descuenta_sticker_regalo_atomicamente` |
| `E1` (3.a) | `HU-04` | `RN-07` · `PRODUCTOR` | `#HU-04` | **Django:** `POST /api/lotes-impresion/`, `GET /api/inventario/alertas/` | `django/tests/test_reglas_produccion.py::test_rn07_valida_limites_lote_regular_y_favorito` |
| `E2` (3.a) | `HU-07` | `RN-08` · `CAJERA` | `HU-07` | **Flask:** `POST /api/ferias/{id}/gastos`, `POST /api/ferias/{id}/liquidar` | `flask/tests/test_reglas_finanzas.py::test_rn08_calcula_reparto_por_los_tres_tramos` |
| `E2` (3.b) | `HU-11` | `RN-09` · `ADMIN` | `#HU-11` | **Flask:** `GET /api/admin/ferias/rentabilidad` | `flask/tests/test_reglas_finanzas.py::test_rn09_evalua_umbral_rentabilidad_20_porciento` |
| `E2` (2.c), `E3` (2.a, 2.b) | `HU-08` | `RN-10` · `CLIENTE` / `GESTOR_INVENTARIO` | `#HU-08` | **Flask:** `POST /api/ferias/{id}/reservas`, `POST /api/reservas/liberar-expiradas` | `flask/tests/test_reglas_reservas.py::test_rn10_libera_reserva_impaga_al_vencer_plazo` |
| `E1` (3.b) | `HU-06` | `RN-11` · `GESTOR_INVENTARIO` | `#HU-06` | **Django:** `POST /api/mermas/` | `django/tests/test_reglas_inventario.py::test_rn11_bloquea_venta_arte_danado_y_desc_excesivo` |
| `E1` (3.c), `E3` (2.d) | `HU-08` | `RN-12` · `CLIENTE` / `PRODUCTOR` | `#HU-08` | **Django:** `POST /api/encargos/`, `PATCH /api/encargos/{id}/cancelar/` | `django/tests/test_reglas_encargos.py::test_rn12_rechaza_contenido_prohibido_y_devuelve_stock` |
| `E1` (1.a, 4.b) | `HU-05` | `RN-13` · `GESTOR_INVENTARIO` | `#HU-05` | **Django:** `POST /api/ferias/{id}/conteos/` | `django/tests/test_reglas_inventario.py::test_rn13_rechaza_sobrante_imposible_post_feria` |
| `E3` (4.a, 4.b) | `HU-08`, `HU-09` | `RN-14` · `CLIENTE` | `#HU-08` | **Flask & Django:** `GET /api/mis-comprobantes`, `GET /api/mis-reservas`, `GET /api/mis-encargos/` | `flask/tests/test_autorizacion_cliente.py::test_rn14_bloquea_acceso_a_comprobantes_ajenos_y_costos` |
| `E1` (4.a) | `HU-10` | `ADMIN` (Vista 1) | `#HU-10` | **Django:** `GET /api/admin/inventario/comparativa/` | `django/tests/test_admin_vistas.py::test_vista1_comparativa_y_ranking_paginado` |
| `E2` (4.a, 4.b) | `HU-12` | `ADMIN` (Vista 3) | `#HU-12` | **Django & Flask:** `GET /api/admin/auditoria/caja`, `PATCH /api/admin/usuarios/{id}/rol/` | `django/tests/test_admin_vistas.py::test_vista3_auditoria_y_cambio_rol_solo_admin` |

---
