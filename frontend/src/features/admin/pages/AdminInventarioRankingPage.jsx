import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, StatusBadge } from '../../../shared/ui';
import { formatNumber } from '../../../shared/utils/formatters';
import { fetchCategorias, fetchInventarioRanking } from '../api/adminApi';
import styles from '../styles/Admin.module.css';

function getMovementBadge(row) {
  const segment = String(
    row.segmento || row.grupo_movimiento || row.clasificacion_ranking || '',
  ).toUpperCase();

  if (segment.includes('MAS') || segment.includes('ALTO') || segment.includes('TOP')) {
    return <StatusBadge tone="success" label="Más vendido" />;
  }
  if (segment.includes('MEDIO')) {
    return <StatusBadge tone="info" label="Movimiento medio" />;
  }
  if (segment.includes('SIN') || segment.includes('NULO') || segment.includes('CERO')) {
    return <StatusBadge tone="warning" label="Sin movimiento" />;
  }

  const vendidas = Number(row.unidades_vendidas ?? row.total_vendido ?? 0);
  if (vendidas >= 20) return <StatusBadge tone="success" label="Más vendido" />;
  if (vendidas > 0) return <StatusBadge tone="info" label="Movimiento medio" />;
  return <StatusBadge tone="warning" label="Sin movimiento" />;
}

export function AdminInventarioRankingPage() {
  const table = useServerTableParams({
    defaultSort: 'unidades_vendidas',
    defaultOrder: 'desc',
    filterKeys: ['q', 'categoria_id', 'segmento', 'solo_alertas'],
  });

  const [searchInput, setSearchInput] = useState(table.filters.q);
  const debouncedSearch = useDebouncedValue(searchInput, 300);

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

  const rankingQuery = useQuery({
    queryKey: ['admin', 'inventario-ranking', table.queryParams],
    queryFn: ({ signal }) => fetchInventarioRanking(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const categorias = categoriasQuery.data || [];
  const resumen = rankingQuery.data?.resumen;
  const meta = rankingQuery.data?.meta;

  const columns = useMemo(
    () => [
      {
        key: 'titulo',
        label: 'Diseño',
        sortable: true,
        render: (r) => (
          <div>
            <strong>{r.titulo || r.diseno_titulo || `Diseño #${r.id ?? r.diseno_id}`}</strong>
            <div className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
              #{r.id ?? r.diseno_id}
              {r.autor_nombre ? ` · ${r.autor_nombre}` : ''}
            </div>
          </div>
        ),
      },
      {
        key: 'categoria',
        label: 'Categoría',
        render: (r) => r.categoria_nombre || r.categoria?.nombre || '—',
      },
      {
        key: 'stock_actual',
        label: 'Stock / Mín.',
        align: 'right',
        sortable: true,
        render: (r) => {
          const actual = Number(r.stock_actual ?? 0);
          const minimo = Number(r.stock_minimo ?? 0);
          const bajoMin = Boolean(r.en_alerta) || actual < minimo;
          return (
            <span className={bajoMin ? styles.dangerText : undefined}>
              {formatNumber(actual)} / {formatNumber(minimo)}
            </span>
          );
        },
      },
      {
        key: 'unidades_vendidas',
        label: 'Vendidas',
        align: 'right',
        sortable: true,
        render: (r) => (
          <strong>{formatNumber(r.unidades_vendidas ?? r.total_vendido ?? 0)}</strong>
        ),
      },
      {
        key: 'mermas',
        label: 'Mermas',
        align: 'right',
        sortable: true,
        render: (r) => formatNumber(r.total_mermas ?? r.unidades_merma ?? r.mermas ?? 0),
      },
      {
        key: 'movimiento',
        label: 'Ranking (HU-10)',
        render: (r) => getMovementBadge(r),
      },
    ],
    [],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Admin 1 · Inventario y Ranking de Productos</h1>
          <p className={styles.subtitle}>
            Comparativa de stock, mermas, alertas bajo mínimo y rotación de diseños paginada en
            servidor sobre 100 000+ registros (HU-10).
          </p>
        </div>
      </div>

      <section className={styles.kpiGrid} aria-label="Resumen de inventario">
        <div className={styles.kpiCard}>
          <span className={styles.kpiLabel}>Diseños analizados</span>
          <span className={styles.kpiValue}>
            {formatNumber(resumen?.total_disenos ?? meta?.total_items ?? 0)}
          </span>
        </div>
        {resumen?.total_en_alerta !== undefined && (
          <div className={styles.kpiCard}>
            <span className={styles.kpiLabel}>Bajo stock mínimo (RN-07)</span>
            <span className={`${styles.kpiValue} ${styles.dangerText}`}>
              {formatNumber(resumen.total_en_alerta)}
            </span>
          </div>
        )}
        {resumen?.total_vendidas !== undefined && (
          <div className={styles.kpiCard}>
            <span className={styles.kpiLabel}>Unidades vendidas (conteos)</span>
            <span className={styles.kpiValue}>{formatNumber(resumen.total_vendidas)}</span>
          </div>
        )}
        {resumen?.total_mermas !== undefined && (
          <div className={styles.kpiCard}>
            <span className={styles.kpiLabel}>Unidades en merma</span>
            <span className={styles.kpiValue}>{formatNumber(resumen.total_mermas)}</span>
          </div>
        )}
      </section>

      <DataTable
        caption="Comparativa paginada de inventario y ranking de productos"
        columns={columns}
        items={rankingQuery.data?.items || []}
        meta={meta}
        rowKey={(r, idx) => r.id ?? r.diseno_id ?? idx}
        isLoading={rankingQuery.isLoading}
        isFetching={rankingQuery.isFetching}
        error={rankingQuery.error}
        onRetry={() => rankingQuery.refetch()}
        sort={table.sort}
        order={table.order}
        onSortChange={table.setSort}
        onPageChange={table.setPage}
        onPageSizeChange={table.setPageSize}
        emptyTitle="Sin resultados para este filtro"
        emptyDescription="Prueba otro término de búsqueda o limpia los filtros activos."
        emptyAction={
          table.hasActiveFilters ? (
            <Button variant="secondary" onClick={table.resetFilters}>
              Limpiar filtros
            </Button>
          ) : null
        }
        filters={
          <div className={styles.filtersGroup}>
            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="adm-inv-search">
                Buscar diseño
              </label>
              <input
                id="adm-inv-search"
                type="search"
                className={styles.filterControl}
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Título del diseño..."
              />
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="adm-inv-cat">
                Categoría
              </label>
              <select
                id="adm-inv-cat"
                className={styles.filterControl}
                value={table.filters.categoria_id}
                onChange={(e) => table.setFilter('categoria_id', e.target.value)}
              >
                <option value="">Todas</option>
                {categorias.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nombre}
                  </option>
                ))}
              </select>
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="adm-inv-seg">
                Rotación
              </label>
              <select
                id="adm-inv-seg"
                className={styles.filterControl}
                value={table.filters.segmento}
                onChange={(e) => table.setFilter('segmento', e.target.value)}
              >
                <option value="">Todos los grupos</option>
                <option value="MAS_VENDIDOS">Más vendidos</option>
                <option value="MOVIMIENTO_MEDIO">Movimiento medio</option>
                <option value="SIN_MOVIMIENTO">Sin movimiento</option>
              </select>
            </div>

            <label className={styles.checkboxFilter} htmlFor="adm-inv-alerta">
              <input
                id="adm-inv-alerta"
                type="checkbox"
                checked={table.filters.solo_alertas === 'true'}
                onChange={(e) =>
                  table.setFilter('solo_alertas', e.target.checked ? 'true' : '')
                }
              />
              <span>Solo bajo stock mínimo</span>
            </label>

            {table.hasActiveFilters && (
              <Button variant="secondary" size="sm" onClick={table.resetFilters}>
                Limpiar
              </Button>
            )}
          </div>
        }
      />
    </div>
  );
}