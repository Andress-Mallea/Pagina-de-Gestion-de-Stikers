import { useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, ConfirmDialog, DataTable, StatusBadge, useToast } from '../../../shared/ui';
import { formatDateTime } from '../../../shared/utils/formatters';
import { cancelarEncargoProductor, fetchEncargos } from '../api/productorApi';
import { EncargoAccionModal } from '../components/EncargoAccionModal';
import styles from '../styles/Productor.module.css';

export function EncargosProductorPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['estado'],
  });

  const [actionTarget, setActionTarget] = useState(null); // { encargo, nextEstado }
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelError, setCancelError] = useState(null);

  const query = useQuery({
    queryKey: ['productor', 'encargos', table.queryParams],
    queryFn: ({ signal }) => fetchEncargos(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => cancelarEncargoProductor(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['productor', 'encargos'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'alertas'] });
      notify('Encargo cancelado y stock reservado liberado.', 'success');
      setCancelTarget(null);
      setCancelError(null);
    },
    onError: (err) => {
      setCancelError(err?.mensaje || err?.message || 'No se pudo cancelar el encargo.');
    },
  });

  const columns = useMemo(
    () => [
      { key: 'id', label: 'ID', sortable: true, render: (r) => <span className={styles.mono}>#{r.id}</span> },
      {
        key: 'cliente',
        label: 'Cliente',
        render: (r) => r.cliente_nombre || r.cliente_email || `Cliente #${r.cliente_id ?? '—'}`,
      },
      {
        key: 'descripcion',
        label: 'Solicitud',
        render: (r) => (
          <div>
            {r.titulo && <strong>{r.titulo}</strong>}
            <div style={{ color: 'var(--color-text-muted)', fontSize: '0.88rem' }}>
              {r.descripcion}
            </div>
          </div>
        ),
      },
      {
        key: 'etiqueta_contenido',
        label: 'Contenido',
        render: (r) => <StatusBadge status={r.etiqueta_contenido || 'APTO'} />,
      },
      {
        key: 'estado',
        label: 'Estado',
        render: (r) => <StatusBadge status={r.estado} />,
      },
      {
        key: 'creado_en',
        label: 'Fecha',
        sortable: true,
        render: (r) => formatDateTime(r.creado_en),
      },
      {
        key: 'tipo_encargo',
        label: 'Tipo',
        render: (r) => {
          const isExistente =
            String(r.tipo_encargo || '').toUpperCase() === 'EXISTENTE' || Boolean(r.diseno_id);
          return (
            <StatusBadge
              tone={isExistente ? 'info' : 'neutral'}
              label={isExistente ? `Catálogo (×${r.cantidad ?? 1})` : `Nuevo (×${r.cantidad ?? 1})`}
            />
          );
        },
      },
      {
        key: 'descripcion',
        label: 'Solicitud',
        render: (r) => (
          <div>
            {(r.titulo || r.diseno_titulo) && <strong>{r.titulo || r.diseno_titulo}</strong>}
            <div style={{ color: 'var(--color-text-muted)', fontSize: '0.88rem' }}>
              {r.descripcion}
            </div>
          </div>
        ),
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (r) => {
          const estado = String(r.estado || '').toUpperCase();
          if (estado === 'PENDIENTE') {
            return (
              <div className={styles.actionsRow} style={{ justifyContent: 'flex-end' }}>
                <Button
                  size="sm"
                  onClick={() => setActionTarget({ encargo: r, nextEstado: 'ACEPTADO' })}
                >
                  Aceptar
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => setActionTarget({ encargo: r, nextEstado: 'RECHAZADO' })}
                >
                  Rechazar
                </Button>
              </div>
            );
          }

          if (estado === 'ACEPTADO') {
            return (
              <div className={styles.actionsRow} style={{ justifyContent: 'flex-end' }}>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setActionTarget({ encargo: r, nextEstado: 'ENTREGADO' })}
                >
                  Entregar
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => {
                    setCancelError(null);
                    setCancelTarget(r);
                  }}
                >
                  Cancelar
                </Button>
              </div>
            );
          }

          return <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>Cerrado</span>;
        },
      },
    ],
    [],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Gestión de Encargos Personalizados</h1>
          <p className={styles.subtitle}>
            Revisa solicitudes filtradas por reglas de contenido (RN-12), reserva stock al aceptar o
            libéralo al cancelar.
          </p>
        </div>
      </div>

      <DataTable
        caption="Listado paginado de encargos recibidos"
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
        emptyTitle="No hay encargos con ese filtro"
        emptyDescription="Cuando los clientes envíen solicitudes personalizadas aparecerán aquí."
        filters={
          <div className={styles.filtersGroup}>
            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="prod-enc-estado">
                Estado del encargo
              </label>
              <select
                id="prod-enc-estado"
                className={styles.filterControl}
                value={table.filters.estado}
                onChange={(e) => table.setFilter('estado', e.target.value)}
              >
                <option value="">Todos</option>
                <option value="PENDIENTE">Pendiente</option>
                <option value="ACEPTADO">Aceptado</option>
                <option value="ENTREGADO">Entregado</option>
                <option value="RECHAZADO">Rechazado</option>
                <option value="CANCELADO">Cancelado</option>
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

      <EncargoAccionModal target={actionTarget} onClose={() => setActionTarget(null)} />

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title={`Cancelar encargo #${cancelTarget?.id}`}
        message="Al cancelar un encargo aceptado, el stock reservado vuelve automáticamente a disponible (RN-12). ¿Deseas continuar?"
        confirmLabel="Sí, cancelar encargo"
        loading={cancelMutation.isPending}
        errorMessage={cancelError}
        onCancel={() => {
          setCancelTarget(null);
          setCancelError(null);
        }}
        onConfirm={() => {
          if (cancelTarget) cancelMutation.mutate(cancelTarget.id);
        }}
      />
    </div>
  );
}