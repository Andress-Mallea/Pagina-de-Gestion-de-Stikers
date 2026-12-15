import { useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, ConfirmDialog, DataTable, ImageThumbnail, StatusBadge, useToast } from '../../../shared/ui';
import { formatDateTime, formatNumber } from '../../../shared/utils/formatters';
import { extractImageUrl } from '../../../shared/utils/media';
import { cancelarEncargo, fetchMisEncargos } from '../api/clienteApi';
import { EncargoModal } from '../components/EncargoModal';
import styles from '../styles/Cliente.module.css';

const CANCELABLE_ENCARGO_STATES = new Set(['PENDIENTE', 'ACEPTADO']);

export function MisEncargosPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['estado'],
  });

  const [openEncargoModal, setOpenEncargoModal] = useState(false);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelError, setCancelError] = useState(null);

  const encargosQuery = useQuery({
    queryKey: ['cliente', 'encargos', table.queryParams],
    queryFn: ({ signal }) => fetchMisEncargos(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => cancelarEncargo(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cliente', 'encargos'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Encargo cancelado correctamente.', 'success');
      setCancelTarget(null);
      setCancelError(null);
    },
    onError: (err) => {
      setCancelError(err?.mensaje || err?.message || 'No se pudo cancelar el encargo.');
    },
  });

  const columns = useMemo(
    () => [
      {
        key: 'id',
        label: 'ID',
        sortable: true,
        render: (r) => <span className={styles.mono}>#{r.id}</span>,
      },
      {
        key: 'tipo',
        label: 'Modalidad',
        render: (r) => {
          const isExistente =
            String(r.tipo_encargo || '').toUpperCase() === 'EXISTENTE' || Boolean(r.diseno_id);
          return (
            <StatusBadge
              tone={isExistente ? 'info' : 'neutral'}
              label={isExistente ? 'Catálogo' : 'Personalizado'}
            />
          );
        },
      },
      {
        key: 'descripcion',
        label: 'Detalle del encargo',
        render: (r) => {
          const imgSrc = extractImageUrl(r);
          return (
            <div className={styles.optionWithThumb}>
              {imgSrc && <ImageThumbnail src={imgSrc} alt={r.diseno_titulo || `Encargo #${r.id}`} size="sm" />}
              <div>
                {(r.titulo || r.diseno_titulo) && (
                  <strong>{r.titulo || r.diseno_titulo}</strong>
                )}
                <div style={{ color: 'var(--color-text-muted)', fontSize: '0.88rem' }}>
                  {r.descripcion}
                </div>
              </div>
            </div>
          );
        },
      },
      {
        key: 'cantidad',
        label: 'Cant.',
        align: 'right',
        render: (r) => formatNumber(r.cantidad ?? 1),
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
                setCancelTarget(r);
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
          <h1 className={styles.title}>Mis Encargos</h1>
          <p className={styles.subtitle}>
            Consulta y gestiona tus encargos de diseños del catálogo o personalizados (privacidad
            RN-14).
          </p>
        </div>

        <Button onClick={() => setOpenEncargoModal(true)}>Nuevo encargo</Button>
      </div>

      <DataTable
        caption="Listado paginado de mis encargos"
        columns={columns}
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
        emptyDescription="Solicita un diseño del catálogo o uno nuevo personalizado."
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

      <EncargoModal open={openEncargoModal} onClose={() => setOpenEncargoModal(false)} />

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title={`Cancelar encargo #${cancelTarget?.id}`}
        message="Si el encargo ya tenía stock apartado, volverá a estar disponible. ¿Deseas cancelarlo?"
        confirmLabel="Sí, cancelar"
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