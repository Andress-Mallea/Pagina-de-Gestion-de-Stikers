import { djangoApi, flaskApi } from '../../../shared/api/endpoints';

export function normalizePageResponse(data, fallbackPageSize = 20) {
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

// --- DJANGO: Catálogo, categorías y encargos (esquema core) ---

export async function fetchCategorias({ signal } = {}) {
  const data = await djangoApi.get('/api/categorias/', { signal, skipAuth: true });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export async function fetchCatalogo(params, { signal } = {}) {
  const data = await djangoApi.get('/api/catalogo/', {
    params,
    signal,
    skipAuth: true,
  });
  return normalizePageResponse(data, params?.page_size);
}

export async function fetchMisEncargos(params, { signal } = {}) {
  const data = await djangoApi.get('/api/mis-encargos/', { params, signal });
  return normalizePageResponse(data, params?.page_size);
}

export async function fetchMiEncargoDetalle(id, { signal } = {}) {
  return djangoApi.get(`/api/mis-encargos/${id}`, { signal });
}

export async function createEncargo({
  tipo_encargo = 'NUEVO',
  titulo,
  descripcion,
  etiqueta_contenido = 'APTO',
  diseno_id,
  cantidad = 1,
  notas,
}) {
  const body = {
    tipo_encargo,
    cantidad: Number(cantidad) || 1,
    etiqueta_contenido: tipo_encargo === 'EXISTENTE' ? 'APTO' : etiqueta_contenido,
    descripcion: descripcion.trim(),
    ...(titulo?.trim() ? { titulo: titulo.trim() } : {}),
    ...(diseno_id ? { diseno_id: Number(diseno_id) } : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  };
  return djangoApi.post('/api/encargos/', body);
}

export async function cancelarEncargo(id) {
  return djangoApi.patch(`/api/encargos/${id}/cancelar/`);
}

// --- FLASK: Comprobantes privados (esquema ops) ---

export async function fetchMisComprobantes(params, { signal } = {}) {
  const data = await flaskApi.get('/api/mis-comprobantes', { params, signal });
  return normalizePageResponse(data, params?.page_size);
}

export async function fetchMiComprobanteDetalle(id, { signal } = {}) {
  return flaskApi.get(`/api/mis-comprobantes/${id}`, { signal });
}