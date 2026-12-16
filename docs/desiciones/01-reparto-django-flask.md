# Decisión 01 · Reparto del dominio entre Django y Flask

- **Estado:** Aceptada e implementada
- **Fecha:** 2026-12-15
- **Alcance:** Arquitectura de ambos backends y propiedad de esquemas en PostgreSQL (`core` vs. `ops`)

---

## 1. Contexto
El sistema de gestión del negocio de stickers y arte en ferias debe operar con **dos backends en Python (Django y Flask)** compartiendo una única base de datos PostgreSQL y un único inicio de sesión. El dominio combina dos naturalezas distintas:
1. **Backoffice estructural y de datos maestros:** identidad, roles, catálogo de diseños, autoría con consentimientos (`RN-01`), producción, lotes (`RN-07`), pedidos a proveedor (`RN-02`), conteos (`RN-13`), mermas (`RN-11`) y encargos (`RN-12`).
2. **Operación transaccional en feria y finanzas:** ciclo de vida de ferias (`RN-03`), punto de venta rápido con promoción `5 × Bs 15` (`RN-05`), sticker regalo (`RN-06`), anulaciones (`RN-04`), reservas con `TTL` (`RN-10`, **retirada el 2026-12-15**, ver nota en la sección 2), gastos por los 8 rubros, liquidación por tramos (`RN-08`), indicador de rentabilidad `+20%` (`RN-09`) y auditoría de caja.

## 2. Decisión
Dividir el dominio por **contexto acotado y propiedad exclusiva de escritura por esquema PostgreSQL**:

| Backend | Esquema dueño (escritura) | Lectura cruzada permitida | Módulos y reglas |
|---|---|---|---|
| **Django** | `core` (migraciones Django ORM) | Solo lectura de `ops.ferias` | `identidad` (auth `RS256`, OAuth, roles), `catalogo` (`RN-01`), `produccion` (`RN-02`, `RN-07`), `inventario` (`RN-11`, `RN-13`), `encargos` (`RN-12`, `RN-14`) y Vista Admin 1 + Usuarios/Roles (`HU-10`, `HU-12`). |
| **Flask** | `ops` (migraciones Alembic aisladas en `ops.alembic_version`) | Solo lectura de `core.usuarios`, `core.categorias_producto`, `core.disenos` | `ferias` (`RN-03`), `ventas`/POS (`RN-04`, `RN-05`, `RN-06`), `finanzas` (`RN-08`, `RN-09`), `reservas` (`RN-10`, **retirada**: responde `410 Gone`) y `cliente` (`RN-14`), Vista Admin 2 y Vista Admin 3 (`HU-11`, `HU-12`). |

> **Nota (2026-12-15) — Retiro de `RN-10`:** la funcionalidad de reservas y `ReservaService` ya no está activa en Flask. Todas sus rutas (`/api/ferias/{id}/reservas`, `/api/reservas/*`, `/api/mis-reservas*`, `/api/ferias/disponibles`) responden `410 Gone` (`FUNCIONALIDAD_RETIRADA`). Se conservan la tabla histórica `ops.reservas` y las migraciones de Alembic. Las referencias a reservas en este documento se mantienen solo como contexto histórico de la decisión.

Cuando una operación de Flask necesita modificar `core.disenos` (descontar sticker regalo `RN-06`, bloquear/liberar/entregar reserva `RN-10` (**retirado**) o reingresar stock en anulación `RN-04`), **nunca escribe directo en `core`**: invoca el endpoint interno atómico de Django `POST /api/internal/inventario/movimientos/` (protegido con `X-Internal-Secret`), con bloqueo pesimista `SELECT FOR UPDATE` y compensación si falla la transacción local.

## 3. Alternativas descartadas y por qué
1. **Un solo esquema `public` con ambos backends escribiendo sobre las mismas tablas:**
   - *Por qué se descartó:* genera colisiones entre las migraciones de Django y Alembic, acopla ambos ORM a los mismos modelos y rompe la propiedad de escritura del inventario (`stock_actual` / `stock_reservado`), dificultando prevenir condiciones de carrera.
2. **Duplicar la lógica de negocio en ambos frameworks o poner todo en Django dejando Flask como proxy vacío:**
   - *Por qué se descartó:* duplica reglas y contradice la separación por responsabilidades reales; un proxy vacío no justifica la presencia de Flask ni separa el POS de baja latencia del backoffice.
3. **Dos bases de datos PostgreSQL separadas con replicación asíncrona:**
   - *Por qué se descartó:* añade complejidad operativa innecesaria (consistencia eventual en validaciones críticas de stock en vivo durante una feria) sin aportar beneficios para un despliegue monolítico contenerizado.

## 4. Consecuencias y compromisos
- **Ventajas:** migraciones 100% aisladas (`core` en Django, `ops` en Alembic), separación clara por capas (`views/routes → services → repositories → models`), cero duplicación de reglas y lectura inmediata de precios actualizados (`core.categorias_producto`) desde el POS en Flask.
- **Compromiso asumido:** las mutaciones cruzadas de stock (`RN-04`, `RN-06`) dependen de disponibilidad síncrona de Django en red interna Docker y requieren lógica de compensación (`REINGRESAR`) implementada en `VentaService`. La compensación `LIBERAR_RESERVA` y `ReservaService` (`RN-10`) quedaron fuera de servicio con el retiro de reservas.