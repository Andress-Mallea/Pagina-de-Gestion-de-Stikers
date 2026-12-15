import { useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, ConfirmDialog, DataTable, StatusBadge, useToast } from '../../../shared/ui';
import { formatDateTime } from '../../../shared/utils/formatters';
import {
  cancelarEncargo,
  cancelarReserva,
  fetchMisEncargos,
  fetchMisReservas,
} from '../api/clienteApi';
import { EncargoModal } from '../components/EncargoModal';
import { ReservaModal } from '../components/ReservaModal';
import styles from '../styles/Cliente.module.css';

const CANCELABLE_RESERVA_STATES = new Set(['ACTIVA', 'PENDIENTE', 'VIGENTE']);
const CANCELABLE_ENCARGO_STATES = new Set(['PENDIENTE', 'ACEPTADO']);

export function MisReservasEncargosPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const activeTab = searchParams.get('tab') === 'encargos' ? 'encargos' : 'reservas';

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['estado'],
  });

  const [openReservaModal, setOpenReservaModal] = useState(false);
  const [openEncargoModal, setOpenEncargoModal] = useState(false);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelError, setCancelError] = useState(null);

  function switchTab(nextTab) {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('tab', nextTab);
        next.delete('page');
        next.delete('estado');
        return next;
      },
      { replace: true },
    );
  }

  const reservasQuery = useQuery({
    queryKey: ['cliente', 'reservas', table.queryParams],
    queryFn: ({ signal }) => fetchMisReservas(table.queryParams, { signal }),
    enabled: activeTab === 'reservas',
    placeholderData: keepPreviousData,
  });

  const encargosQuery = useQuery({
    queryKey: ['cliente', 'encargos', table.queryParams],
    queryFn: ({ signal }) => fetchMisEncargos(table.queryParams, { signal }),
    enabled: activeTab === 'encargos',
    placeholderData: keepPreviousData,
  });

  const cancelMutation = useMutation({
    mutationFn: ({ type, id }) =>
      type === 'reserva' ? cancelarReserva(id) : cancelarEncargo(id),
    onSuccess: (_, variables) => {
      if (variables.type === 'reserva') {
        queryClient.invalidateQueries({ queryKey: ['cliente', 'reservas'] });
        notify('Reserva cancelada y stock liberado.', 'success');
      } else {
        queryClient.invalidateQueries({ queryKey: ['cliente', 'encargos'] });
        notify('Encargo cancelado correctamente.', 'success');
      }
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      setCancelTarget(null);
      setCancelError(null);
    },
    onError: (err) => {
      setCancelError(err?.mensaje || err?.message || 'No se pudo cancelar el registro.');
    },
  });

  const reservaColumns = useMemo(
    () => [
      { key: 'id', label: 'ID', sortable: true, render: (r) => <span className={styles.mono}>#{r.id}</span> },
      {
        key: 'feria_id',
        label: 'Feria',
        render: (r) => r.feria_nombre || `Feria #${r.feria_id ?? '—'}`,
      },
      {
        key: 'diseno_id',
        label: 'Diseño',
        render: (r) => r.diseno_titulo || `Diseño #${r.diseno_id ?? '—'}`,
      },
      { key: 'cantidad', label: 'Cant.', align: 'right' },
      {
        key: 'tipo_pago',
        label: 'Pago',
        render: (r) => (r.tipo_pago ? <StatusBadge status={r.tipo_pago} /> : '—'),
      },
      {
        key: 'estado',
        label: 'Estado',
        render: (r) => <StatusBadge status={r.estado} />,
      },
      {
        key: 'expira_en',
        label: 'Vigencia / Vencimiento',
        render: (r) => (r.expira_en ? formatDateTime(r.expira_en) : 'Hasta entrega'),
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (r) =>
          CANCELABLE_RESERVA_STATES.has(String(r.estado || '').toUpperCase()) ? (
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                setCancelError(null);
                setCancelTarget({ type: 'reserva', row: r });
              }}
            >
              Cancelar
            </Button>
          ) : (
            <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>Sin acciones</span>
          ),
      },
    ],
    [],
  );

  const encargoColumns = useMemo(
    () => [
      { key: 'id', label: 'ID', sortable: true, render: (r) => <span className={styles.mono}>#{r.id}</span> },
      {
        key: 'descripcion',
        label: 'Encargo',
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
        label: 'Solicitado',
        sortable: true,
        render: (r) => formatDateTime(r.creado_en),
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (r) =>
          CANCELABLE_ENCARGO_STATES.has(String(r.estado || '').toUpperCase()) ? (
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                setCancelError(null);
                setCancelTarget({ type: 'encargo', row: r });
              }}
            >
              Cancelar
            </Button>
          ) : (
            <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>Sin acciones</span>
          ),
      },
    ],
    [],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Mis Reservas y Encargos</h1>
          <p className={styles.subtitle}>
            Solo tú puedes ver y gestionar tus propios registros (privacidad RN-14).
          </p>
        </div>

        <div className={styles.actionsRow}>
          <Button variant="secondary" onClick={() => setOpenReservaModal(true)}>
            Nueva reserva
          </Button>
          <Button onClick={() => setOpenEncargoModal(true)}>Nuevo encargo</Button>
        </div>
      </div>

      <div role="tablist" aria-label="Tipo de solicitud" className={styles.tabsBar}>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'reservas'}
          className={`${styles.tabBtn} ${activeTab === 'reservas' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('reservas')}
        >
          Mis Reservas (RN-10)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'encargos'}
          className={`${styles.tabBtn} ${activeTab === 'encargos' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('encargos')}
        >
          Mis Encargos (RN-12)
        </button>
      </div>

      {activeTab === 'reservas' ? (
        <DataTable
          caption="Listado paginado de mis reservas"
          columns={reservaColumns}
          items={reservasQuery.data?.items || []}
          meta={reservasQuery.data?.meta}
          isLoading={reservasQuery.isLoading}
          isFetching={reservasQuery.isFetching}
          error={reservasQuery.error}
          onRetry={() => reservasQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="Todavía no tienes reservas"
          emptyDescription="Aparta una pieza desde aquí o desde el catálogo para recogerla en feria."
          emptyAction={<Button onClick={() => setOpenReservaModal(true)}>Crear mi primera reserva</Button>}
          filters={
            <div className={styles.filtersGroup}>
              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="res-estado-filter">
                  Estado de reserva
                </label>
                <select
                  id="res-estado-filter"
                  className={styles.filterControl}
                  value={table.filters.estado}
                  onChange={(e) => table.setFilter('estado', e.target.value)}
                >
                  <option value="">Todos</option>
                  <option value="ACTIVA">Activa</option>
                  <option value="ENTREGADA">Entregada</option>
                  <option value="EXPIRADA">Expirada</option>
                  <option value="CANCELADA">Cancelada</option>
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
      ) : (
        <DataTable
          caption="Listado paginado de mis encargos personalizados"
          columns={encargoColumns}
          items={encargosQuery.data?.items || []}
          meta={encargosQuery.data?.meta}
          isLoading={encargosQuery.isLoading}
          isFetching={encargosQuery.isFetching}
          error={encargosQuery.error}
          onRetry={() => encargosQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="Todavía no tienes encargos"
          emptyDescription="Solicita un diseño personalizado respetando las reglas del artista."
          emptyAction={<Button onClick={() => setOpenEncargoModal(true)}>Solicitar encargo</Button>}
          filters={
            <div className={styles.filtersGroup}>
              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="enc-estado-filter">
                  Estado de encargo
                </label>
                <select
                  id="enc-estado-filter"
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
      )}

      <ReservaModal open={openReservaModal} onClose={() => setOpenReservaModal(false)} />
      <EncargoModal open={openEncargoModal} onClose={() => setOpenEncargoModal(false)} />

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title={
          cancelTarget?.type === 'reserva'
            ? `Cancelar reserva #${cancelTarget?.row?.id}`
            : `Cancelar encargo #${cancelTarget?.row?.id}`
        }
        message="Esta acción liberará el stock reservado asociado. ¿Deseas continuar?"
        confirmLabel="Sí, cancelar"
        loading={cancelMutation.isPending}
        errorMessage={cancelError}
        onCancel={() => {
          setCancelTarget(null);
          setCancelError(null);
        }}
        onConfirm={() => {
          if (!cancelTarget) return;
          cancelMutation.mutate({ type: cancelTarget.type, id: cancelTarget.row.id });
        }}
      />
    </div>
  );
}