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
      resumen: null,
    };
  }

  const items = Array.isArray(data?.items) ? data.items : [];
  const meta = data?.meta || {
    page: 1,
    page_size: fallbackPageSize,
    total_items: items.length,
    total_pages: 1,
  };

  return {
    items,
    meta,
    resumen: data?.resumen ?? data?.kpis ?? data?.totales ?? null,
  };
}

// --- Helpers defensivos de lectura (campos planos o anidados) ---

export function extractRoleCode(row) {
  if (!row) return '';
  if (typeof row.rol === 'string') return row.rol.toUpperCase();
  if (row.rol && typeof row.rol === 'object') {
    return String(row.rol.codigo || row.rol.nombre || '').toUpperCase();
  }
  return String(row.rol_codigo || row.rol_nombre || '').toUpperCase();
}

export function extractUserActive(row) {
  if (row?.activo !== undefined) return Boolean(row.activo);
  if (row?.is_active !== undefined) return Boolean(row.is_active);
  return true;
}

export function extractResponsable(row) {
  const obj =
    (row?.usuario && typeof row.usuario === 'object' ? row.usuario : null) ||
    (row?.responsable && typeof row.responsable === 'object' ? row.responsable : null) ||
    (row?.cajero && typeof row.cajero === 'object' ? row.cajero : null);

  return (
    row?.responsable_nombre ||
    row?.usuario_nombre ||
    row?.cajero_nombre ||
    row?.anulado_por_nombre ||
    obj?.nombre ||
    obj?.email ||
    (row?.usuario_id ? `Usuario #${row.usuario_id}` : null) ||
    (row?.cajero_id ? `Usuario #${row.cajero_id}` : null) ||
    (row?.responsable_id ? `Usuario #${row.responsable_id}` : null) ||
    '—'
  );
}

export function extractFeriaName(row) {
  const obj = row?.feria && typeof row.feria === 'object' ? row.feria : null;
  return (
    row?.feria_nombre ||
    row?.nombre ||
    obj?.nombre ||
    (row?.feria_id ? `Feria #${row.feria_id}` : '—')
  );
}

// --- DJANGO: Categorías, Vista Admin 1 (HU-10) y Usuarios/Roles (HU-12) ---

export async function fetchCategorias({ signal } = {}) {
  const data = await djangoApi.get('/api/categorias/', { signal, skipAuth: true });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export async function fetchInventarioRanking(params, { signal } = {}) {
  const data = await djangoApi.get('/api/admin/inventario-ranking/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function fetchAdminRoles({ signal } = {}) {
  const data = await djangoApi.get('/api/admin/roles/', { signal });
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.roles)) return data.roles;
  return [];
}

export async function fetchAdminUsuarios(params, { signal } = {}) {
  const data = await djangoApi.get('/api/admin/usuarios/', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function updateAdminUsuario(id, { rol, rol_id, activo }) {
  // Nota: si tu urls.py de Django no usa barra final en detalle, quita el '/' final.
  // Si el DTO espera `rol_id` en lugar de `rol` (código), envía `rol_id` aquí en un solo lugar.
  const body = {
    ...(rol ? { rol } : {}),
    ...(rol_id !== undefined && rol_id !== null ? { rol_id: Number(rol_id) } : {}),
    activo: Boolean(activo),
  };
  return djangoApi.patch(`/api/admin/usuarios/${Number(id)}/`, body);
}

// --- FLASK: Vista Admin 2 (HU-11) y Auditoría de Vista Admin 3 (HU-12) ---

export async function fetchRentabilidadFerias(params, { signal } = {}) {
  const data = await flaskApi.get('/api/admin/rentabilidad-ferias', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function fetchAuditoriaCaja(params, { signal } = {}) {
  const data = await flaskApi.get('/api/admin/auditoria-caja', { params, signal });
  return normalizePage(data, params?.page_size);
}

export async function fetchAuditoriaAnulaciones(params, { signal } = {}) {
  const data = await flaskApi.get('/api/admin/auditoria-anulaciones', { params, signal });
  return normalizePage(data, params?.page_size);
}