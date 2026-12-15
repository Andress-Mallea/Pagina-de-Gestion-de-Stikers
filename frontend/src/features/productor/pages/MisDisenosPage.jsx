import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import {
  Button,
  ConfirmDialog,
  DataTable,
  ImageThumbnail,
  Modal,
  StatusBadge,
  useToast,
} from '../../../shared/ui';
import { formatNumber } from '../../../shared/utils/formatters';
import { extractImageUrl } from '../../../shared/utils/media';
import { useAuth } from '../../auth/context/AuthContext';
import { deleteDiseno, fetchCategorias, fetchDisenos } from '../api/productorApi';
import { ConsentimientosModal } from '../components/ConsentimientosModal';
import { DisenoFormModal } from '../components/DisenoFormModal';
import styles from '../styles/Productor.module.css';

function getAutorInfo(row) {
  const autorObj = row?.autor && typeof row.autor === 'object' ? row.autor : null;
  const rawId =
    row?.autor_id ??
    autorObj?.id ??
    (typeof row?.autor === 'number' || /^\d+$/.test(String(row?.autor ?? ''))
      ? Number(row.autor)
      : null);

  const autorId = rawId !== null && rawId !== undefined ? Number(rawId) : null;
  const autorNombre =
    row?.autor_nombre ??
    autorObj?.nombre ??
    autorObj?.nombre_completo ??
    autorObj?.email ??
    (typeof row?.autor === 'string' && !/^\d+$/.test(row.autor) ? row.autor : null);

  return { autorId, autorNombre };
}

export function MisDisenosPage({ scopePrefix = 'productor' }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['q', 'categoria_id', 'tipo', 'solo_mios'],
  });

  const [searchInput, setSearchInput] = useState(table.filters.q);
  const debouncedSearch = useDebouncedValue(searchInput, 300);

  const [formTarget, setFormTarget] = useState(null);
  const [consentTarget, setConsentTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteError, setDeleteError] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);

  useEffect(() => {
    if (debouncedSearch !== table.filters.q) {
      table.setFilter('q', debouncedSearch);
    }
  }, [debouncedSearch, table.filters.q, table.setFilter]);

  useEffect(() => {
    setSearchInput(table.filters.q);
  }, [table.filters.q]);

  const categoriasQuery = useQuery({
    queryKey: ['categorias'],
    queryFn: ({ signal }) => fetchCategorias({ signal }),
    staleTime: 5 * 60_000,
  });

  const apiParams = useMemo(() => {
    const params = { ...table.queryParams };
    if (params.solo_mios === '1' && user?.id) {
      params.autor_id = user.id;
    }
    delete params.solo_mios;
    return params;
  }, [table.queryParams, user?.id]);

  const disenosQuery = useQuery({
    queryKey: [scopePrefix, 'disenos', apiParams],
    queryFn: ({ signal }) => fetchDisenos(apiParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => deleteDiseno(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [scopePrefix, 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'alertas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Diseño dado de baja correctamente.', 'success');
      setDeleteTarget(null);
      setDeleteError(null);
    },
    onError: (err) => {
      setDeleteError(err?.mensaje || err?.message || 'No se pudo dar de baja el diseño.');
    },
  });

  const categorias = categoriasQuery.data || [];

  const columns = useMemo(
    () => [
      {
        key: 'imagen',
        label: 'Imagen',
        render: (row) => (
          <ImageThumbnail
            src={extractImageUrl(row)}
            alt={row.titulo || row.nombre || `Diseño #${row.id}`}
            size="md"
            onPreview={(src, alt) => setImagePreview({ src, alt })}
          />
        ),
      },
      {
        key: 'titulo',
        label: 'Diseño',
        sortable: true,
        render: (row) => {
          const { autorId, autorNombre } = getAutorInfo(row);
          const isOwner = Boolean(user?.id && autorId !== null && autorId === Number(user.id));
          const autorLabel = isOwner
            ? 'Tu autoría'
            : autorNombre || (autorId !== null ? `Autor #${autorId}` : 'Sin autor');

          return (
            <div>
              <strong>{row.titulo || row.nombre}</strong>
              <div style={{ display: 'flex', gap: '6px', alignItems: 'center', marginTop: '3px' }}>
                <span className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
                  #{row.id}
                </span>
                <StatusBadge tone={isOwner ? 'info' : 'neutral'} label={autorLabel} />
              </div>
            </div>
          );
        },
      },
      {
        key: 'categoria',
        label: 'Categoría',
        render: (row) => row.categoria_nombre || row.categoria?.nombre || '—',
      },
      {
        key: 'tipo',
        label: 'Clasificación',
        render: (row) => <StatusBadge status={row.tipo || row.clasificacion || 'REGULAR'} />,
      },
      {
        key: 'stock_actual',
        label: 'Stock / Mín.',
        align: 'right',
        sortable: true,
        render: (row) => {
          const actual = Number(row.stock_actual ?? 0);
          const minimo = Number(row.stock_minimo ?? 0);
          const bajoMinimo = actual < minimo;
          return (
            <span className={bajoMinimo ? styles.deficitValue : undefined}>
              {formatNumber(actual)} / {formatNumber(minimo)}
            </span>
          );
        },
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (row) => {
          const { autorId } = getAutorInfo(row);
          const isOwner = Boolean(user?.id && autorId !== null && autorId === Number(user.id));
          return (
            <div className={styles.actionsRow} style={{ justifyContent: 'flex-end' }}>
              <Button size="sm" variant="secondary" onClick={() => setFormTarget(row)}>
                Editar
              </Button>
              {isOwner && (
                <Button size="sm" variant="ghost" onClick={() => setConsentTarget(row)}>
                  Autoría
                </Button>
              )}
              <Button
                size="sm"
                variant="danger"
                onClick={() => {
                  setDeleteError(null);
                  setDeleteTarget(row);
                }}
              >
                Baja
              </Button>
            </div>
          );
        },
      },
    ],
    [user?.id],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Mis Diseños y Autoría</h1>
          <p className={styles.subtitle}>
            Gestiona tu catálogo con imágenes y controla quién tiene consentimiento explícito para
            editar tus piezas (RN-01).
          </p>
        </div>

        <Button onClick={() => setFormTarget({})}>Nuevo diseño</Button>
      </div>

      <DataTable
        caption="Listado paginado de diseños"
        columns={columns}
        items={disenosQuery.data?.items || []}
        meta={disenosQuery.data?.meta}
        isLoading={disenosQuery.isLoading}
        isFetching={disenosQuery.isFetching}
        error={disenosQuery.error}
        onRetry={() => disenosQuery.refetch()}
        sort={table.sort}
        order={table.order}
        onSortChange={table.setSort}
        onPageChange={table.setPage}
        onPageSizeChange={table.setPageSize}
        emptyTitle="No se encontraron diseños"
        emptyDescription="Crea un nuevo diseño o ajusta los filtros aplicados."
        emptyAction={<Button onClick={() => setFormTarget({})}>Crear diseño</Button>}
        filters={
          <div className={styles.filtersGroup}>
            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="dis-search">
                Buscar por título
              </label>
              <input
                id="dis-search"
                type="search"
                className={styles.filterControl}
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Buscar diseño..."
              />
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="dis-cat-filter">
                Categoría
              </label>
              <select
                id="dis-cat-filter"
                className={styles.filterControl}
                value={table.filters.categoria_id}
                onChange={(e) => table.setFilter('categoria_id', e.target.value)}
              >
                <option value="">Todas</option>
                {categorias.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.nombre}
                  </option>
                ))}
              </select>
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="dis-tipo-filter">
                Clasificación
              </label>
              <select
                id="dis-tipo-filter"
                className={styles.filterControl}
                value={table.filters.tipo}
                onChange={(e) => table.setFilter('tipo', e.target.value)}
              >
                <option value="">Todas</option>
                <option value="REGULAR">Regular</option>
                <option value="FAVORITO">Favorito</option>
              </select>
            </div>

            <label className={styles.checkboxFilter} htmlFor="dis-solo-mios">
              <input
                id="dis-solo-mios"
                type="checkbox"
                checked={table.filters.solo_mios === '1'}
                onChange={(e) => table.setFilter('solo_mios', e.target.checked ? '1' : '')}
              />
              <span>Solo mis diseños</span>
            </label>

            {table.hasActiveFilters && (
              <Button variant="secondary" size="sm" onClick={table.resetFilters}>
                Limpiar
              </Button>
            )}
          </div>
        }
      />

      <DisenoFormModal
        open={Boolean(formTarget)}
        diseno={formTarget?.id ? formTarget : null}
        categorias={categorias}
        onClose={() => setFormTarget(null)}
      />

      <ConsentimientosModal diseno={consentTarget} onClose={() => setConsentTarget(null)} />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={`Dar de baja diseño #${deleteTarget?.id}`}
        message={`¿Confirmas la baja lógica de "${deleteTarget?.titulo}"? Si el diseño pertenece a otro autor sin consentimiento activo, el servidor bloqueará la operación (RN-01).`}
        confirmLabel="Sí, dar de baja"
        loading={deleteMutation.isPending}
        errorMessage={deleteError}
        onCancel={() => {
          setDeleteTarget(null);
          setDeleteError(null);
        }}
        onConfirm={() => {
          if (deleteTarget) deleteMutation.mutate(deleteTarget.id);
        }}
      />

      <Modal
        open={Boolean(imagePreview)}
        title={imagePreview?.alt || 'Vista previa'}
        size="md"
        onClose={() => setImagePreview(null)}
        footer={
          <Button variant="secondary" onClick={() => setImagePreview(null)}>
            Cerrar
          </Button>
        }
      >
        {imagePreview && (
          <img
            src={imagePreview.src}
            alt={imagePreview.alt}
            className={styles.fullPreviewImg}
          />
        )}
      </Modal>
    </div>
  );
}