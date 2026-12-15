import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { DataTable, Modal } from '../shared/ui';

const COLUMNS = [
  { key: 'nombre', label: 'Nombre', sortable: true },
  { key: 'total', label: 'Total', align: 'right', sortable: true },
];

describe('DataTable y Modal - requisitos de jornada completa', () => {
  it('muestra skeleton en carga y estado de error con botón Reintentar', async () => {
    const onRetry = vi.fn();
    const { rerender } = render(<DataTable columns={COLUMNS} items={[]} isLoading />);
    expect(screen.getByRole('status', { name: /Cargando registros/i })).toBeInTheDocument();

    rerender(
      <DataTable
        columns={COLUMNS}
        items={[]}
        error={{ mensaje: 'Fallo de red simulado' }}
        onRetry={onRetry}
      />,
    );

    expect(screen.getByRole('alert')).toHaveTextContent('Fallo de red simulado');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('expone aria-sort y dispara ordenamiento y paginación en servidor', async () => {
    const onSortChange = vi.fn();
    const onPageChange = vi.fn();

    render(
      <DataTable
        columns={COLUMNS}
        items={[{ id: 1, nombre: 'Feria Glitter', total: 2400 }]}
        meta={{ page: 1, page_size: 20, total_items: 100000, total_pages: 5000 }}
        sort="total"
        order="desc"
        onSortChange={onSortChange}
        onPageChange={onPageChange}
      />,
    );

    const totalHeader = screen.getByRole('columnheader', { name: /Total/i });
    expect(totalHeader).toHaveAttribute('aria-sort', 'descending');

    await userEvent.click(screen.getByRole('button', { name: /Nombre/i }));
    expect(onSortChange).toHaveBeenCalledWith('nombre');

    await userEvent.click(screen.getByRole('button', { name: 'Página siguiente' }));
    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it('cierra Modal con tecla Escape manteniendo navegación por teclado', async () => {
    const onClose = vi.fn();
    render(
      <Modal open title="Confirmar prueba" onClose={onClose}>
        <button type="button">Acción interna</button>
      </Modal>,
    );

    expect(screen.getByRole('dialog', { name: 'Confirmar prueba' })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});