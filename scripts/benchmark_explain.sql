\pset pager off
\timing off

\echo '=== Q1 (core.disenos): Alertas bajo minimo ordenadas por deficit (HU-04 / Vista Admin 1) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, titulo, stock_actual, stock_minimo, (stock_minimo - stock_actual) AS deficit
FROM core.disenos
WHERE activo = TRUE AND stock_actual < stock_minimo
ORDER BY (stock_minimo - stock_actual) DESC, id DESC
LIMIT 20 OFFSET 0;

\echo '=== Q2 (core.disenos): Busqueda en catalogo publico por subcadena ILIKE (HU-08) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, titulo, categoria_id, stock_actual, stock_reservado
FROM core.disenos
WHERE activo = TRUE AND titulo ILIKE '%Samurai #09%'
ORDER BY creado_en DESC, id DESC
LIMIT 20 OFFSET 0;

\echo '=== Q3 (ops.ventas): Vista Admin 3 - Auditoria de anulaciones y cambios (HU-12) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, codigo_comprobante, feria_id, cajero_id, anulada_por_id, estado, motivo_anulacion, total, creado_en
FROM ops.ventas
WHERE estado IN ('ANULADA', 'CAMBIADA')
ORDER BY creado_en DESC, id DESC
LIMIT 20 OFFSET 0;

\echo '=== Q4 (ops.cierres_caja): Vista Admin 3 - Cierres de caja con diferencia (HU-12) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, feria_id, responsable_id, efectivo_contado, ventas_registradas_snapshot, diferencia, declarado_en
FROM ops.cierres_caja
WHERE diferencia <> 0
ORDER BY declarado_en DESC, id DESC
LIMIT 20 OFFSET 0;

\echo '=== Q5 (ops.reservas): Listado paginado de reservas por feria (HU-08) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, feria_id, cliente_id, diseno_id, tipo_pago, estado, expira_en, creado_en
FROM ops.reservas
WHERE feria_id = 100003
ORDER BY creado_en DESC, id DESC
LIMIT 20 OFFSET 0;

\echo '=== Q6 (ops.ferias): Busqueda por nombre/ciudad en ferias y rentabilidad (HU-07 / Vista Admin 2) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, nombre, ciudad, fecha_inicio, estado
FROM ops.ferias
WHERE nombre ILIKE '%La Paz #095%'
ORDER BY fecha_inicio DESC, id DESC
LIMIT 20 OFFSET 0;