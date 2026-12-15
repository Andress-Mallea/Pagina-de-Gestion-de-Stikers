import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import {
  AsyncCombobox,
  Button,
  ConfirmDialog,
  DataTable,
  EmptyState,
  StatusBadge,
  useToast,
} from '../../../shared/ui';
import { formatCurrency, formatDate, formatDateTime } from '../../../shared/utils/formatters';
import {
  FERIA_TRANSITIONS,
  cambiarEstadoFeria,
  fetchCategorias,
  fetchFeriaDetalle,
  fetchFerias,
  fetchFeriasLookup,
  fetchVentasFeria,
  getResponsableLabel,
} from '../api/cajeraApi';
import { AnularVentaModal } from '../components/AnularVentaModal';
import { FeriaFormModal } from '../components/FeriaFormModal';
import { PrecioCategoriaModal } from '../components/PrecioCategoriaModal';
import styles from '../styles/Cajera.module.css';

const VALID_TABS = new Set(['ferias', 'ventas', 'precios']);

function formatFeriaLabel(f) {
  if (!f) return '';
  const fecha = f.fecha_inicio ? ` (${formatDate(f.fecha_inicio)})` : '';
  const estado = f.estado ? ` [${f.estado.replaceAll('_', ' ')}]` : '';
  return `${f.nombre}${fecha}${estado}`;
}

export function FeriasAnulacionesPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const rawTab = searchParams.get('tab');
  const activeTab = VALID_TABS.has(rawTab) ? rawTab : 'ferias';
  const selectedFeriaId = searchParams.get('feria_id') || '';

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['q', 'estado'],
  });

  const [searchInput, setSearchInput] = useState(table.filters.q);
  const debouncedSearch = useDebouncedValue(searchInput, 300);

  const [selectedFeriaObj, setSelectedFeriaObj] = useState(null);
  const [openCreateFeria, setOpenCreateFeria] = useState(false);
  const [transitionTarget, setTransitionTarget] = useState(null);
  const [transitionError, setTransitionError] = useState(null);
  const [anularTarget, setAnularTarget] = useState(null);
  const [precioTarget, setPrecioTarget] = useState(null);

  useEffect(() => {
    if (activeTab === 'ferias' && debouncedSearch !== table.filters.q) {
      table.setFilter('q', debouncedSearch);
    }
  }, [activeTab, debouncedSearch, table.filters.q, table.setFilter]);

  useEffect(() => {
    setSearchInput(table.filters.q);
  }, [table.filters.q]);

  function switchTab(nextTab) {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('tab', nextTab);
        next.delete('page');
        next.delete('estado');
        next.delete('q');
        return next;
      },
      { replace: true },
    );
  }

  const feriasQuery = useQuery({
    queryKey: ['cajera', 'ferias', table.queryParams],
    queryFn: ({ signal }) => fetchFerias(table.queryParams, { signal }),
    enabled: activeTab === 'ferias',
    placeholderData: keepPreviousData,
  });

  // Preselecciona automáticamente una feria EN_CURSO al abrir Ventas y Anulaciones
  const feriasEnCursoQuery = useQuery({
    queryKey: ['cajera', 'ferias-lookup', 'EN_CURSO'],
    queryFn: ({ signal }) =>
      fetchFeriasLookup({ q: '', estado: 'EN_CURSO', page: 1, page_size: 20 }, { signal }),
    enabled: activeTab === 'ventas',
    placeholderData: keepPreviousData,
  });

  const feriasEnCurso = feriasEnCursoQuery.data?.items || [];

  useEffect(() => {
    if (activeTab === 'ventas' && !selectedFeriaId && feriasEnCurso.length > 0) {
      setSelectedFeriaObj(feriasEnCurso[0]);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('feria_id', String(feriasEnCurso[0].id));
          return next;
        },
        { replace: true },
      );
    }
  }, [activeTab, selectedFeriaId, feriasEnCurso, setSearchParams]);

  const feriaDetalleQuery = useQuery({
    queryKey: ['cajera', 'feria-detalle', selectedFeriaId],
    queryFn: ({ signal }) => fetchFeriaDetalle(selectedFeriaId, { signal }),
    enabled: activeTab === 'ventas' && Boolean(selectedFeriaId),
  });

  const selectedFeria = useMemo(() => {
    if (feriaDetalleQuery.data && String(feriaDetalleQuery.data.id) === String(selectedFeriaId)) {
      return feriaDetalleQuery.data;
    }
    if (selectedFeriaObj && String(selectedFeriaObj.id) === String(selectedFeriaId)) {
      return selectedFeriaObj;
    }
    return feriasEnCurso.find((f) => String(f.id) === String(selectedFeriaId)) || null;
  }, [feriaDetalleQuery.data, selectedFeriaObj, feriasEnCurso, selectedFeriaId]);

  const isSelectedFeriaEnCurso =
    String(selectedFeria?.estado || '').toUpperCase() === 'EN_CURSO';

  const ventasQuery = useQuery({
    queryKey: ['cajera', 'ventas', selectedFeriaId, table.queryParams],
    queryFn: ({ signal }) => fetchVentasFeria(selectedFeriaId, table.queryParams, { signal }),
    enabled: activeTab === 'ventas' && Boolean(selectedFeriaId) && isSelectedFeriaEnCurso,
    placeholderData: keepPreviousData,
  });

  const categoriasQuery = useQuery({
    queryKey: ['categorias'],
    queryFn: ({ signal }) => fetchCategorias({ signal }),
    enabled: activeTab === 'precios',
    staleTime: 60_000,
  });

  const transitionMutation = useMutation({
    mutationFn: ({ id, estado }) => cambiarEstadoFeria(id, estado),
    onSuccess: (_, vars) => {
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ferias'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ferias-lookup'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'feria-detalle'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      notify(`Feria #${vars.id} actualizada a ${vars.estado.replaceAll('_', ' ')}.`, 'success');
      setTransitionTarget(null);
      setTransitionError(null);
    },
    onError: (err) => {
      setTransitionError(err?.mensaje || err?.message || 'Transición de estado rechazada.');
    },
  });

  const feriasColumns = useMemo(
    () => [
      {
        key: 'nombre',
        label: 'Feria',
        sortable: true,
        render: (r) => (
          <div>
            <strong>{r.nombre}</strong>
            <div style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>
              <span className={styles.mono}>#{r.id}</span>
              {r.ciudad ? ` · ${r.ciudad}` : ''}
            </div>
          </div>
        ),
      },
      {
        key: 'fecha_inicio',
        label: 'Fechas',
        sortable: true,
        render: (r) => `${formatDate(r.fecha_inicio)} – ${formatDate(r.fecha_fin)}`,
      },
      {
        key: 'estado',
        label: 'Estado (RN-03)',
        render: (r) => <StatusBadge status={r.estado} />,
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (r) => {
          const estado = String(r.estado || '').toUpperCase();
          const rule = FERIA_TRANSITIONS[estado];
          const isEnCurso = estado === 'EN_CURSO';

          return (
            <div className={styles.actionsRow} style={{ justifyContent: 'flex-end' }}>
              {rule?.next && (
                <Button
                  size="sm"
                  onClick={() => {
                    setTransitionError(null);
                    setTransitionTarget({
                      feria: r,
                      nextEstado: rule.next,
                      label: rule.label,
                    });
                  }}
                >
                  {rule.label}
                </Button>
              )}
              {isEnCurso && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setSelectedFeriaObj(r);
                    setSearchParams(
                      (prev) => {
                        const next = new URLSearchParams(prev);
                        next.set('tab', 'ventas');
                        next.set('feria_id', String(r.id));
                        next.delete('page');
                        next.delete('estado');
                        next.delete('q');
                        return next;
                      },
                      { replace: false },
                    );
                  }}
                >
                  Ventas / Anular
                </Button>
              )}
            </div>
          );
        },
      },
    ],
    [setSearchParams],
  );

  const ventasColumns = useMemo(
    () => [
      {
        key: 'codigo_comprobante',
        label: 'Comprobante',
        render: (r) => <span className={styles.mono}>{r.codigo_comprobante || `#${r.id}`}</span>,
      },
      {
        key: 'creado_en',
        label: 'Fecha',
        sortable: true,
        render: (r) => formatDateTime(r.creado_en || r.fecha),
      },
      {
        key: 'cajero',
        label: 'Responsable',
        render: (r) => getResponsableLabel(r),
      },
      {
        key: 'descuento_promo',
        label: 'Desc. 5×15',
        align: 'right',
        render: (r) => formatCurrency(r.descuento_promo ?? 0),
      },
      {
        key: 'total',
        label: 'Total',
        align: 'right',
        sortable: true,
        render: (r) => <strong>{formatCurrency(r.total)}</strong>,
      },
      {
        key: 'estado',
        label: 'Estado',
        render: (r) => <StatusBadge status={r.estado || 'ACTIVA'} />,
      },
      {
        key: 'acciones',
        label: 'Anulación (RN-04)',
        align: 'right',
        render: (r) => {
          const isActiva = String(r.estado || 'ACTIVA').toUpperCase() === 'ACTIVA';
          if (!isActiva) {
            return (
              <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>
                {r.motivo_anulacion || 'Procesada'}
              </span>
            );
          }
          return (
            <Button size="sm" variant="danger" onClick={() => setAnularTarget(r)}>
              Anular / Cambiar
            </Button>
          );
        },
      },
    ],
    [],
  );

  const categoriasColumns = useMemo(
    () => [
      { key: 'id', label: 'ID', render: (c) => <span className={styles.mono}>#{c.id}</span> },
      { key: 'nombre', label: 'Categoría', render: (c) => <strong>{c.nombre}</strong> },
      {
        key: 'precio_unitario',
        label: 'Precio unitario actual',
        align: 'right',
        render: (c) => <strong>{formatCurrency(c.precio_unitario)}</strong>,
      },
      {
        key: 'acciones',
        label: 'Acción',
        align: 'right',
        render: (c) => (
          <Button size="sm" variant="secondary" onClick={() => setPrecioTarget(c)}>
            Cambiar precio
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
          <h1 className={styles.title}>Gestión de Ferias, Anulaciones y Tarifas</h1>
          <p className={styles.subtitle}>
            Controla la máquina de estados de ferias (RN-03), procesa anulaciones/cambios solo en{' '}
            <strong>EN CURSO</strong> (RN-04) y ajusta precios de categorías sin reiniciar.
          </p>
        </div>

        <Button onClick={() => setOpenCreateFeria(true)}>Nueva feria</Button>
      </div>

      <div role="tablist" aria-label="Gestión operativa de caja" className={styles.tabsBar}>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'ferias'}
          className={`${styles.tabBtn} ${activeTab === 'ferias' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('ferias')}
        >
          Ferias y Estados (RN-03)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'ventas'}
          className={`${styles.tabBtn} ${activeTab === 'ventas' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('ventas')}
        >
          Ventas y Anulaciones (RN-04)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'precios'}
          className={`${styles.tabBtn} ${activeTab === 'precios' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('precios')}
        >
          Precios de Categorías
        </button>
      </div>

      {activeTab === 'ferias' && (
        <DataTable
          caption="Listado paginado de ferias"
          columns={feriasColumns}
          items={feriasQuery.data?.items || []}
          meta={feriasQuery.data?.meta}
          isLoading={feriasQuery.isLoading}
          isFetching={feriasQuery.isFetching}
          error={feriasQuery.error}
          onRetry={() => feriasQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="No se encontraron ferias"
          emptyDescription="Crea una nueva feria o limpia los filtros aplicados."
          filters={
            <div className={styles.filtersGroup}>
              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="fer-search-input">
                  Buscar feria o ciudad
                </label>
                <input
                  id="fer-search-input"
                  type="search"
                  className={styles.filterControl}
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Nombre o ciudad..."
                />
              </div>

              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="fer-estado-select">
                  Estado
                </label>
                <select
                  id="fer-estado-select"
                  className={styles.filterControl}
                  value={table.filters.estado}
                  onChange={(e) => table.setFilter('estado', e.target.value)}
                >
                  <option value="">Todos</option>
                  <option value="POSTULADA">Postulada</option>
                  <option value="CONFIRMADA">Confirmada</option>
                  <option value="EN_CURSO">En curso</option>
                  <option value="VENTAS_CERRADAS">Ventas cerradas</option>
                  <option value="LIQUIDADA">Liquidada</option>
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

      {activeTab === 'ventas' && (
        <>
          <section className={styles.selectorCard} aria-label="Feria en curso para anulaciones">
            <div className={styles.filterField} style={{ maxWidth: '520px' }}>
              <label className={styles.filterLabel} htmlFor="ventas-feria-combobox">
                Feria en curso
              </label>
              <AsyncCombobox
                id="ventas-feria-combobox"
                queryKey={['cajera', 'ferias-lookup', 'ventas-en-curso']}
                fetchOptions={async ({ q, signal }) => {
                  const res = await fetchFeriasLookup(
                    { q, estado: 'EN_CURSO', page: 1, page_size: 20 },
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
                onSelect={(feria) => {
                  setSelectedFeriaObj(feria);
                  setSearchParams(
                    (prev) => {
                      const next = new URLSearchParams(prev);
                      if (feria?.id) next.set('feria_id', String(feria.id));
                      else next.delete('feria_id');
                      next.delete('page');
                      return next;
                    },
                    { replace: true },
                  );
                }}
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
                placeholder="Buscar feria EN CURSO..."
                emptyMessage="No hay ferias EN CURSO disponibles."
              />
            </div>

            {selectedFeria && <StatusBadge status={selectedFeria.estado} />}
          </section>

          {selectedFeria && !isSelectedFeriaEnCurso ? (
            <div
              role="alert"
              className={styles.infoBanner}
              style={{ borderLeftColor: 'var(--color-danger)' }}
            >
              La feria <strong>{selectedFeria.nombre}</strong> está en estado{' '}
              <strong>{selectedFeria.estado?.replaceAll('_', ' ')}</strong>. Las anulaciones y
              cambios solo aplican a ferias <strong>EN CURSO</strong> (RN-04). Selecciona una feria
              activa en el buscador superior.
            </div>
          ) : !selectedFeriaId ? (
            <EmptyState
              title="No hay ninguna feria en curso"
              description="Inicia una feria desde 'Ferias y Estados' para consultar sus ventas activas y procesar anulaciones o cambios (RN-04)."
            />
          ) : (
            <DataTable
              caption="Listado paginado de ventas de la feria en curso"
              columns={ventasColumns}
              items={ventasQuery.data?.items || []}
              meta={ventasQuery.data?.meta}
              isLoading={ventasQuery.isLoading}
              isFetching={ventasQuery.isFetching}
              error={ventasQuery.error}
              onRetry={() => ventasQuery.refetch()}
              sort={table.sort}
              order={table.order}
              onSortChange={table.setSort}
              onPageChange={table.setPage}
              onPageSizeChange={table.setPageSize}
              emptyTitle="Sin ventas registradas en esta feria"
              emptyDescription="Las ventas emitidas desde Caja Rápida aparecerán aquí."
              filters={
                <div className={styles.filtersGroup}>
                  <div className={styles.filterField}>
                    <label className={styles.filterLabel} htmlFor="ven-estado-filter">
                      Estado de venta
                    </label>
                    <select
                      id="ven-estado-filter"
                      className={styles.filterControl}
                      value={table.filters.estado}
                      onChange={(e) => table.setFilter('estado', e.target.value)}
                    >
                      <option value="">Todas</option>
                      <option value="ACTIVA">Activa</option>
                      <option value="ANULADA">Anulada</option>
                      <option value="CAMBIADA">Cambiada</option>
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
        </>
      )}

      {activeTab === 'precios' && (
        <DataTable
          caption="Tarifario vigente de las 7 categorías"
          columns={categoriasColumns}
          items={categoriasQuery.data || []}
          isLoading={categoriasQuery.isLoading}
          isFetching={categoriasQuery.isFetching}
          error={categoriasQuery.error}
          onRetry={() => categoriasQuery.refetch()}
          emptyTitle="Sin categorías"
          emptyDescription="No se encontraron categorías de producto."
        />
      )}

      <FeriaFormModal open={openCreateFeria} onClose={() => setOpenCreateFeria(false)} />

      <ConfirmDialog
        open={Boolean(transitionTarget)}
        title={transitionTarget ? `${transitionTarget.label} · ${transitionTarget.feria.nombre}` : ''}
        message={
          transitionTarget
            ? `¿Confirmas pasar esta feria al estado ${transitionTarget.nextEstado.replaceAll('_', ' ')}? Las transiciones de feria son secuenciales (RN-03).`
            : ''
        }
        confirmLabel="Confirmar transición"
        tone="primary"
        loading={transitionMutation.isPending}
        errorMessage={transitionError}
        onCancel={() => {
          setTransitionTarget(null);
          setTransitionError(null);
        }}
        onConfirm={() => {
          if (!transitionTarget) return;
          transitionMutation.mutate({
            id: transitionTarget.feria.id,
            estado: transitionTarget.nextEstado,
          });
        }}
      />

      <AnularVentaModal
        venta={isSelectedFeriaEnCurso ? anularTarget : null}
        onClose={() => setAnularTarget(null)}
      />

      <PrecioCategoriaModal categoria={precioTarget} onClose={() => setPrecioTarget(null)} />
    </div>
  );
}