import { Suspense, lazy } from 'react';
import { Navigate, createBrowserRouter } from 'react-router';
import { ProtectedRoute } from '../features/auth/components/ProtectedRoute';
import { RoleGuard } from '../features/auth/components/RoleGuard';
import { useAuth } from '../features/auth/context/AuthContext';
import { LoginPage } from '../features/auth/pages/LoginPage';
import { OAuthCallbackPage } from '../features/auth/pages/OAuthCallbackPage';
import { RegisterPage } from '../features/auth/pages/RegisterPage';
import { LoadingState } from '../shared/ui/LoadingState';
import { Layout } from './Layout';
import { ROLES, getDefaultRouteForRole } from './roleConfig';

// Cliente (PR 3)
const PublicCatalogPage = lazy(() =>
  import('../features/cliente/pages/PublicCatalogPage').then((m) => ({
    default: m.PublicCatalogPage,
  })),
);
const CatalogoPage = lazy(() =>
  import('../features/cliente/pages/CatalogoPage').then((m) => ({
    default: m.CatalogoPage,
  })),
);
const MisReservasEncargosPage = lazy(() =>
  import('../features/cliente/pages/MisReservasEncargosPage').then((m) => ({
    default: m.MisReservasEncargosPage,
  })),
);
const MisComprobantesPage = lazy(() =>
  import('../features/cliente/pages/MisComprobantesPage').then((m) => ({
    default: m.MisComprobantesPage,
  })),
);

// Productor (PR 4)
const MisDisenosPage = lazy(() =>
  import('../features/productor/pages/MisDisenosPage').then((m) => ({
    default: m.MisDisenosPage,
  })),
);
const ProduccionPage = lazy(() =>
  import('../features/productor/pages/ProduccionPage').then((m) => ({
    default: m.ProduccionPage,
  })),
);
const EncargosProductorPage = lazy(() =>
  import('../features/productor/pages/EncargosProductorPage').then((m) => ({
    default: m.EncargosProductorPage,
  })),
);

// Gestor de Inventario (PR 5)
const ConteosFeriaPage = lazy(() =>
  import('../features/inventario/pages/ConteosFeriaPage').then((m) => ({
    default: m.ConteosFeriaPage,
  })),
);
const MermasStockPage = lazy(() =>
  import('../features/inventario/pages/MermasStockPage').then((m) => ({
    default: m.MermasStockPage,
  })),
);
const ReservasStandPage = lazy(() =>
  import('../features/inventario/pages/ReservasStandPage').then((m) => ({
    default: m.ReservasStandPage,
  })),
);

// Cajera (PR 6)
const PosFeriaPage = lazy(() =>
  import('../features/cajera/pages/PosFeriaPage').then((m) => ({
    default: m.PosFeriaPage,
  })),
);
const FeriasAnulacionesPage = lazy(() =>
  import('../features/cajera/pages/FeriasAnulacionesPage').then((m) => ({
    default: m.FeriasAnulacionesPage,
  })),
);
const FinanzasFeriaPage = lazy(() =>
  import('../features/cajera/pages/FinanzasFeriaPage').then((m) => ({
    default: m.FinanzasFeriaPage,
  })),
);

// Panel propio de Administración (PR 7)
const AdminInventarioRankingPage = lazy(() =>
  import('../features/admin/pages/AdminInventarioRankingPage').then((m) => ({
    default: m.AdminInventarioRankingPage,
  })),
);
const AdminRentabilidadFeriasPage = lazy(() =>
  import('../features/admin/pages/AdminRentabilidadFeriasPage').then((m) => ({
    default: m.AdminRentabilidadFeriasPage,
  })),
);
const AdminAuditoriaUsuariosPage = lazy(() =>
  import('../features/admin/pages/AdminAuditoriaUsuariosPage').then((m) => ({
    default: m.AdminAuditoriaUsuariosPage,
  })),
);

function withSuspense(element) {
  return <Suspense fallback={<LoadingState label="Cargando vista..." />}>{element}</Suspense>;
}

function RoleHomeRedirect() {
  const { isLoading, isAuthenticated, user } = useAuth();
  if (isLoading) {
    return <LoadingState fullScreen label="Cargando tu espacio..." />;
  }
  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />;
  }
  return <Navigate to={getDefaultRouteForRole(user.rol)} replace />;
}

export const router = createBrowserRouter([
  { path: '/', element: <RoleHomeRedirect /> },
  { path: '/login', element: <LoginPage /> },
  { path: '/registro', element: <RegisterPage /> },
  { path: '/auth/callback', element: <OAuthCallbackPage /> },
  {
    path: '/catalogo',
    element: withSuspense(<PublicCatalogPage />),
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <Layout />,
        children: [
          // 1. PRODUCTOR
          {
            path: '/productor',
            element: <RoleGuard allowedRoles={[ROLES.PRODUCTOR]} />,
            children: [
              { index: true, element: <Navigate to="disenos" replace /> },
              {
                path: 'disenos',
                element: withSuspense(<MisDisenosPage scopePrefix="productor" />),
              },
              {
                path: 'produccion',
                element: withSuspense(<ProduccionPage />),
              },
              {
                path: 'encargos',
                element: withSuspense(<EncargosProductorPage />),
              },
            ],
          },

          // 2. CAJERA
          {
            path: '/cajera',
            element: <RoleGuard allowedRoles={[ROLES.CAJERA]} />,
            children: [
              { index: true, element: <Navigate to="pos" replace /> },
              {
                path: 'pos',
                element: withSuspense(<PosFeriaPage />),
              },
              {
                path: 'ferias',
                element: withSuspense(<FeriasAnulacionesPage />),
              },
              {
                path: 'finanzas',
                element: withSuspense(<FinanzasFeriaPage />),
              },
            ],
          },

          // 3. GESTOR_INVENTARIO
          {
            path: '/inventario',
            element: <RoleGuard allowedRoles={[ROLES.GESTOR_INVENTARIO]} />,
            children: [
              { index: true, element: <Navigate to="conteos" replace /> },
              {
                path: 'conteos',
                element: withSuspense(<ConteosFeriaPage />),
              },
              {
                path: 'mermas',
                element: withSuspense(<MermasStockPage />),
              },
              {
                path: 'reservas',
                element: withSuspense(<ReservasStandPage />),
              },
            ],
          },

          // 4. CLIENTE
          {
            path: '/cliente',
            element: <RoleGuard allowedRoles={[ROLES.CLIENTE]} />,
            children: [
              { index: true, element: <Navigate to="catalogo" replace /> },
              {
                path: 'catalogo',
                element: withSuspense(<CatalogoPage />),
              },
              {
                path: 'reservas-encargos',
                element: withSuspense(<MisReservasEncargosPage />),
              },
              {
                path: 'comprobantes',
                element: withSuspense(<MisComprobantesPage />),
              },
            ],
          },

          // 5. ADMIN (Panel propio de 3 vistas, sin admin por defecto de Django)
          {
            path: '/admin',
            element: <RoleGuard allowedRoles={[ROLES.ADMIN]} />,
            children: [
              { index: true, element: <Navigate to="inventario-ranking" replace /> },
              {
                path: 'inventario-ranking',
                element: withSuspense(<AdminInventarioRankingPage />),
              },
              {
                path: 'rentabilidad',
                element: withSuspense(<AdminRentabilidadFeriasPage />),
              },
              {
                path: 'auditoria-usuarios',
                element: withSuspense(<AdminAuditoriaUsuariosPage />),
              },
            ],
          },
        ],
      },
    ],
  },
  { path: '*', element: <RoleHomeRedirect /> },
]);