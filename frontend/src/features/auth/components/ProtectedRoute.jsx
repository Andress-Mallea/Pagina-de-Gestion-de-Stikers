import { Navigate, Outlet, useLocation } from 'react-router';
import { LoadingState } from '../../../shared/ui/LoadingState';
import { useAuth } from '../context/AuthContext';

export function ProtectedRoute() {
  const { isLoading, isAuthenticated } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <LoadingState fullScreen label="Verificando sesión..." />;
  }

  if (!isAuthenticated) {
    const redirectTo = `${location.pathname}${location.search}`;
    return <Navigate to="/login" replace state={{ from: redirectTo }} />;
  }

  return <Outlet />;
}