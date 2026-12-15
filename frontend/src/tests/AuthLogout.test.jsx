import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../features/auth/api/authApi';
import { AuthProvider, useAuth } from '../features/auth/context/AuthContext';
import { getAccessToken } from '../shared/api/tokenStore';
import { ToastProvider } from '../shared/ui/ToastContext';

function SessionProbe() {
  const { user, logout, isAuthenticated } = useAuth();
  return (
    <div>
      <span data-testid="auth-state">{isAuthenticated ? user.rol : 'ANON'}</span>
      <button type="button" onClick={logout}>
        Salir
      </button>
    </div>
  );
}

describe('AuthContext - logout hermético', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    sessionStorage.clear();
  });

  it('purga access token en memoria, caché de QueryClient y sessionStorage al cerrar sesión', async () => {
    vi.spyOn(authApi, 'restoreSessionFromCookie').mockResolvedValue({
      accessToken: 'jwt-rs256-demo',
      user: { id: 1, email: 'admin@negocio.bo', nombre: 'Admin', rol: 'ADMIN', permisos: [] },
    });
    vi.spyOn(authApi, 'logoutBackend').mockResolvedValue(null);

    const queryClient = new QueryClient();
    queryClient.setQueryData(['admin', 'usuarios'], { items: [{ id: 99 }] });
    sessionStorage.setItem('filtro_temporal', 'secreto');

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider>
            <SessionProbe />
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('ADMIN');
    });
    expect(getAccessToken()).toBe('jwt-rs256-demo');

    await userEvent.click(screen.getByRole('button', { name: 'Salir' }));

    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('ANON');
    });
    expect(getAccessToken()).toBeNull();
    expect(queryClient.getQueryData(['admin', 'usuarios'])).toBeUndefined();
    expect(sessionStorage.getItem('filtro_temporal')).toBeNull();
  });
});