import { Navigate, createBrowserRouter } from 'react-router';
import { ProtectedRoute } from '../features/auth/components/ProtectedRoute';
import { RoleGuard } from '../features/auth/components/RoleGuard';
import { useAuth } from '../features/auth/context/AuthContext';
import { LoginPage } from '../features/auth/pages/LoginPage';
import { OAuthCallbackPage } from '../features/auth/pages/OAuthCallbackPage';
import { RegisterPage } from '../features/auth/pages/RegisterPage';
import { LoadingState } from '../shared/ui/LoadingState';
import { RolePlaceholderPage } from '../shared/ui/RolePlaceholderPage';
import { Layout } from './Layout';
import { ROLES, getDefaultRouteForRole } from './roleConfig';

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
    element: (
      <main id="main-content" style={{ maxWidth: 1120, margin: '24px auto', padding: '0 16px' }}>
        <RolePlaceholderPage
          title="Catálogo público y reglas del artista"
          role="PÚBLICO"
          hu="HU-08"
          nextPr="PR 3"
          description="Listado paginado de diseños sin stock interno (RN-14). Se implementará completo en el PR 3."
        />
      </main>
    ),
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <Layout />,
        children: [
          // 1. PRODUCTOR (Leonardo)
          {
            path: '/productor',
            element: <RoleGuard allowedRoles={[ROLES.PRODUCTOR]} />,
            children: [
              { index: true, element: <Navigate to="disenos" replace /> },
              {
                path: 'disenos',
                element: (
                  <RolePlaceholderPage
                    title="Mis Diseños y Autoría"
                    role="PRODUCTOR"
                    hu="HU-03"
                    nextPr="PR 4"
                    description="CRUD de diseños propios y gestión de consentimientos explícitos (RN-01)."
                  />
                ),
              },
              {
                path: 'produccion',
                element: (
                  <RolePlaceholderPage
                    title="Lotes de Impresión y Proveedores"
                    role="PRODUCTOR"
                    hu="HU-04"
                    nextPr="PR 4"
                    description="Validación de plazos de proveedor (RN-02), límites de lote y alertas de stock mínimo (RN-07)."
                  />
                ),
              },
              {
                path: 'encargos',
                element: (
                  <RolePlaceholderPage
                    title="Gestión de Encargos"
                    role="PRODUCTOR"
                    hu="HU-08"
                    nextPr="PR 4"
                    description="Aprobación, rechazo, entrega y cancelación de encargos personalizados (RN-12)."
                  />
                ),
              },
            ],
          },

          // 2. CAJERA (Camille)
          {
            path: '/cajera',
            element: <RoleGuard allowedRoles={[ROLES.CAJERA]} />,
            children: [
              { index: true, element: <Navigate to="pos" replace /> },
              {
                path: 'pos',
                element: (
                  <RolePlaceholderPage
                    title="POS Rápido de Feria"
                    role="CAJERA"
                    hu="HU-01"
                    nextPr="PR 6"
                    description="Cobro rápido por 7 categorías, promo automática 5 × Bs 15 (RN-05), sticker regalo (RN-06) y vuelto."
                  />
                ),
              },
              {
                path: 'ferias',
                element: (
                  <RolePlaceholderPage
                    title="Gestión de Ferias y Anulaciones"
                    role="CAJERA"
                    hu="HU-02 · HU-07"
                    nextPr="PR 6"
                    description="Máquina de estados de feria (RN-03) y anulaciones/cambios solo en EN_CURSO (RN-04)."
                  />
                ),
              },
              {
                path: 'finanzas',
                element: (
                  <RolePlaceholderPage
                    title="Gastos, Liquidación y Cierre de Caja"
                    role="CAJERA"
                    hu="HU-07 · HU-12"
                    nextPr="PR 6"
                    description="Registro de 8 rubros de gasto, liquidación por tramos (RN-08), indicador +20% (RN-09) y declaración de caja."
                  />
                ),
              },
            ],
          },

          // 3. GESTOR_INVENTARIO (Andrés)
          {
            path: '/inventario',
            element: <RoleGuard allowedRoles={[ROLES.GESTOR_INVENTARIO]} />,
            children: [
              { index: true, element: <Navigate to="conteos" replace /> },
              {
                path: 'conteos',
                element: (
                  <RolePlaceholderPage
                    title="Conteos Pre y Post Feria"
                    role="GESTOR_INVENTARIO"
                    hu="HU-05"
                    nextPr="PR 5"
                    description="Registro inicial/final por producto y detección de sobrante imposible (RN-13)."
                  />
                ),
              },
              {
                path: 'mermas',
                element: (
                  <RolePlaceholderPage
                    title="Mermas y Alertas de Stock"
                    role="GESTOR_INVENTARIO"
                    hu="HU-06"
                    nextPr="PR 5"
                    description="Resolución por categoría (RN-11) y alertas bajo stock mínimo."
                  />
                ),
              },
              {
                path: 'reservas',
                element: (
                  <RolePlaceholderPage
                    title="Reservas en Stand"
                    role="GESTOR_INVENTARIO"
                    hu="HU-08"
                    nextPr="PR 5"
                    description="Entrega, cancelación y liberación automática de reservas impagas vencidas (RN-10)."
                  />
                ),
              },
              {
                path: 'mis-disenos',
                element: (
                  <RolePlaceholderPage
                    title="Mis Diseños"
                    role="GESTOR_INVENTARIO"
                    hu="HU-03"
                    nextPr="PR 5"
                    description="Gestión exclusiva de diseños propios respetando autoría (RN-01)."
                  />
                ),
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
                element: (
                  <RolePlaceholderPage
                    title="Catálogo y Reglas del Artista"
                    role="CLIENTE"
                    hu="HU-08"
                    nextPr="PR 3"
                    description="Exploración paginada del catálogo y creación de reservas/encargos (RN-10, RN-12)."
                  />
                ),
              },
              {
                path: 'reservas-encargos',
                element: (
                  <RolePlaceholderPage
                    title="Mis Reservas y Encargos"
                    role="CLIENTE"
                    hu="HU-08"
                    nextPr="PR 3"
                    description="Consulta y cancelación exclusiva de recursos propios (RN-14)."
                  />
                ),
              },
              {
                path: 'comprobantes',
                element: (
                  <RolePlaceholderPage
                    title="Mis Comprobantes"
                    role="CLIENTE"
                    hu="HU-09"
                    nextPr="PR 3"
                    description="Comprobantes de compra propios y estado de elegibilidad para cambios (RN-04, RN-14)."
                  />
                ),
              },
            ],
          },

          // 5. ADMIN (Panel propio de 3 vistas, sin admin de Django)
          {
            path: '/admin',
            element: <RoleGuard allowedRoles={[ROLES.ADMIN]} />,
            children: [
              { index: true, element: <Navigate to="inventario-ranking" replace /> },
              {
                path: 'inventario-ranking',
                element: (
                  <RolePlaceholderPage
                    title="Admin 1 · Inventario y Ranking de Productos"
                    role="ADMIN"
                    hu="HU-10"
                    nextPr="PR 7"
                    description="Comparativa pre/post feria y ranking paginado sobre 100 000+ registros."
                  />
                ),
              },
              {
                path: 'rentabilidad',
                element: (
                  <RolePlaceholderPage
                    title="Admin 2 · Rentabilidad de Ferias (+20%)"
                    role="ADMIN"
                    hu="HU-11"
                    nextPr="PR 7"
                    description="Gastos por 8 rubros vs. ganancias, reparto RN-08 e indicador recomendada_volver (RN-09)."
                  />
                ),
              },
              {
                path: 'auditoria-usuarios',
                element: (
                  <RolePlaceholderPage
                    title="Admin 3 · Auditoría de Caja y Gestión de Usuarios"
                    role="ADMIN"
                    hu="HU-12"
                    nextPr="PR 7"
                    description="Cuadre de caja, bitácora de anulaciones y asignación de roles sincronizada entre Django y Flask."
                  />
                ),
              },
            ],
          },
        ],
      },
    ],
  },
  { path: '*', element: <RoleHomeRedirect /> },
]);