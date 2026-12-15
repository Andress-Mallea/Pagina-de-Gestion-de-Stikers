import { useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, StatusBadge } from '../../../shared/ui';
import { formatDate, formatDateTime, formatNumber } from '../../../shared/utils/formatters';
import {
  fetchAlertasStock,
  fetchCategorias,
  fetchLotesImpresion,
  fetchPedidosProveedor,
} from '../api/productorApi';
import { LoteImpresionModal } from '../components/LoteImpresionModal';
import { PedidoProveedorModal } from '../components/PedidoProveedorModal';
import styles from '../styles/Productor.module.css';

const VALID_TABS = new Set(['alertas', 'lotes', 'proveedores']);

function extractNumericId(value) {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'string' && /^\d+$/.test(value.trim())) return Number(value.trim());
  return null;
}

function getDisenoInfo(row) {
  const obj = row?.diseno && typeof row.diseno === 'object' ? row.diseno : null;
  const id =
    extractNumericId(row?.diseno_id) ??
    extractNumericId(obj?.id) ??
    extractNumericId(row?.diseno);

  const titulo =
    row?.diseno_titulo ||
    row?.diseno_nombre ||
    obj?.titulo ||
    obj?.nombre ||
    (typeof row?.diseno === 'string' && !/^\d+$/.test(row.diseno.trim()) ? row.diseno : null);

  return { id, titulo };
}

function getCategoriaLabel(row, categoriasById) {
  const obj = row?.categoria && typeof row.categoria === 'object' ? row.categoria : null;
  const id =
    extractNumericId(row?.categoria_id) ??
    extractNumericId(obj?.id) ??
    extractNumericId(row?.categoria);

  const nombre =
    row?.categoria_nombre ||
    obj?.nombre ||
    (typeof row?.categoria === 'string' && !/^\d+$/.test(row.categoria.trim())
      ? row.categoria
      : null) ||
    (id !== null ? categoriasById.get(id) : null);

  if (nombre) return nombre;
  if (id !== null) return `Cat. #${id}`;
  return '—';
}

function getFeriaLabel(row) {
  const obj = row?.feria && typeof row.feria === 'object' ? row.feria : null;
  const id =
    extractNumericId(row?.feria_id) ??
    extractNumericId(obj?.id) ??
    extractNumericId(row?.feria);

  const nombre =
    row?.feria_nombre ||
    obj?.nombre ||
    (typeof row?.feria === 'string' && !/^\d+$/.test(row.feria.trim()) ? row.feria : null);

  if (nombre) return nombre;
  if (id !== null) return `Feria #${id}`;
  return '—';
}

export function ProduccionPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const rawTab = searchParams.get('tab');
  const activeTab = VALID_TABS.has(rawTab) ? rawTab : 'alertas';

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['categoria_id'],
  });

  const [loteTarget, setLoteTarget] = useState(null); // null | {} | alertaRow
  const [openPedidoModal, setOpenPedidoModal] = useState(false);

  function switchTab(nextTab) {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('tab', nextTab);
        next.delete('page');
        next.delete('sort');
        next.delete('order');
        return next;
      },
      { replace: true },
    );
  }

  const categoriasQuery = useQuery({
    queryKey: ['categorias'],
    queryFn: ({ signal }) => fetchCategorias({ signal }),
    staleTime: 5 * 60_000,
  });

  const alertasQuery = useQuery({
    queryKey: ['productor', 'alertas', table.queryParams],
    queryFn: ({ signal }) => fetchAlertasStock(table.queryParams, { signal }),
    enabled: activeTab === 'alertas',
    placeholderData: keepPreviousData,
  });

  const lotesQuery = useQuery({
    queryKey: ['productor', 'lotes', table.queryParams],
    queryFn: ({ signal }) => fetchLotesImpresion(table.queryParams, { signal }),
    enabled: activeTab === 'lotes',
    placeholderData: keepPreviousData,
  });

  const pedidosQuery = useQuery({
    queryKey: ['productor', 'pedidos-proveedor', table.queryParams],
    queryFn: ({ signal }) => fetchPedidosProveedor(table.queryParams, { signal }),
    enabled: activeTab === 'proveedores',
    placeholderData: keepPreviousData,
  });

  const categorias = categoriasQuery.data || [];

  const categoriasById = useMemo(() => {
    const map = new Map();
    categorias.forEach((cat) => {
      if (cat?.id !== undefined && cat?.nombre) {
        map.set(Number(cat.id), cat.nombre);
      }
    });
    return map;
  }, [categorias]);

  const alertasColumns = useMemo(
    () => [
      {
        key: 'titulo',
        label: 'Diseño en déficit',
        sortable: true,
        render: (r) => (
          <div>
            <strong>{r.titulo}</strong>
            <div className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
              #{r.id}
            </div>
          </div>
        ),
      },
      {
        key: 'categoria',
        label: 'Categoría',
        render: (r) => getCategoriaLabel(r, categoriasById),
      },
      {
        key: 'tipo',
        label: 'Clasificación',
        render: (r) => <StatusBadge status={r.tipo || r.clasificacion || 'REGULAR'} />,
      },
      {
        key: 'stock_actual',
        label: 'Stock actual',
        align: 'right',
        sortable: true,
        render: (r) => formatNumber(r.stock_actual),
      },
      {
        key: 'stock_minimo',
        label: 'Mínimo',
        align: 'right',
        render: (r) => formatNumber(r.stock_minimo),
      },
      {
        key: 'deficit',
        label: 'Faltante',
        align: 'right',
        render: (r) => {
          const faltante =
            r.deficit ?? Math.max(0, Number(r.stock_minimo || 0) - Number(r.stock_actual || 0));
          return <span className={styles.deficitValue}>-{formatNumber(faltante)}</span>;
        },
      },
      {
        key: 'acciones',
        label: 'Acción',
        align: 'right',
        render: (r) => (
          <Button size="sm" variant="secondary" onClick={() => setLoteTarget(r)}>
            Imprimir lote
          </Button>
        ),
      },
    ],
    [categoriasById],
  );

  const lotesColumns = useMemo(
    () => [
      {
        key: 'id',
        label: 'Lote',
        sortable: true,
        render: (r) => <span className={styles.mono}>#{r.id}</span>,
      },
      {
        key: 'diseno',
        label: 'Diseño',
        render: (r) => {
          const { id, titulo } = getDisenoInfo(r);
          if (titulo) {
            return (
              <div>
                <strong>{titulo}</strong>
                {id !== null && (
                  <div className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
                    #{id}
                  </div>
                )}
              </div>
            );
          }
          return id !== null ? <span className={styles.mono}>Diseño #{id}</span> : '—';
        },
      },
      {
        key: 'cantidad',
        label: 'Unidades',
        align: 'right',
        sortable: true,
        render: (r) => <strong>+{formatNumber(r.cantidad)}</strong>,
      },
      {
        key: 'creado_en',
        label: 'Registrado',
        sortable: true,
        render: (r) => formatDateTime(r.creado_en || r.fecha),
      },
      {
        key: 'notas',
        label: 'Notas',
        render: (r) => r.notas || r.observaciones || '—',
      },
    ],
    [],
  );

  const pedidosColumns = useMemo(
    () => [
      {
        key: 'id',
        label: 'Pedido',
        sortable: true,
        render: (r) => <span className={styles.mono}>#{r.id}</span>,
      },
      {
        key: 'feria',
        label: 'Feria',
        render: (r) => getFeriaLabel(r),
      },
      {
        key: 'categoria',
        label: 'Categoría',
        render: (r) => getCategoriaLabel(r, categoriasById),
      },
      {
        key: 'cantidad',
        label: 'Cantidad',
        align: 'right',
        sortable: true,
        render: (r) => formatNumber(r.cantidad),
      },
      {
        key: 'proveedor',
        label: 'Proveedor',
        render: (r) => r.proveedor || '—',
      },
      {
        key: 'fecha_pedido',
        label: 'Fecha pedido',
        sortable: true,
        render: (r) => formatDate(r.fecha_pedido || r.creado_en),
      },
    ],
    [categoriasById],
  );

  const categoryFilterBar = (
    <div className={styles.filtersGroup}>
      <div className={styles.filterField}>
        <label className={styles.filterLabel} htmlFor="prod-cat-filter">
          Filtrar por categoría
        </label>
        <select
          id="prod-cat-filter"
          className={styles.filterControl}
          value={table.filters.categoria_id}
          onChange={(e) => table.setFilter('categoria_id', e.target.value)}
        >
          <option value="">Todas las categorías</option>
          {categorias.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.nombre}
            </option>
          ))}
        </select>
      </div>

      {table.hasActiveFilters && (
        <Button variant="secondary" size="sm" onClick={table.resetFilters}>
          Limpiar
        </Button>
      )}
    </div>
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Lotes de Impresión y Proveedores</h1>
          <p className={styles.subtitle}>
            Controla alertas bajo stock mínimo, límites de lotes caseros (RN-07) y plazos de cierre
            con proveedores (RN-02).
          </p>
        </div>

        <div className={styles.actionsRow}>
          <Button variant="secondary" onClick={() => setOpenPedidoModal(true)}>
            Nuevo pedido proveedor
          </Button>
          <Button onClick={() => setLoteTarget({})}>Registrar lote de impresión</Button>
        </div>
      </div>

      <div role="tablist" aria-label="Secciones de producción" className={styles.tabsBar}>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'alertas'}
          className={`${styles.tabBtn} ${activeTab === 'alertas' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('alertas')}
        >
          Alertas de Stock Mínimo (RN-07)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'lotes'}
          className={`${styles.tabBtn} ${activeTab === 'lotes' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('lotes')}
        >
          Lotes de Impresión
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'proveedores'}
          className={`${styles.tabBtn} ${activeTab === 'proveedores' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('proveedores')}
        >
          Pedidos a Proveedores (RN-02)
        </button>
      </div>

      {activeTab === 'alertas' && (
        <DataTable
          caption="Diseños con stock actual por debajo del mínimo"
          columns={alertasColumns}
          items={alertasQuery.data?.items || []}
          meta={alertasQuery.data?.meta}
          isLoading={alertasQuery.isLoading}
          isFetching={alertasQuery.isFetching}
          error={alertasQuery.error}
          onRetry={() => alertasQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          filters={categoryFilterBar}
          emptyTitle="Sin alertas de stock mínimo"
          emptyDescription="Todos los diseños se encuentran al día por encima de su umbral mínimo."
        />
      )}

      {activeTab === 'lotes' && (
        <DataTable
          caption="Historial paginado de lotes de impresión"
          columns={lotesColumns}
          items={lotesQuery.data?.items || []}
          meta={lotesQuery.data?.meta}
          isLoading={lotesQuery.isLoading}
          isFetching={lotesQuery.isFetching}
          error={lotesQuery.error}
          onRetry={() => lotesQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="Aún no hay lotes registrados"
          emptyDescription="Registra tu primer lote de impresión casera respetando los topes de RN-07."
          emptyAction={<Button onClick={() => setLoteTarget({})}>Registrar lote</Button>}
        />
      )}

      {activeTab === 'proveedores' && (
        <DataTable
          caption="Historial paginado de pedidos a proveedores"
          columns={pedidosColumns}
          items={pedidosQuery.data?.items || []}
          meta={pedidosQuery.data?.meta}
          isLoading={pedidosQuery.isLoading}
          isFetching={pedidosQuery.isFetching}
          error={pedidosQuery.error}
          onRetry={() => pedidosQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          filters={categoryFilterBar}
          emptyTitle="No hay pedidos a proveedores"
          emptyDescription="Programa pedidos de pines, llaveros o artes grandes respetando los plazos previos."
          emptyAction={
            <Button onClick={() => setOpenPedidoModal(true)}>Registrar pedido proveedor</Button>
          }
        />
      )}

      <LoteImpresionModal
        open={Boolean(loteTarget)}
        initialDiseno={loteTarget?.id ? loteTarget : null}
        onClose={() => setLoteTarget(null)}
      />

      <PedidoProveedorModal
        open={openPedidoModal}
        categorias={categorias}
        onClose={() => setOpenPedidoModal(false)}
      />
    </div>
  );
}