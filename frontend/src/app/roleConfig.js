export const ROLES = {
  PRODUCTOR: 'PRODUCTOR',
  CAJERA: 'CAJERA',
  GESTOR_INVENTARIO: 'GESTOR_INVENTARIO',
  CLIENTE: 'CLIENTE',
  ADMIN: 'ADMIN',
};

export function isAdminSubdomain() {
  if (import.meta.env.VITE_APP_MODE === 'admin') return true;
  if (typeof window === 'undefined') return false;
  return window.location.hostname.startsWith('admin.');
}

export const ROLE_NAVIGATION = {
  [ROLES.PRODUCTOR]: {
    label: 'Productor',
    defaultRoute: '/productor/disenos',
    items: [
      { to: '/productor/disenos', label: 'Mis Diseños y Autoría' },
      { to: '/productor/produccion', label: 'Lotes y Proveedores' },
      { to: '/productor/encargos', label: 'Encargos' },
    ],
  },
  [ROLES.CAJERA]: {
    label: 'Cajera',
    defaultRoute: '/cajera/pos',
    items: [
      { to: '/cajera/pos', label: 'POS Feria' },
      { to: '/cajera/ferias', label: 'Ferias y Anulaciones' },
      { to: '/cajera/finanzas', label: 'Gastos y Liquidación' },
    ],
  },
  [ROLES.GESTOR_INVENTARIO]: {
    label: 'Gestor de Inventario',
    defaultRoute: '/inventario/conteos',
    items: [
      { to: '/inventario/conteos', label: 'Conteos Pre/Post Feria' },
      { to: '/inventario/mermas', label: 'Mermas y Stock' },
      { to: '/inventario/reservas', label: 'Reservas en Stand' },
      { to: '/inventario/mis-disenos', label: 'Mis Diseños' },
    ],
  },
  [ROLES.CLIENTE]: {
    label: 'Cliente',
    defaultRoute: '/cliente/catalogo',
    items: [
      { to: '/cliente/catalogo', label: 'Catálogo y Reglas' },
      { to: '/cliente/reservas-encargos', label: 'Mis Reservas y Encargos' },
      { to: '/cliente/comprobantes', label: 'Mis Comprobantes' },
    ],
  },
  [ROLES.ADMIN]: {
    label: 'Administración',
    defaultRoute: '/admin/inventario-ranking',
    items: [
      { to: '/admin/inventario-ranking', label: 'Inventario y Ranking' },
      { to: '/admin/rentabilidad', label: 'Rentabilidad de Ferias' },
      { to: '/admin/auditoria-usuarios', label: 'Auditoría y Usuarios' },
    ],
  },
};

export function getDefaultRouteForRole(rol) {
  return ROLE_NAVIGATION[rol]?.defaultRoute || '/login';
}