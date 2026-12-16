import { useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, StatusBadge } from '../../../shared/ui';
import { formatCurrency, formatDateTime, formatNumber, formatPercent } from '../../../shared/utils/formatters';
import {
  fetchCategorias,
  fetchMermas,
  getCategoriaLabel,
  getDisenoInfo,
} from '../api/inventarioApi';
import { MermaFormModal } from '../components/MermaFormModal';
import styles from '../styles/Inventario.module.css';

const RESOLUCION_META = {
  PERDIDA: { label: 'Pérdida', tone: 'danger' },
  PRECIO_BS1: { label: 'Precio Bs 1', tone: 'info' },
  DESCUENTO: { label: 'Descuento', tone: 'warning' },
  BAJA_VENDIDO: { label: 'Baja vendido', tone: 'neutral' },
};

export function MermasStockPage() {
  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['tipo_resolucion'],
  });

  const [openMermaModal, setOpenMermaModal] = useState(false);

  const categoriasQuery = useQuery({
    queryKey: ['categorias'],
    queryFn: ({ signal }) => fetchCategorias({ signal }),
    staleTime: 5 * 60_000,
  });

  const mermasQuery = useQuery({
    queryKey: ['inventario', 'mermas', table.queryParams],
    queryFn: ({ signal }) => fetchMermas(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const categorias = categoriasQuery.data || [];
  const categoriasById = useMemo(() => {
    const map = new Map();
    categorias.forEach((c) => {
      if (c?.id !== undefined && c?.nombre) map.set(Number(c.id), c.nombre);
    });
    return map;
  }, [categorias]);

  const mermasColumns = useMemo(
    () => [
      {
        key: 'id',
        label: 'Merma',
        sortable: true,
        render: (r) => <span className={styles.mono}>#{r.id}</span>,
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
        key: 'categoria',
        label: 'Categoría',
        render: (r) => getCategoriaLabel(r, categoriasById),
      },
      {
        key: 'cantidad',
        label: 'Cant.',
        align: 'right',
        sortable: true,
        render: (r) => formatNumber(r.cantidad),
      },
      {
        key: 'tipo_resolucion',
        label: 'Resolución',
        render: (r) => {
          const code = String(r.tipo_resolucion || 'PERDIDA').toUpperCase();
          const meta = RESOLUCION_META[code];
          return meta ? (
            <StatusBadge tone={meta.tone} label={meta.label} />
          ) : (
            <StatusBadge status={code} />
          );
        },
      },
      {
        key: 'precio_o_desc',
        label: 'Liquidación / Desc.',
        align: 'right',
        render: (r) => {
          if (r.precio_liquidacion !== null && r.precio_liquidacion !== undefined) {
            return formatCurrency(r.precio_liquidacion);
          }
          if (r.descuento_porcentaje !== null && r.descuento_porcentaje !== undefined) {
            return formatPercent(r.descuento_porcentaje);
          }
          return '—';
        },
      },
      {
        key: 'creado_en',
        label: 'Fecha',
        sortable: true,
        render: (r) => formatDateTime(r.creado_en || r.fecha),
      },
    ],
    [categoriasById],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Registro de Mermas</h1>
          <p className={styles.subtitle}>
            Registra productos defectuosos o dañados aplicando las reglas de precio y pérdida por
            categoría (RN-11).
          </p>
        </div>

        <Button onClick={() => setOpenMermaModal(true)}>Registrar merma</Button>
      </div>

      <section className={styles.rulesGrid} aria-label="Resumen de reglas de mermas RN-11">
        <div className={styles.ruleCard}>
          <span className={styles.ruleCardTitle}>Stickers defectuosos</span>
          <span className={styles.ruleCardText}>
            Resolución <strong>Precio Bs 1</strong> si es vendible; si no, se registra como{' '}
            <code>PERDIDA</code> o <code>BAJA_VENDIDO</code>.
          </span>
        </div>
        <div className={styles.ruleCard}>
          <span className={styles.ruleCardTitle}>Pines y llaveros</span>
          <span className={styles.ruleCardText}>
            Resolución <strong>Descuento</strong> con un máximo permitido de hasta{' '}
            <strong>80%</strong>.
          </span>
        </div>
        <div className={styles.ruleCard}>
          <span className={styles.ruleCardTitle}>Artes y prints dañados</span>
          <span className={styles.ruleCardText}>
            <strong>Prohibido vender con descuento</strong>; solo admite resolución{' '}
            <code>PERDIDA</code>.
          </span>
        </div>
      </section>

      <DataTable
        caption="Historial paginado de mermas registradas"
        columns={mermasColumns}
        items={mermasQuery.data?.items || []}
        meta={mermasQuery.data?.meta}
        isLoading={mermasQuery.isLoading}
        isFetching={mermasQuery.isFetching}
        error={mermasQuery.error}
        onRetry={() => mermasQuery.refetch()}
        sort={table.sort}
        order={table.order}
        onSortChange={table.setSort}
        onPageChange={table.setPage}
        onPageSizeChange={table.setPageSize}
        emptyTitle="No hay mermas con los filtros actuales"
        emptyDescription="Registra defectos de impresión o transporte para mantener el inventario real."
        emptyAction={<Button onClick={() => setOpenMermaModal(true)}>Registrar merma</Button>}
        filters={
          <div className={styles.filtersGroup}>
            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="mer-filter-res">
                Resolución
              </label>
              <select
                id="mer-filter-res"
                className={styles.filterControl}
                value={table.filters.tipo_resolucion}
                onChange={(e) => table.setFilter('tipo_resolucion', e.target.value)}
              >
                <option value="">Todas</option>
                <option value="PERDIDA">Pérdida</option>
                <option value="PRECIO_BS1">Precio Bs 1</option>
                <option value="DESCUENTO">Descuento</option>
                <option value="BAJA_VENDIDO">Baja vendido</option>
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

      <MermaFormModal
        open={openMermaModal}
        categoriasById={categoriasById}
        onClose={() => setOpenMermaModal(false)}
      />
    </div>
  );
}