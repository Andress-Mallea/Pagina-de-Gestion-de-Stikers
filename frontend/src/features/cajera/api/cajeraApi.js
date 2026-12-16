import { djangoApi, flaskApi } from '../../../shared/api/endpoints';

function normalizePage(data, fallbackPageSize = 20) {
  if (Array.isArray(data)) {
    return {
      items: data,
      meta: {
        page: 1,
        page_size: data.length || fallbackPageSize,
        total_items: data.length,
        total_pages: 1,
      },
    };
  }
  const items = Array.isArray(data?.items) ? data.items : [];
  const meta = data?.meta || {
    page: 1,
    page_size: fallbackPageSize,
    total_items: items.length,
    total_pages: 1,
  };
  return { items, meta };
}

// --- Máquinas de estado de ferias (RN-03) ---

export const FERIA_TRANSITIONS = {
  POSTULADA: { next: 'CONFIRMADA', label: 'Confirmar feria' },
  CONFIRMADA: { next: 'EN_CURSO', label: 'Iniciar feria (En curso)' },
  EN_CURSO: { next: 'VENTAS_CERRADAS', label: 'Cerrar ventas' },
  VENTAS_CERRADAS: { next: null, label: 'Liquidar desde Finanzas' },
  LIQUIDADA: { next: null, label: 'Liquidada' },
};

export function canRegisterSalesInState(estado) {
  const code = String(estado || '').toUpperCase();
  return code === 'EN_CURSO' || code === 'VENTAS_CERRADAS';
}

// --- Helpers defensivos (planos o anidados) ---

export function getTipoGastoLabel(row, tiposById = new Map()) {
  const obj = row?.tipo_gasto && typeof row.tipo_gasto === 'object' ? row.tipo_gasto : null;
  const id = row?.tipo_gasto_id ?? obj?.id ?? (typeof row?.tipo_gasto === 'number' ? row.tipo_gasto : null);
  return (
    row?.tipo_gasto_nombre ||
    obj?.nombre ||
    (typeof row?.tipo_gasto === 'string' ? row.tipo_gasto : null) ||
    (id !== null && id !== undefined ? tiposById.get(Number(id)) : null) ||
    (id !== null && id !== undefined ? `Rubro #${id}` : '—')
  );
}
export function getGastoFecha(row) {
  return (
    row?.fecha_gasto ??
    row?.registrado_en ??
    row?.fecha_registro ??
    row?.fecha ??
    row?.creado_en ??
    row?.created_at ??
    null
  );
}
export function getResponsableLabel(row) {
  const obj =
    (row?.cajero && typeof row.cajero === 'object' ? row.cajero : null) ||
    (row?.usuario && typeof row.usuario === 'object' ? row.usuario : null);
  const id = row?.cajero_id ?? row?.usuario_id ?? obj?.id;
  return (
    row?.cajero_nombre ||
    row?.usuario_nombre ||
    row?.responsable_nombre ||
    obj?.nombre ||
    obj?.email ||
    (id !== null && id !== undefined ? `Usuario #${id}` : '—')
  );
}

// --- DJANGO: Categorías, precios dinámicos y catálogo público para sticker regalo ---

export async function fetchCategorias({ signal } = {}) {
  const data = await djangoApi.get('/api/categorias/', { signal, skipAuth: true });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export async function updateCategoriaPrecio(id, precio_unitario) {
  // Nota: si en backend-django/urls.py la ruta no termina en '/', quitar el '/' final.
  return djangoApi.patch(`/api/categorias/${Number(id)}/`, {
    precio_unitario: Number(precio_unitario),
  });
}

export async function fetchStickersCatalogoLookup(
  { q = '', page = 1, page_size = 20 } = {},
  { signal } = {},
) {
  const data = await djangoApi.get('/api/catalogo/', {
    params: { q, page, page_size },
    signal,
    skipAuth: true,
  });
  return normalizePage(data, page_size);
}

// --- FLASK: Ferias (RN-03) ---

export async function fetchFerias(params, { signal } = {}) {
  const data = await flaskApi.get('/api/ferias', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function fetchFeriasLookup(
  { q = '', estado = '', page = 1, page_size = 20 } = {},
  { signal } = {},
) {
  const data = await flaskApi.get('/api/ferias', {
    params: {
      q,
      ...(estado ? { estado } : {}),
      page,
      page_size,
      sort: 'fecha_inicio',
      order: 'desc',
    },
    signal,
  });
  return normalizePage(data, page_size);
}

function toIso8601WithOffset(localDateTime) {
  if (!localDateTime) return '';
  if (/(Z|[+-]\d{2}:\d{2})$/i.test(localDateTime)) {
    return localDateTime;
  }
  const normalized = localDateTime.length === 16 ? `${localDateTime}:00` : localDateTime;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return normalized;

  const offsetMin = -date.getTimezoneOffset();
  const sign = offsetMin >= 0 ? '+' : '-';
  const absMin = Math.abs(offsetMin);
  const hh = String(Math.floor(absMin / 60)).padStart(2, '0');
  const mm = String(absMin % 60).padStart(2, '0');
  return `${normalized}${sign}${hh}:${mm}`;
}

export async function createFeria({
  nombre,
  ciudad,
  fecha_inicio,
  fecha_fin,
  cierre_dia_1,
  ubicacion,
  notas,
}) {
  return flaskApi.post('/api/ferias', {
    nombre: nombre.trim(),
    ciudad: ciudad.trim(),
    fecha_inicio,
    fecha_fin,
    cierre_dia_1: toIso8601WithOffset(cierre_dia_1),
    ...(ubicacion?.trim() ? { ubicacion: ubicacion.trim() } : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}

export async function cambiarEstadoFeria(id, estado) {
  return flaskApi.patch(`/api/ferias/${Number(id)}/estado`, { estado });
}

// --- FLASK: Ventas POS (RN-05, RN-06) y Anulaciones/Cambios (RN-04) ---

export async function fetchVentasFeria(feriaId, params, { signal } = {}) {
  const data = await flaskApi.get(`/api/ferias/${Number(feriaId)}/ventas`, {
    params,
    signal,
  });
  return normalizePage(data, params?.page_size);
}

export async function createVentaPos(
  feriaId,
  { items, monto_recibido, optimizar_promo, sticker_regalo_id, cliente_id },
) {
  // RN-05: nunca se envían precios desde el cliente; Flask calcula subtotal, promo 5×15, total y vuelto.
  return flaskApi.post(`/api/ferias/${Number(feriaId)}/ventas`, {
    items: items.map((it) => ({
      categoria_id: Number(it.categoria_id),
      cantidad: Number(it.cantidad),
    })),
    monto_recibido: Number(monto_recibido),
    optimizar_promo: Boolean(optimizar_promo),
    ...(sticker_regalo_id ? { sticker_regalo_id: Number(sticker_regalo_id) } : {}),
    ...(cliente_id ? { cliente_id: Number(cliente_id) } : {}),
  });
}

export async function anularOCambiarVenta(ventaId, { motivo, tipo, notas }) {
  return flaskApi.post(`/api/ventas/${Number(ventaId)}/anular`, {
    motivo,
    ...(tipo ? { tipo } : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}

// --- FLASK: Gastos, Liquidación (RN-08, RN-09) y Cierres de Caja (HU-12) ---

export async function fetchTiposGasto({ signal } = {}) {
  const data = await flaskApi.get('/api/tipos-gasto', { signal });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export async function fetchGastosFeria(feriaId, params, { signal } = {}) {
  const data = await flaskApi.get(`/api/ferias/${Number(feriaId)}/gastos`, {
    params,
    signal,
  });
  return normalizePage(data, params?.page_size);
}

export async function createGastoFeria(feriaId, { tipo_gasto_id, monto, descripcion, fecha }) {
  return flaskApi.post(`/api/ferias/${Number(feriaId)}/gastos`, {
    tipo_gasto_id: Number(tipo_gasto_id),
    monto: Number(monto),
    ...(descripcion?.trim() ? { descripcion: descripcion.trim() } : {}),
    ...(fecha ? { fecha } : {}),
  });
}

export async function fetchLiquidacionFeria(feriaId, { signal } = {}) {
  try {
    return await flaskApi.get(`/api/ferias/${Number(feriaId)}/liquidacion`, { signal });
  } catch (err) {
    // 404 significa que la feria aún no ha sido liquidada (estado válido, no error fatal)
    if (err?.status === 404) {
      return null;
    }
    throw err;
  }
}

export async function liquidarFeria(feriaId, { bono_comida_por_hermano, notas } = {}) {
  const body = {
    ...(bono_comida_por_hermano !== '' && bono_comida_por_hermano !== undefined
      ? { bono_comida_por_hermano: Number(bono_comida_por_hermano) }
      : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  };
  return flaskApi.post(`/api/ferias/${Number(feriaId)}/liquidar`, body);
}

export async function createCierreCaja(feriaId, { efectivo_contado, notas }) {
  return flaskApi.post(`/api/ferias/${Number(feriaId)}/cierres-caja`, {
    efectivo_contado: Number(efectivo_contado),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}
export async function fetchFeriaDetalle(feriaId, { signal } = {}) {
  return flaskApi.get(`/api/ferias/${Number(feriaId)}`, { signal });
}