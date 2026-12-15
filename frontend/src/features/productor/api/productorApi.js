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

// --- Catálogo auxiliar (Django + Flask) ---

export async function fetchCategorias({ signal } = {}) {
  const data = await djangoApi.get('/api/categorias/', { signal, skipAuth: true });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export async function fetchFeriasLookup({ q = '', page = 1, page_size = 20 } = {}, { signal } = {}) {
  const data = await flaskApi.get('/api/ferias', {
    params: { q, page, page_size, sort: 'fecha_inicio', order: 'desc' },
    signal,
  });
  return normalizePage(data, page_size);
}

// --- Diseños y Autoría (RN-01 · HU-03 · Django) ---

export async function fetchDisenos(params, { signal } = {}) {
  const data = await djangoApi.get('/api/disenos/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function createDiseno(payload) {
  return djangoApi.post('/api/disenos/', {
    titulo: payload.titulo.trim(),
    categoria_id: Number(payload.categoria_id),
    tipo: payload.tipo,
    stock_minimo: Number(payload.stock_minimo),
    ...(payload.stock_actual !== '' && payload.stock_actual !== undefined
      ? { stock_actual: Number(payload.stock_actual) }
      : {}),
    ...(payload.descripcion?.trim() ? { descripcion: payload.descripcion.trim() } : {}),
  });
}

export async function updateDiseno(id, payload) {
  return djangoApi.patch(`/api/disenos/${id}/`, {
    titulo: payload.titulo.trim(),
    categoria_id: Number(payload.categoria_id),
    tipo: payload.tipo,
    stock_minimo: Number(payload.stock_minimo),
    ...(payload.descripcion !== undefined ? { descripcion: payload.descripcion.trim() } : {}),
  });
}

export async function deleteDiseno(id) {
  return djangoApi.del(`/api/disenos/${id}/`);
}

export async function fetchConsentimientos(disenoId, { signal } = {}) {
  const data = await djangoApi.get(`/api/disenos/${disenoId}/consentimientos/`, { signal });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export async function createConsentimiento(disenoId, { usuario_autorizado_id, nota }) {
  return djangoApi.post(`/api/disenos/${disenoId}/consentimientos/`, {
    usuario_autorizado_id: Number(usuario_autorizado_id),
    ...(nota?.trim() ? { nota: nota.trim() } : {}),
  });
}

export async function revokeConsentimiento(disenoId, consentimientoId) {
  return djangoApi.del(`/api/disenos/${disenoId}/consentimientos/${consentimientoId}/`);
}

// --- Producción: Alertas, Lotes e Impresión, Pedidos a Proveedor (RN-02, RN-07 · HU-04 · Django) ---

export async function fetchAlertasStock(params, { signal } = {}) {
  const data = await djangoApi.get('/api/inventario/alertas/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function fetchLotesImpresion(params, { signal } = {}) {
  const data = await djangoApi.get('/api/lotes-impresion/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function createLoteImpresion({ diseno_id, cantidad, notas }) {
  return djangoApi.post('/api/lotes-impresion/', {
    diseno_id: Number(diseno_id),
    cantidad: Number(cantidad),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}

export async function fetchPedidosProveedor(params, { signal } = {}) {
  const data = await djangoApi.get('/api/pedidos-proveedor/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function createPedidoProveedor({
  feria_id,
  categoria_id,
  cantidad,
  proveedor,
  fecha_pedido,
  notas,
}) {
  return djangoApi.post('/api/pedidos-proveedor/', {
    feria_id: Number(feria_id),
    categoria_id: Number(categoria_id),
    cantidad: Number(cantidad),
    ...(proveedor?.trim() ? { proveedor: proveedor.trim() } : {}),
    ...(fecha_pedido ? { fecha_pedido } : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  });
}

// --- Encargos personalizados (RN-12 · HU-08 · Django) ---

export async function fetchEncargos(params, { signal } = {}) {
  const data = await djangoApi.get('/api/encargos/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function updateEncargoEstado(id, { estado, diseno_id, motivo }) {
  return djangoApi.patch(`/api/encargos/${id}/estado/`, {
    estado,
    ...(diseno_id ? { diseno_id: Number(diseno_id) } : {}),
    ...(motivo?.trim() ? { motivo: motivo.trim() } : {}),
  });
}

export async function cancelarEncargoProductor(id) {
  return djangoApi.patch(`/api/encargos/${id}/cancelar/`);
}