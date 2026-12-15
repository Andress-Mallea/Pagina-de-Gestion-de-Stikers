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

// --- Diseños, Imágenes y Autoría (RN-01 · HU-03 · Django) ---

export async function fetchDisenos(params, { signal } = {}) {
  const data = await djangoApi.get('/api/disenos/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function createDiseno(payload) {
  const formData = new FormData();
  formData.append('titulo', payload.titulo.trim());
  formData.append('categoria_id', String(Number(payload.categoria_id)));
  formData.append('tipo', payload.tipo);
  formData.append('stock_minimo', String(Number(payload.stock_minimo)));
  if (payload.stock_actual !== '' && payload.stock_actual !== undefined) {
    formData.append('stock_actual', String(Number(payload.stock_actual)));
  }
  if (payload.descripcion?.trim()) {
    formData.append('descripcion', payload.descripcion.trim());
  }
  if (payload.imagen instanceof File) {
    formData.append('imagen', payload.imagen);
  }
  return djangoApi.post('/api/disenos/', formData);
}

export async function updateDiseno(id, payload) {
  if (payload.imagen instanceof File) {
    const formData = new FormData();
    formData.append('titulo', payload.titulo.trim());
    formData.append('categoria_id', String(Number(payload.categoria_id)));
    formData.append('tipo', payload.tipo);
    formData.append('stock_minimo', String(Number(payload.stock_minimo)));
    if (payload.descripcion !== undefined) {
      formData.append('descripcion', payload.descripcion.trim());
    }
    formData.append('imagen', payload.imagen);
    return djangoApi.patch(`/api/disenos/${id}/`, formData);
  }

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

// --- Producción: Alertas, Lotes de Impresión y Pedidos a Proveedor (RN-02, RN-07 · HU-04 · Django) ---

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

// --- Encargos personalizados y de catálogo (RN-12 · HU-08 · Django) ---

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