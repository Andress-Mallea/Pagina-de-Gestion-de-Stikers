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

// --- Helpers defensivos de lectura (planos o anidados) ---

export function extractNumericId(value) {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'string' && /^\d+$/.test(value.trim())) return Number(value.trim());
  return null;
}

export function getDisenoInfo(row) {
  const obj = row?.diseno && typeof row.diseno === 'object' ? row.diseno : null;
  const id =
    extractNumericId(row?.diseno_id) ??
    extractNumericId(obj?.id) ??
    extractNumericId(row?.diseno);

  const titulo =
    row?.diseno_titulo ||
    row?.diseno_nombre ||
    obj?.titulo ||
    obj?.nombre ||
    (typeof row?.diseno === 'string' && !/^\d+$/.test(row.diseno.trim()) ? row.diseno : null);

  return { id, titulo };
}

export function getCategoriaLabel(row, categoriasById = new Map()) {
  const obj = row?.categoria && typeof row.categoria === 'object' ? row.categoria : null;
  const disenoCat =
    row?.diseno && typeof row.diseno === 'object' && row.diseno.categoria
      ? row.diseno.categoria
      : null;

  const id =
    extractNumericId(row?.categoria_id) ??
    extractNumericId(obj?.id) ??
    extractNumericId(disenoCat?.id) ??
    extractNumericId(row?.categoria);

  const nombre =
    row?.categoria_nombre ||
    obj?.nombre ||
    disenoCat?.nombre ||
    (typeof row?.categoria === 'string' && !/^\d+$/.test(row.categoria.trim())
      ? row.categoria
      : null) ||
    (id !== null ? categoriasById.get(id) : null);

  if (nombre) return nombre;
  if (id !== null) return `Cat. #${id}`;
  return '—';
}

export function getClienteLabel(row) {
  const obj = row?.cliente && typeof row.cliente === 'object' ? row.cliente : null;
  const id =
    extractNumericId(row?.cliente_id) ??
    extractNumericId(obj?.id) ??
    extractNumericId(row?.cliente);

  const nombre =
    row?.nombre_cliente ||
    row?.cliente_nombre ||
    row?.cliente_email ||
    obj?.nombre ||
    obj?.email ||
    (typeof row?.cliente === 'string' && !/^\d+$/.test(row.cliente.trim()) ? row.cliente : null);

  if (nombre) return nombre;
  if (id !== null) return `Cliente #${id}`;
  return 'Cliente en stand';
}

// --- Catálogos y lookups paginados ---

export async function fetchCategorias({ signal } = {}) {
  const data = await djangoApi.get('/api/categorias/', { signal, skipAuth: true });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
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

export async function fetchDisenosLookup(
  { q = '', page = 1, page_size = 20 } = {},
  { signal } = {},
) {
  const data = await djangoApi.get('/api/disenos/', {
    params: { q, page, page_size, sort: 'id', order: 'desc' },
    signal,
  });
  return normalizePage(data, page_size);
}

// --- Conteos Pre/Post Feria (RN-13 · HU-05 · Django) ---

export async function fetchConteosFeria(feriaId, params, { signal } = {}) {
  const data = await djangoApi.get(`/api/ferias/${Number(feriaId)}/conteos/`, {
    params,
    signal,
  });
  return normalizePage(data, params?.page_size);
}

export async function createConteoInicial(feriaId, { diseno_id, cantidad_inicial, notas }) {
  return djangoApi.post(`/api/ferias/${Number(feriaId)}/conteos/`, {
    diseno_id: Number(diseno_id),
    cantidad_inicial: Number(cantidad_inicial),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}

export async function cerrarConteoFeria(
  feriaId,
  conteoId,
  { cantidad_final, reimpresiones, notas },
) {
  return djangoApi.patch(`/api/ferias/${Number(feriaId)}/conteos/${Number(conteoId)}/`, {
    cantidad_final: Number(cantidad_final),
    ...(reimpresiones !== '' && reimpresiones !== undefined
      ? { reimpresiones: Number(reimpresiones) }
      : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}

// --- Mermas (RN-11 · HU-06 · Django) ---

export async function fetchMermas(params, { signal } = {}) {
  const data = await djangoApi.get('/api/mermas/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function createMerma({
  diseno_id,
  cantidad,
  tipo_resolucion,
  descuento_porcentaje,
  motivo,
}) {
  return djangoApi.post('/api/mermas/', {
    diseno_id: Number(diseno_id),
    cantidad: Number(cantidad),
    tipo_resolucion,
    ...(descuento_porcentaje !== '' && descuento_porcentaje !== undefined
      ? { descuento_porcentaje: Number(descuento_porcentaje) }
      : {}),
    ...(motivo?.trim() ? { motivo: motivo.trim() } : {}),
  });
}

// --- Reservas en Stand (RN-10 · HU-08 · Flask) ---

export async function fetchReservasFeria(feriaId, params, { signal } = {}) {
  const data = await flaskApi.get(`/api/ferias/${Number(feriaId)}/reservas`, {
    params,
    signal,
  });
  return normalizePage(data, params?.page_size);
}

export async function createReservaStand(
  feriaId,
  { diseno_id, cantidad, tipo_pago, nombre_cliente },
) {
  return flaskApi.post(`/api/ferias/${Number(feriaId)}/reservas`, {
    diseno_id: Number(diseno_id),
    cantidad: Number(cantidad),
    tipo_pago,
    nombre_cliente: nombre_cliente.trim(),
  });
}

export async function liberarReservasExpiradas() {
  return flaskApi.post('/api/reservas/liberar-expiradas');
}

export async function entregarReserva(id) {
  return flaskApi.patch(`/api/reservas/${Number(id)}/entregar`);
}

export async function cancelarReservaStand(id) {
  return flaskApi.patch(`/api/reservas/${Number(id)}/cancelar`);
}