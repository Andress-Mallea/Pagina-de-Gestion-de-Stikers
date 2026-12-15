import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, StatusBadge } from '../../../shared/ui';
import {
  formatCurrency,
  formatDate,
  formatNumber,
  formatPercent,
} from '../../../shared/utils/formatters';
import { extractFeriaName, fetchRentabilidadFerias } from '../api/adminApi';
import { RentabilidadDetalleModal } from '../components/RentabilidadDetalleModal';
import styles from '../styles/Admin.module.css';

export function AdminRentabilidadFeriasPage() {
  const table = useServerTableParams({
    defaultSort: 'fecha_inicio',
    defaultOrder: 'desc',
    filterKeys: ['q', 'recomendada_volver', 'estado'],
  });

  const [searchInput, setSearchInput] = useState(table.filters.q);
  const debouncedSearch = useDebouncedValue(searchInput, 300);
  const [detailTarget, setDetailTarget] = useState(null);

  useEffect(() => {
    if (debouncedSearch !== table.filters.q) {
      table.setFilter('q', debouncedSearch);
    }
  }, [debouncedSearch, table.filters.q, table.setFilter]);

  useEffect(() => {
    setSearchInput(table.filters.q);
  }, [table.filters.q]);

  const query = useQuery({
    queryKey: ['admin', 'rentabilidad-ferias', table.queryParams],
    queryFn: ({ signal }) => fetchRentabilidadFerias(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const resumen = query.data?.resumen;
  const meta = query.data?.meta;

  const columns = useMemo(
    () => [
      {
        key: 'nombre',
        label: 'Feria',
        sortable: true,
        render: (r) => (
          <div>
            <strong>{extractFeriaName(r)}</strong>
            <div style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>
              {r.ciudad ? `${r.ciudad} · ` : ''}
              {r.fecha_inicio ? formatDate(r.fecha_inicio) : '—'}
            </div>
          </div>
        ),
      },
      {
        key: 'estado',
        label: 'Estado',
        render: (r) => <StatusBadge status={r.estado || 'LIQUIDADA'} />,
      },
      {
        key: 'total_ventas',
        label: 'Ventas',
        align: 'right',
        sortable: true,
        render: (r) => formatCurrency(r.total_ventas),
      },
      {
        key: 'total_gastos',
        label: 'Gastos',
        align: 'right',
        sortable: true,
        render: (r) => formatCurrency(r.total_gastos),
      },
      {
        key: 'ganancia_neta',
        label: 'Ganancia neta',
        align: 'right',
        sortable: true,
        render: (r) => {
          const neta = Number(r.ganancia_neta ?? 0);
          return (
            <span className={neta < 0 ? styles.dangerText : styles.successText}>
              {formatCurrency(neta)}
            </span>
          );
        },
      },
      {
        key: 'porcentaje_margen',
        label: 'Margen',
        align: 'right',
        sortable: true,
        render: (r) => formatPercent(r.porcentaje_margen),
      },
      {
        key: 'recomendada_volver',
        label: 'Umbral +20% (RN-09)',
        render: (r) => (
          <StatusBadge
            tone={r.recomendada_volver ? 'success' : 'danger'}
            label={r.recomendada_volver ? 'Volver (≥ +20%)' : 'No volver'}
          />
        ),
      },
      {
        key: 'acciones',
        label: 'Detalle',
        align: 'right',
        render: (r) => (
          <Button size="sm" variant="secondary" onClick={() => setDetailTarget(r)}>
            8 rubros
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
          <h1 className={styles.title}>Admin 2 · Rentabilidad de Ferias (+20%)</h1>
          <p className={styles.subtitle}>
            Compara gastos frente a ganancias por feria, desglose por 8 rubros, reparto RN-08 y
            decisión recomendada de retorno según umbral RN-09 (HU-11).
          </p>
        </div>
      </div>

      <section className={styles.kpiGrid} aria-label="Resumen financiero de ferias">
        <div className={styles.kpiCard}>
          <span className={styles.kpiLabel}>Ferias evaluadas</span>
          <span className={styles.kpiValue}>
            {formatNumber(resumen?.total_ferias ?? meta?.total_items ?? 0)}
          </span>
        </div>
        {resumen?.ferias_recomendadas !== undefined && (
          <div className={styles.kpiCard}>
            <span className={styles.kpiLabel}>Recomendadas volver (≥ +20%)</span>
            <span className={`${styles.kpiValue} ${styles.successText}`}>
              {formatNumber(resumen.ferias_recomendadas)}
            </span>
          </div>
        )}
        {resumen?.ganancia_neta_total !== undefined && (
          <div className={styles.kpiCard}>
            <span className={styles.kpiLabel}>Ganancia neta acumulada</span>
            <span className={styles.kpiValue}>{formatCurrency(resumen.ganancia_neta_total)}</span>
          </div>
        )}
        {resumen?.margen_promedio !== undefined && (
          <div className={styles.kpiCard}>
            <span className={styles.kpiLabel}>Margen promedio</span>
            <span className={styles.kpiValue}>{formatPercent(resumen.margen_promedio)}</span>
          </div>
        )}
      </section>

      <DataTable
        caption="Comparativa paginada de rentabilidad por feria"
        columns={columns}
        items={query.data?.items || []}
        meta={meta}
        rowKey={(r, idx) => r.feria_id ?? r.id ?? idx}
        isLoading={query.isLoading}
        isFetching={query.isFetching}
        error={query.error}
        onRetry={() => query.refetch()}
        sort={table.sort}
        order={table.order}
        onSortChange={table.setSort}
        onPageChange={table.setPage}
        onPageSizeChange={table.setPageSize}
        emptyTitle="No se encontraron ferias para analizar"
        emptyDescription="Ajusta los filtros de búsqueda, estado o umbral del +20%."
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
              <label className={styles.filterLabel} htmlFor="adm-rent-search">
                Buscar feria o ciudad
              </label>
              <input
                id="adm-rent-search"
                type="search"
                className={styles.filterControl}
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Nombre o ciudad..."
              />
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="adm-rent-rec">
                Decisión RN-09
              </label>
              <select
                id="adm-rent-rec"
                className={styles.filterControl}
                value={table.filters.recomendada_volver}
                onChange={(e) => table.setFilter('recomendada_volver', e.target.value)}
              >
                <option value="">Todas</option>
                <option value="true">Recomendadas volver (≥ +20%)</option>
                <option value="false">No recomendadas (&lt; +20%)</option>
              </select>
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="adm-rent-estado">
                Estado de feria
              </label>
              <select
                id="adm-rent-estado"
                className={styles.filterControl}
                value={table.filters.estado}
                onChange={(e) => table.setFilter('estado', e.target.value)}
              >
                <option value="">Todos</option>
                <option value="LIQUIDADA">Liquidada</option>
                <option value="VENTAS_CERRADAS">Ventas cerradas</option>
                <option value="EN_CURSO">En curso</option>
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

      <RentabilidadDetalleModal feria={detailTarget} onClose={() => setDetailTarget(null)} />
    </div>
  );
}