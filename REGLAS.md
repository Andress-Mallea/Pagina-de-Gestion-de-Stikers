# REGLAS.md — Reglas de Negocio Complejas y Trazabilidad

Este documento centraliza todas las reglas de negocio complejas del sistema de gestión para el negocio de stickers y arte en ferias. Cada regla nace de evidencia real recolectada en las entrevistas de dominio (`E1`, `E2` y `E3`) y se implementa de forma centralizada en la capa de dominio/servicios del backend correspondiente (**Django** o **Flask**), sin duplicar lógica en rutas ni en React.

---

## 1. Contrato estándar de respuestas de error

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

---

## 2. Catálogo de Reglas de Negocio (RN-01 a RN-14)

| ID | Nombre corto | Origen | Cómo se valida (lógica centralizada) | Código y respuesta exacta de la API | Prueba automática (pytest) |
|----|--------------|--------|--------------------------------------|-------------------------------------|----------------------------|
| RN-01 | Consentimiento por autoría de diseño | E1 (2.a, 2.b) | Al editar o dar de baja un diseño, exige `diseno.autor_id == usuario.id` o un permiso de consentimiento activo emitido por el autor. | 403 · `{"error": {"codigo": "AUTORIA_SIN_CONSENTIMIENTO", "mensaje": "Solo el autor o alguien con su consentimiento explícito puede modificar este diseño.", "campo": "autor_id"}}` | `backend-django/tests/test_reglas_disenos.py::test_rn01_bloquea_edicion_ajena_sin_consentimiento` |
| RN-02 | Plazos de cierre a proveedores | E1 (1.a) | Al crear un pedido de proveedor para una feria, valida `(feria.fecha_inicio - hoy).days >= PLAZO_DIAS[categoria]` (30 días para pines/llaveros; 7 días para artes grandes). | 422 · `{"error": {"codigo": "PLAZO_PROVEEDOR_VENCIDO", "mensaje": "El pedido incumple el plazo mínimo previo a la feria para esta categoría.", "campo": "fecha_pedido"}}` | `backend-django/tests/test_reglas_produccion.py::test_rn02_rechaza_pedido_fuera_de_plazo` |
| RN-03 | Máquina de estados de la feria | E2 (2.a), E1 (4.b) | Transiciones válidas estrictas: `POSTULADA → CONFIRMADA → EN_CURSO → VENTAS_CERRADAS → LIQUIDADA`. Solo permite registrar ventas en `EN_CURSO` y `VENTAS_CERRADAS`; bloquea ventas en `POSTULADA`, `CONFIRMADA` y `LIQUIDADA`. | 422 · `{"error": {"codigo": "TRANSICION_FERIA_INVALIDA", "mensaje": "La transición solicitada o el registro de ventas no es válido en el estado actual de la feria.", "campo": "estado"}}` | `backend-flask/tests/test_reglas_ferias.py::test_rn03_bloquea_transicion_y_venta_tras_liquidar` |
| RN-04 | Ventana de anulación y cambio de ventas | E2 (2.b), E3 (3.b, 3.c) | Solo permite anular o cambiar una venta cuando `venta.feria.estado == EN_CURSO`. Registra motivo (`ARREPENTIMIENTO`, `DANIO`), usuario responsable y reingreso o reemplazo de stock. | 422 · `{"error": {"codigo": "ANULACION_FUERA_DE_FERIA", "mensaje": "No se permiten anulaciones ni devoluciones fuera de una feria en curso.", "campo": "feria_id"}}` | `backend-flask/tests/test_reglas_ventas.py::test_rn04_rechaza_anulacion_en_feria_cerrada` |
| RN-05 | Promo automática 5 stickers × Bs 15 sin paquetes | E2 (1.a, 1.b, 4.b) | El motor de precios agrupa stickers sueltos (`REGULAR` Bs 5 / `CHIQUITO` Bs 2) en bloques de 5 × Bs 15 y cobra el excedente a tarifa unitaria (con modo optimizado si se solicita asignar chiquitos como sobrantes). Excluye paquetes temáticos (6×15, 10×20). El precio nunca se acepta desde el cliente. | 201 (devuelve `subtotal`, `descuento_promo`, `total` y `vuelto` calculados en servidor; 422 si `monto_recibido < total`). | `backend-flask/tests/test_reglas_ventas.py::test_rn05_calcula_promo_5x15_automatica_y_excluye_paquetes` |
| RN-06 | Sticker promocional con arte grande | E2 (1.b), E1 (3.b) | Al vender un Arte grande con promoción activa, descuenta atómicamente 1 unidad del sticker relacionado a costo Bs 0. Rechaza la operación si no existe stock del sticker promocional. | 422 · `{"error": {"codigo": "STOCK_REGALO_INSUFICIENTE", "mensaje": "No hay stock disponible del sticker promocional asociado a este arte grande.", "campo": "sticker_regalo_id"}}` | `backend-flask/tests/test_reglas_ventas.py::test_rn06_descuenta_sticker_regalo_atomicamente` |
| RN-07 | Stock mínimo y límites de lote por categoría | E1 (3.a) | Valida límites configurables al crear lote: `REGULAR` (mín. stock 6, máx. lote 9) y `FAVORITO` (mín. stock 9, piezas clave 15–20, máx. lote 30). Genera alerta de reimpresión si `stock < minimo`. | 422 · `{"error": {"codigo": "LOTE_FUERA_DE_LIMITE", "mensaje": "La cantidad del lote excede el máximo permitido para esta categoría.", "campo": "cantidad"}}` | `backend-django/tests/test_reglas_produccion.py::test_rn07_valida_limites_lote_regular_y_favorito` |
| RN-08 | Ganancia neta y reparto por tramos al liquidar | E2 (3.a) | Calcula `ganancia_neta = base_ingresos - sum(gastos_feria)` (usa `efectivo_contado` del último cierre de caja declarado, con respaldo a ventas activas). Asigna tope personal por hermano según `total_ventas`: > 1800 → Bs 200; 1500–1800 → Bs 150 + comida especial (Bs 30–80); ≤ 1500 → Bs 150. El saldo restante pasa a fondo común. | 200 (devuelve desglose `total_ventas`, `base_ingresos`, `total_gastos`, `ganancia_neta`, `asignacion_por_hermano`, `fondo_comun`). | `backend-flask/tests/test_reglas_finanzas.py::test_rn08_calcula_reparto_por_los_tres_tramos` |
| RN-09 | Umbral de rentabilidad de feria (+20%) | E2 (3.b) | Evalúa `total_ventas > total_gastos * (1 + MARGEN_MINIMO)` con `MARGEN_MINIMO = 0.20`. Si no supera el 20 %, marca `recomendada_volver = False`. | 200 (expone `porcentaje_margen` y booleano `recomendada_volver` en liquidación y reporte). | `backend-flask/tests/test_reglas_finanzas.py::test_rn09_evalua_umbral_rentabilidad_20_porciento` |
| RN-10 | Expiración de reservas sin pago y bloqueo de stock (**RETIRADA — 2026-12-15**) | E2 (2.c), E3 (2.a, 2.b) | Funcionalidad retirada por decisión explícita de la stakeholder Camille (E2). Todas las rutas de reservas (`/api/ferias/{id}/reservas`, `/api/reservas/*`, `/api/mis-reservas*`, `/api/ferias/disponibles`) devuelven `410 Gone`; se conserva `ops.reservas` y el historial de Alembic. | 410 · `{"error": {"codigo": "FUNCIONALIDAD_RETIRADA", "mensaje": "La funcionalidad de reservas (RN-10) fue retirada del sistema por decisión de negocio.", "campo": null}}` | `backend-flask/tests/test_reglas_reservas.py::test_rutas_reservas_retiradas_devuelven_410_gone_con_contrato_estandar` |
| RN-11 | Tratamiento de mermas por categoría | E1 (3.b) | `STICKER` defectuoso vendible → precio fijo Bs 1 (no vendible → baja como vendido). `PIN`/`LLAVERO` vendible → descuento máximo 80%. `ARTE` dañado → prohibido vender con descuento; solo admite resolución `PERDIDA`. | 422 · `{"error": {"codigo": "MERMA_NO_VENDIBLE", "mensaje": "Un arte dañado no puede venderse con descuento ni excederse el 80% en pines/llaveros.", "campo": "tipo_resolucion"}}` | `backend-django/tests/test_reglas_inventario.py::test_rn11_bloquea_venta_arte_danado_y_desc_excesivo` |
| RN-12 | Filtro de contenido en encargos personalizados (NUEVO / EXISTENTE) | E1 (3.c), E3 (2.d) | Al crear o validar un encargo (`NUEVO` o `EXISTENTE` con `cantidad >= 1`), rechaza automáticamente si incluye etiquetas prohibidas (`NSFW`, `IMPUDICO`, `VIOLENTO`). Al aceptar o cancelar un encargo con diseño vinculado, reserva o devuelve `encargo.cantidad` unidades con `SELECT FOR UPDATE`. | 422 · `{"error": {"codigo": "CONTENIDO_NO_APTO", "mensaje": "El encargo infringe las restricciones del artista (NSFW, impúdico o violento).", "campo": "etiqueta_contenido"}}` | `backend-django/tests/test_reglas_encargos.py::test_rn12_rechaza_contenido_prohibido_y_devuelve_stock` |
| RN-13 | Integridad de inventario post-feria | E1 (1.a, 4.b) | Al registrar el conteo final de una feria, valida `stock_final <= stock_inicial + reimpresiones_intermedias` por producto (no pueden sobrar unidades por encima de lo llevado). | 422 · `{"error": {"codigo": "CONTEO_FINAL_EXCEDE_INICIAL", "mensaje": "El conteo final no puede superar el stock inicial más las reimpresiones.", "campo": "cantidad_final"}}` | `backend-django/tests/test_reglas_inventario.py::test_rn13_rechaza_sobrante_imposible_post_feria` |
| RN-14 | Propiedad y privacidad de registros del cliente | E3 (4.a, 4.b) | Todo endpoint de encargos o comprobantes verifica `recurso.cliente_id == usuario.id` para el rol `CLIENTE`. Cualquier intento de acceder a recursos ajenos o a costos/movimientos internos devuelve 403. | 403 · `{"error": {"codigo": "ACCESO_PRIVADO_DENEGADO", "mensaje": "No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio.", "campo": null}}` | `backend-flask/tests/test_autorizacion_cliente.py::test_rn14_bloquea_acceso_a_comprobantes_ajenos_y_costos` |

---

## 3. Historial de conciliación y retiro de RN-10

### 3.1 Conciliación inicial de dominio

En el levantamiento inicial se detectó una diferencia real entre las expectativas del negocio y del cliente respecto a las reservas sin pagar:

- **E2 (Camille):** indicó que una reserva sin pagar se respeta durante el Día 1 y se libera el Día 2.
- **E3 (Cliente frecuente):** indicó que un plazo justo de espera sin pago es de 1 hora a 1 hora y media.

Inicialmente, la regla se parametrizó mediante la constante centralizada `RESERVA_IMPAGA_TTL_MINUTOS = 90` (con tope máximo al cierre del Día 1 de la feria), modificable en un solo lugar del backend.

### 3.2 Retiro de alcance (2026-12-15)

Tras validar el sistema operando de extremo a extremo con la stakeholder real (Camille, E2), se decidió retirar por completo la funcionalidad operativa de reservas (RN-10):

- **Motivo de negocio:** en la operación real del stand, apartar unidades mediante reservas duplicaba esfuerzo frente al flujo de encargos, el cual se amplió para admitir tanto diseños `NUEVO` como pedidos de diseños `EXISTENTE` con cantidad configurable y reserva/liberación proporcional de stock en `backend-django`.
- **Decisión técnica:** todas las rutas de reservas en `backend-flask` responden `410 Gone` (`FUNCIONALIDAD_RETIRADA`) con el contrato estándar de error. Se conservan intactos la tabla histórica `ops.reservas`, las migraciones de Alembic y `scripts/seed_100k.py` para preservar la trazabilidad y el volumen de 100 000+ registros.
