import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import { RoleGuard } from '../features/auth/components/RoleGuard';
import * as authModule from '../features/auth/context/AuthContext';

function renderGuardedRoute(user, allowedRoles = ['ADMIN']) {
  vi.spyOn(authModule, 'useAuth').mockReturnValue({
    user,
    isAuthenticated: Boolean(user),
    isLoading: false,
    logout: vi.fn(),
  });

  return render(
    <MemoryRouter initialEntries={['/admin/inventario-ranking']}>
      <Routes>
        <Route element={<RoleGuard allowedRoles={allowedRoles} />}>
          <Route path="/admin/inventario-ranking" element={<h1>Panel Privado Admin</h1>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('RoleGuard - aislamiento de vistas por rol', () => {
  it('bloquea a CLIENTE con pantalla 403 sin montar el contenido de ADMIN', () => {
    renderGuardedRoute({ id: 5, rol: 'CLIENTE', email: 'cliente@negocio.bo' }, ['ADMIN']);

    expect(screen.queryByText('Panel Privado Admin')).not.toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/Vista restringida/i);
  });

  it('bloquea a CAJERA al intentar acceder a rutas de ADMIN', () => {
    renderGuardedRoute({ id: 3, rol: 'CAJERA', email: 'camille@negocio.bo' }, ['ADMIN']);

    expect(screen.queryByText('Panel Privado Admin')).not.toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/Error 403/i);
  });

  it('permite el acceso únicamente al rol autorizado', () => {
    renderGuardedRoute({ id: 1, rol: 'ADMIN', email: 'admin@negocio.bo' }, ['ADMIN']);

    expect(screen.getByRole('heading', { name: 'Panel Privado Admin' })).toBeInTheDocument();
  });
});