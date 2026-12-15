import { useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, StatusBadge } from '../../../shared/ui';
import { formatCurrency, formatDateTime } from '../../../shared/utils/formatters';
import { fetchMisComprobantes } from '../api/clienteApi';
import { ComprobanteDetailModal } from '../components/ComprobanteDetailModal';
import styles from '../styles/Cliente.module.css';

export function MisComprobantesPage() {
  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['estado'],
  });

  const [selectedId, setSelectedId] = useState(null);

  const query = useQuery({
    queryKey: ['cliente', 'comprobantes', table.queryParams],
    queryFn: ({ signal }) => fetchMisComprobantes(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const columns = useMemo(
    () => [
      {
        key: 'codigo_comprobante',
        label: 'Comprobante',
        render: (row) => (
          <span className={styles.mono}>{row.codigo_comprobante || `#${row.id}`}</span>
        ),
      },
      {
        key: 'feria',
        label: 'Feria',
        render: (row) => row.feria_nombre || `Feria #${row.feria_id ?? '—'}`,
      },
      {
        key: 'creado_en',
        label: 'Fecha',
        sortable: true,
        render: (row) => formatDateTime(row.creado_en || row.fecha),
      },
      {
        key: 'total',
        label: 'Total',
        align: 'right',
        sortable: true,
        render: (row) => <strong>{formatCurrency(row.total)}</strong>,
      },
      {
        key: 'estado',
        label: 'Estado',
        render: (row) => <StatusBadge status={row.estado || 'ACTIVA'} />,
      },
      {
        key: 'puede_devolver',
        label: 'Cambio / Devolución',
        render: (row) => (
          <StatusBadge
            tone={row.puede_devolver ? 'success' : 'neutral'}
            label={row.puede_devolver ? 'Disponible en stand' : 'No disponible'}
          />
        ),
      },
      {
        key: 'acciones',
        label: 'Detalle',
        align: 'right',
        render: (row) => (
          <Button size="sm" variant="secondary" onClick={() => setSelectedId(row.id)}>
            Ver detalle
          </Button>
        ),
      },
    ],
    [],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Mis Comprobantes</h1>
          <p className={styles.subtitle}>
            Presenta el código único en el stand para cambios o devoluciones mientras la feria siga
            en curso (RN-04, RN-14).
          </p>
        </div>
      </div>

      <DataTable
        caption="Listado paginado de mis comprobantes de compra"
        columns={columns}
        items={query.data?.items || []}
        meta={query.data?.meta}
        isLoading={query.isLoading}
        isFetching={query.isFetching}
        error={query.error}
        onRetry={() => query.refetch()}
        sort={table.sort}
        order={table.order}
        onSortChange={table.setSort}
        onPageChange={table.setPage}
        onPageSizeChange={table.setPageSize}
        emptyTitle="Aún no tienes comprobantes registrados"
        emptyDescription="Cuando compres en feria asociando tu cuenta, tus comprobantes aparecerán aquí."
        filters={
          <div className={styles.filtersGroup}>
            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="comp-estado-filter">
                Estado de compra
              </label>
              <select
                id="comp-estado-filter"
                className={styles.filterControl}
                value={table.filters.estado}
                onChange={(e) => table.setFilter('estado', e.target.value)}
              >
                <option value="">Todos</option>
                <option value="ACTIVA">Activa</option>
                <option value="CAMBIADA">Cambiada</option>
                <option value="ANULADA">Anulada</option>
              </select>
            </div>

            {table.hasActiveFilters && (
              <Button variant="secondary" size="sm" onClick={table.resetFilters}>
                Limpiar
              </Button>
            )}
          </div>
        }
      />

      <ComprobanteDetailModal
        comprobanteId={selectedId}
        onClose={() => setSelectedId(null)}
      />
    </div>
  );
}