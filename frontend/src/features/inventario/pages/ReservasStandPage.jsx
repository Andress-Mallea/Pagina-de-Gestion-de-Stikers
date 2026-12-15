import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import {
  AsyncCombobox,
  Button,
  ConfirmDialog,
  DataTable,
  EmptyState,
  ErrorState,
  StatusBadge,
  useToast,
} from '../../../shared/ui';
import { formatDate, formatDateTime, formatNumber } from '../../../shared/utils/formatters';
import {
  cancelarReservaStand,
  entregarReserva,
  fetchFeriasLookup,
  fetchReservasFeria,
  getClienteLabel,
  getDisenoInfo,
  liberarReservasExpiradas,
} from '../api/inventarioApi';
import { ReservaStandModal } from '../components/ReservaStandModal';
import styles from '../styles/Inventario.module.css';

const ACTIVE_RESERVA_STATES = new Set(['ACTIVA', 'PENDIENTE', 'VIGENTE']);

function formatFeriaLabel(f) {
  if (!f) return '';
  const fecha = f.fecha_inicio ? ` (${formatDate(f.fecha_inicio)})` : '';
  const estado = f.estado ? ` [${f.estado.replaceAll('_', ' ')}]` : '';
  return `${f.nombre}${fecha}${estado}`;
}

export function ReservasStandPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFeriaId = searchParams.get('feria_id') || '';

  const [includeNonActiveFerias, setIncludeNonActiveFerias] = useState(false);
  const [selectedFeriaObj, setSelectedFeriaObj] = useState(null);
  const [openCreateModal, setOpenCreateModal] = useState(false);
  const [confirmAction, setConfirmAction] = useState(null);
  const [actionError, setActionError] = useState(null);

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['estado'],
  });

  const feriaEstadoFilter = includeNonActiveFerias ? '' : 'EN_CURSO';

  const recentFeriasQuery = useQuery({
    queryKey: ['inventario', 'ferias-stand-recientes', feriaEstadoFilter],
    queryFn: ({ signal }) =>
      fetchFeriasLookup(
        { q: '', estado: feriaEstadoFilter, page: 1, page_size: 20 },
        { signal },
      ),
    staleTime: 60_000,
  });

  const recentFerias = recentFeriasQuery.data?.items || [];

  // Preselecciona automáticamente la primera feria EN_CURSO disponible
  useEffect(() => {
    if (!selectedFeriaId && recentFerias.length > 0) {
      setSelectedFeriaObj(recentFerias[0]);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('feria_id', String(recentFerias[0].id));
          return next;
        },
        { replace: true },
      );
    }
  }, [selectedFeriaId, recentFerias, setSearchParams]);

  const selectedFeria = useMemo(() => {
    if (selectedFeriaObj && String(selectedFeriaObj.id) === String(selectedFeriaId)) {
      return selectedFeriaObj;
    }
    return recentFerias.find((f) => String(f.id) === String(selectedFeriaId)) || null;
  }, [selectedFeriaObj, recentFerias, selectedFeriaId]);

  const isFeriaEnCurso = String(selectedFeria?.estado || '').toUpperCase() === 'EN_CURSO';

  function handleSelectFeria(feria) {
    setSelectedFeriaObj(feria);
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (feria?.id) {
          next.set('feria_id', String(feria.id));
        } else {
          next.delete('feria_id');
        }
        next.delete('page');
        return next;
      },
      { replace: true },
    );
  }

  function handleToggleIncludeNonActive(checked) {
    setIncludeNonActiveFerias(checked);
    // Si vuelve a "solo EN_CURSO" y la feria actual no está en curso, limpia selección
    if (!checked && selectedFeria && !isFeriaEnCurso) {
      handleSelectFeria(null);
    }
  }

  const reservasQuery = useQuery({
    queryKey: ['inventario', 'reservas', selectedFeriaId, table.queryParams],
    queryFn: ({ signal }) => fetchReservasFeria(selectedFeriaId, table.queryParams, { signal }),
    enabled: Boolean(selectedFeriaId),
    placeholderData: keepPreviousData,
  });

  const liberarMutation = useMutation({
    mutationFn: liberarReservasExpiradas,
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['inventario', 'reservas'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'alertas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      const count = res?.liberadas ?? res?.expiradas ?? res?.cantidad;
      notify(
        count !== undefined
          ? `Se liberaron ${formatNumber(count)} reserva(s) sin pago vencida(s) y su stock volvió a disponible.`
          : 'Revisión de reservas expiradas ejecutada y stock liberado.',
        'success',
      );
    },
    onError: (err) => {
      notify(err?.mensaje || err?.message || 'No se pudieron liberar reservas expiradas.', 'error');
    },
  });

  const rowActionMutation = useMutation({
    mutationFn: ({ type, id }) =>
      type === 'entregar' ? entregarReserva(id) : cancelarReservaStand(id),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['inventario', 'reservas'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'alertas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify(
        variables.type === 'entregar'
          ? 'Reserva marcada como entregada y stock descontado.'
          : 'Reserva cancelada y stock liberado.',
        'success',
      );
      setConfirmAction(null);
      setActionError(null);
    },
    onError: (err) => {
      setActionError(err?.mensaje || err?.message || 'No se pudo completar la acción.');
    },
  });

  const columns = useMemo(
    () => [
      {
        key: 'id',
        label: 'Reserva',
        sortable: true,
        render: (r) => <span className={styles.mono}>#{r.id}</span>,
      },
      {
        key: 'cliente',
        label: 'Cliente',
        render: (r) => getClienteLabel(r),
      },
      {
        key: 'diseno',
        label: 'Diseño',
        render: (r) => {
          const { id, titulo } = getDisenoInfo(r);
          return titulo ? (
            <div>
              <strong>{titulo}</strong>
              {id !== null && (
                <div className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
                  #{id}
                </div>
              )}
            </div>
          ) : id !== null ? (
            <span className={styles.mono}>Diseño #{id}</span>
          ) : (
            '—'
          );
        },
      },
      {
        key: 'cantidad',
        label: 'Cant.',
        align: 'right',
        render: (r) => formatNumber(r.cantidad),
      },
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
        label: 'Vencimiento',
        render: (r) => (r.expira_en ? formatDateTime(r.expira_en) : 'Hasta entrega'),
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (r) => {
          const isActiva = ACTIVE_RESERVA_STATES.has(String(r.estado || '').toUpperCase());
          if (!isActiva) {
            return <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>Cerrada</span>;
          }
          if (!isFeriaEnCurso) {
            return (
              <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>
                Solo consulta
              </span>
            );
          }
          return (
            <div className={styles.actionsRow} style={{ justifyContent: 'flex-end' }}>
              <Button
                size="sm"
                onClick={() => {
                  setActionError(null);
                  setConfirmAction({ type: 'entregar', row: r });
                }}
              >
                Entregar
              </Button>
              <Button
                size="sm"
                variant="danger"
                onClick={() => {
                  setActionError(null);
                  setConfirmAction({ type: 'cancelar', row: r });
                }}
              >
                Cancelar
              </Button>
            </div>
          );
        },
      },
    ],
    [isFeriaEnCurso],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Reservas en Stand</h1>
          <p className={styles.subtitle}>
            Gestiona apartados de ferias en curso. Usa{' '}
            <strong>Liberar vencidas sin pago</strong> para vencer automáticamente las reservas
            impagas que superaron los 90 minutos y devolver su stock a disponible (RN-10).
          </p>
        </div>

        <div className={styles.actionsRow}>
          <Button
            variant="secondary"
            loading={liberarMutation.isPending}
            title="Marca como EXPIRADA toda reserva SIN_PAGAR vencida (>90 min / fin Día 1) y libera su stock en Django."
            onClick={() => liberarMutation.mutate()}
          >
            Liberar vencidas sin pago
          </Button>
          <Button
            disabled={!selectedFeriaId || !isFeriaEnCurso}
            title={
              !isFeriaEnCurso
                ? 'Solo se pueden crear reservas en stand para ferias en estado EN_CURSO.'
                : undefined
            }
            onClick={() => setOpenCreateModal(true)}
          >
            Nueva reserva en stand
          </Button>
        </div>
      </div>

      <section className={styles.feriaSelectorCard} aria-label="Selección de feria">
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'flex-end',
            justifyContent: 'space-between',
            gap: '12px',
          }}
        >
          <div className={styles.filterField} style={{ maxWidth: '520px' }}>
            <label className={styles.filterLabel} htmlFor="res-stand-feria-combobox">
              {includeNonActiveFerias ? 'Feria (todas — solo consulta si no está en curso)' : 'Feria en curso'}
            </label>
            <AsyncCombobox
              id="res-stand-feria-combobox"
              queryKey={['inventario', 'ferias-stand-lookup', feriaEstadoFilter]}
              fetchOptions={async ({ q, signal }) => {
                const res = await fetchFeriasLookup(
                  { q, estado: feriaEstadoFilter, page: 1, page_size: 20 },
                  { signal },
                );
                return res.items;
              }}
              value={selectedFeriaId}
              selectedLabel={
                selectedFeria
                  ? formatFeriaLabel(selectedFeria)
                  : selectedFeriaId
                    ? `Feria #${selectedFeriaId}`
                    : ''
              }
              onSelect={handleSelectFeria}
              getOptionLabel={formatFeriaLabel}
              renderOption={(f) => (
                <div>
                  <strong>{f.nombre}</strong>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    {f.ciudad ? `${f.ciudad} · ` : ''}
                    {f.fecha_inicio ? formatDate(f.fecha_inicio) : 'Sin fecha'}
                    {f.estado ? ` · ${f.estado.replaceAll('_', ' ')}` : ''}
                  </div>
                </div>
              )}
              placeholder={
                includeNonActiveFerias
                  ? 'Buscar cualquier feria...'
                  : 'Buscar feria EN CURSO por nombre o ciudad...'
              }
              emptyMessage={
                includeNonActiveFerias
                  ? 'No se encontraron ferias.'
                  : 'No hay ferias EN_CURSO disponibles.'
              }
            />
          </div>

          <label
            htmlFor="res-stand-toggle-all"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              fontSize: '0.88rem',
              color: 'var(--color-text-muted)',
              cursor: 'pointer',
              paddingBottom: '8px',
            }}
          >
            <input
              id="res-stand-toggle-all"
              type="checkbox"
              checked={includeNonActiveFerias}
              onChange={(e) => handleToggleIncludeNonActive(e.target.checked)}
            />
            <span>Ver también ferias fuera de curso (solo consulta)</span>
          </label>
        </div>
      </section>

      {selectedFeria && !isFeriaEnCurso && (
        <div className={styles.infoBanner} role="status">
          La feria <strong>{selectedFeria.nombre}</strong> está en estado{' '}
          <strong>{selectedFeria.estado?.replaceAll('_', ' ')}</strong>. Modo solo consulta: para
          registrar o entregar reservas en stand, selecciona una feria <strong>EN CURSO</strong>.
        </div>
      )}

      {recentFeriasQuery.error && !selectedFeriaId ? (
        <ErrorState
          title="No se pudieron cargar las ferias"
          message={recentFeriasQuery.error?.mensaje || recentFeriasQuery.error?.message}
          onRetry={() => recentFeriasQuery.refetch()}
        />
      ) : !selectedFeriaId ? (
        <EmptyState
          title={includeNonActiveFerias ? 'Selecciona una feria' : 'No hay ninguna feria en curso'}
          description={
            includeNonActiveFerias
              ? 'Busca y elige una feria en el campo superior para consultar sus reservas.'
              : 'Cuando la cajera pase una feria a estado EN CURSO aparecerá aquí. También puedes activar la casilla superior para consultar ferias pasadas.'
          }
        />
      ) : (
        <DataTable
          caption="Listado paginado de reservas de la feria"
          columns={columns}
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
          emptyTitle="No hay reservas con este filtro"
          emptyDescription="Las reservas creadas por clientes o desde el stand para esta feria aparecerán aquí."
          filters={
            <div className={styles.filtersGroup}>
              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="res-stand-estado">
                  Estado de reserva
                </label>
                <select
                  id="res-stand-estado"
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
      )}

      <ReservaStandModal
        open={openCreateModal && isFeriaEnCurso}
        feria={selectedFeria}
        onClose={() => setOpenCreateModal(false)}
      />

      <ConfirmDialog
        open={Boolean(confirmAction)}
        title={
          confirmAction?.type === 'entregar'
            ? `Entregar reserva #${confirmAction?.row?.id}`
            : `Cancelar reserva #${confirmAction?.row?.id}`
        }
        message={
          confirmAction?.type === 'entregar'
            ? 'Al confirmar la entrega, el stock reservado se descontará definitivamente en inventario.'
            : 'Al cancelar esta reserva, el stock apartado volverá a estar disponible.'
        }
        confirmLabel={confirmAction?.type === 'entregar' ? 'Confirmar entrega' : 'Sí, cancelar'}
        tone={confirmAction?.type === 'entregar' ? 'primary' : 'danger'}
        loading={rowActionMutation.isPending}
        errorMessage={actionError}
        onCancel={() => {
          setConfirmAction(null);
          setActionError(null);
        }}
        onConfirm={() => {
          if (!confirmAction) return;
          rowActionMutation.mutate({
            type: confirmAction.type,
            id: confirmAction.row.id,
          });
        }}
      />
    </div>
  );
}