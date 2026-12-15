import { Outlet } from 'react-router';
import { isAdminSubdomain } from '../../../app/roleConfig';
import { useAuth } from '../context/AuthContext';
import { ForbiddenPage } from '../pages/ForbiddenPage';

export function RoleGuard({ allowedRoles }) {
  const { user } = useAuth();

  if (!user) {
    return <ForbiddenPage />;
  }

  // En admin.dominio.com solo se permite operar con rol ADMIN
  if (isAdminSubdomain() && user.rol !== 'ADMIN') {
    return (
      <ForbiddenPage
        reason="Este subdominio está reservado exclusivamente para cuentas de Administración."
      />
    );
  }

  if (!allowedRoles.includes(user.rol)) {
    return <ForbiddenPage />;
  }

  return <Outlet />;
}