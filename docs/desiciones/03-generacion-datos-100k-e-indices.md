# Decisión 03 · Generación de datos (100 000+ registros por tabla) e índices en PostgreSQL

- **Estado:** Aceptada, ejecutada y medida
- **Fecha:** 2026-12-15
- **Alcance:** Volumen real en PostgreSQL (`scripts/seed_100k.py`), excepciones de catálogos fijos e índices justificados con `EXPLAIN (ANALYZE, BUFFERS)`

---

## 1. Contexto
El sistema debe operar con fluidez sobre un volumen realista de **al menos 100 000 registros por tabla del dominio**, con paginación, filtrado y ordenamiento ejecutados siempre en el servidor y respaldados por índices verificados empíricamente.

## 2. Decisión sobre generación de datos (`scripts/seed_100k.py`)
Se implementó un script determinista (`--seed 42`, idempotente con `--truncate`) que utiliza **`PostgreSQL COPY ... FROM STDIN`** en lotes de `20 000` filas por transmisión:
- **Volumen generado verificado:** las **16 tablas de dominio** contienen entre `100 000` y `120 000` registros (~`1.64 millones` de filas en total):
  - `core`: `usuarios`, `identidades_oauth`, `disenos`, `consentimientos_diseno`, `pedidos_proveedor`, `lotes_impresion`, `conteos_feria`, `mermas`, `encargos` (`100 000` filas c/u).
  - `ops`: `ferias` (`100 200`: `100 000` liquidadas + `200` en estados operativos vivos), `gastos_feria`, `liquidaciones_feria`, `cierres_caja`, `reservas` (`100 000` c/u), `ventas` y `venta_items` (`120 000` c/u).
- **Excepciones justificadas (3 catálogos fijos):**
  1. `core.roles` (`5` filas): enum de negocio que rige la matriz de permisos (`PRODUCTOR`, `CAJERA`, `GESTOR_INVENTARIO`, `CLIENTE`, `ADMIN`).
  2. `core.categorias_producto` (`7` filas): taxonomía fija del stand y reglas de promo/plazos (`RN-02`, `RN-05`, `RN-11`).
  3. `ops.tipos_gasto` (`8` filas): rubros exactos levantados en entrevista `E2` para el desglose de gastos de Vista Admin 2.
- **Coherencia de dominio:** todas las FKs, consentimientos (`RN-01`), plazos de proveedor (`RN-02`), límites de lotes (`RN-07`), liquidaciones reconciliadas al centavo con ventas activas y gastos (`RN-08`/`RN-09`), vencimientos de reservas (`RN-10`), resoluciones de merma (`RN-11`), contenido `APTO` (`RN-12`) y conteos (`RN-13`) cumplen las reglas reales. Incluye 5 cuentas demo (IDs `1..5`, contraseña `Password123!`).

## 3. Alternativas descartadas para el seed y por qué
1. **Inserción fila por fila con Django ORM / SQLAlchemy (`objects.create` / `db.session.add`):**
   - *Por qué se descartó:* sobre `1.64 millones` de filas tarda decenas de minutos por sobrecarga de serialización ORM y round-trips SQL.
2. **Fixtures JSON (`loaddata`) o dumps `.sql` estáticos versionados en Git:**
   - *Por qué se descartó:* generarían cientos de megabytes en el repositorio y no son parametrizables ni limpios para reproducir entornos.
3. **Generación de datos aleatorios independientes por tabla sin reconciliación:**
   - *Por qué se descartó:* produciría liquidaciones que no cuadran con ventas/gastos o mermas inválidas, rompiendo la credibilidad de los reportes de administración.

## 4. Índices añadidos y evidencia real `EXPLAIN (ANALYZE, BUFFERS)`
Tras medir `scripts/benchmark_explain.sql` sobre las tablas pobladas y ejecutando `ANALYZE`, se incorporaron 2 índices en `core` (migración Django `0004_indices_rendimiento_100k`) y 5 índices en `ops` (migración Alembic `indices rendimiento 100k`), habilitando `pg_trgm` para búsquedas por subcadena (`ILIKE '%...%'`):

| Consulta / Endpoint | Plan ANTES | Plan DESPUÉS (Índice usado) | Buffers (antes → después) | Tiempo (antes → después) | Mejora |
|---|---|---|---|---|---|
| **Q1** Alertas bajo mínimo (`core.disenos`) | `Seq Scan` + `Sort` | `Index Scan` (`idx_disenos_alertas_deficit`) | `1 418 → 21` (`-98.5%`) | `10.827 ms → 0.159 ms` | `68.1×` |
| **Q2** Catálogo `ILIKE` (`core.disenos`) | `Seq Scan` + `Sort` | `Bitmap Index Scan` (`idx_disenos_titulo_trgm`) | `1 415 → 113` (`-92.0%`) | `38.750 ms → 2.894 ms` | `13.4×` |
| **Q3** Auditoría anulaciones (`ops.ventas`) | `Seq Scan` + `Sort` | `Index Scan` (`idx_ventas_anulaciones_fecha`) | `2 064 → 22` (`-98.9%`) | `23.462 ms → 0.131 ms` | `179.1×` |
| **Q4** Cierres con diferencia (`ops.cierres_caja`) | `Index Scan` + `Incremental Sort` | `Index Scan` (`idx_cierres_con_diferencia_fecha`) | `343 → 22` (`-93.6%`) | `1.294 ms → 0.122 ms` | `10.6×` |
| **Q5** Reservas por feria (`ops.reservas`) | `Seq Scan` + `Sort` | `Index Scan` (`idx_reservas_feria_fecha`) | `1 368 → 10` (`-99.3%`) | `6.259 ms → 0.121 ms` | `51.7×` |
| **Q6** Búsqueda ferias `ILIKE` (`ops.ferias`) | `Seq Scan` + `Sort` | `Bitmap Index Scan` (`idx_ferias_nombre_trgm`) | `1 590 → 100` (`-93.7%`) | `45.670 ms → 1.834 ms` | `24.9×` |

- **Alternativa de indexación descartada:** índices B-Tree simples sobre `titulo` o `nombre` (inútiles para `ILIKE '%texto%'` con comodín inicial) e índices completos sobre columnas de baja selectividad sin predicado `WHERE` (ocupan mucho más disco que los índices parciales elegidos para `estado IN ('ANULADA', 'CAMBIADA')`, `diferencia <> 0` y `activo AND stock_actual < stock_minimo`).