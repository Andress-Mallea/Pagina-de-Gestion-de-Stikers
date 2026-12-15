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
  titulo,
  descripcion,
  etiqueta_contenido,
  diseno_id,
  notas,
}) {
  // Ajustar nombres de clave aquí si el serializer de Django espera otro alias
  const body = {
    titulo: titulo?.trim() || undefined,
    descripcion: descripcion.trim(),
    etiqueta_contenido,
    ...(diseno_id ? { diseno_id: Number(diseno_id) } : {}),
    ...(notas?.trim() ? { notas: notas.trim() } : {}),
  };
  return djangoApi.post('/api/encargos/', body);
}

export async function cancelarEncargo(id) {
  return djangoApi.patch(`/api/encargos/${id}/cancelar/`);
}

// --- FLASK: Reservas y comprobantes (esquema ops) ---

export async function fetchMisReservas(params, { signal } = {}) {
  const data = await flaskApi.get('/api/mis-reservas', { params, signal });
  return normalizePageResponse(data, params?.page_size);
}

export async function fetchMiReservaDetalle(id, { signal } = {}) {
  return flaskApi.get(`/api/mis-reservas/${id}`, { signal });
}

export async function createReserva({ feria_id, diseno_id, cantidad, pagada, tipo_pago }) {
  // Endpoint definido en contrato Flask: POST /api/ferias/{id}/reservas
  return flaskApi.post(`/api/ferias/${Number(feria_id)}/reservas`, {
    diseno_id: Number(diseno_id),
    cantidad: Number(cantidad),
    tipo_pago: tipo_pago || (pagada ? 'PAGADA' : 'SIN_PAGAR'),
  });
}

export async function cancelarReserva(id) {
  return flaskApi.patch(`/api/reservas/${id}/cancelar`);
}

export async function fetchMisComprobantes(params, { signal } = {}) {
  const data = await flaskApi.get('/api/mis-comprobantes', { params, signal });
  return normalizePageResponse(data, params?.page_size);
}

export async function fetchMiComprobanteDetalle(id, { signal } = {}) {
  return flaskApi.get(`/api/mis-comprobantes/${id}`, { signal });
}
export async function fetchFeriasDisponibles({ q = '', page = 1, page_size = 20 } = {}, { signal } = {}) {
  const data = await flaskApi.get('/api/ferias/disponibles', {
    params: { q, page, page_size },
    signal,
  });
  return normalizePageResponse(data, page_size);
}