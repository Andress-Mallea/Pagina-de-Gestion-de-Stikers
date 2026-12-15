import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import {
  AsyncCombobox,
  Button,
  DataTable,
  EmptyState,
  ErrorState,
  StatusBadge,
} from '../../../shared/ui';
import { formatDate, formatNumber } from '../../../shared/utils/formatters';
import {
  fetchConteosFeria,
  fetchFeriasLookup,
  getDisenoInfo,
} from '../api/inventarioApi';
import { CierreConteoModal } from '../components/CierreConteoModal';
import { ConteoInicialModal } from '../components/ConteoInicialModal';
import styles from '../styles/Inventario.module.css';

function formatFeriaLabel(f) {
  if (!f) return '';
  const fecha = f.fecha_inicio ? ` (${formatDate(f.fecha_inicio)})` : '';
  const estado = f.estado ? ` [${f.estado.replaceAll('_', ' ')}]` : '';
  return `${f.nombre}${fecha}${estado}`;
}

export function ConteosFeriaPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFeriaId = searchParams.get('feria_id') || '';

  const [selectedFeriaObj, setSelectedFeriaObj] = useState(null);
  const [openInicialModal, setOpenInicialModal] = useState(false);
  const [cierreTarget, setCierreTarget] = useState(null);

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['solo_abiertos'],
  });

  // Carga las 20 ferias más recientes solo para preseleccionar una inicial o resolver nombre desde URL
  const recentFeriasQuery = useQuery({
    queryKey: ['inventario', 'ferias-recientes'],
    queryFn: ({ signal }) => fetchFeriasLookup({ q: '', page: 1, page_size: 20 }, { signal }),
    staleTime: 60_000,
  });

  const recentFerias = recentFeriasQuery.data?.items || [];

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

  const conteosQuery = useQuery({
    queryKey: ['inventario', 'conteos', selectedFeriaId, table.queryParams],
    queryFn: ({ signal }) => fetchConteosFeria(selectedFeriaId, table.queryParams, { signal }),
    enabled: Boolean(selectedFeriaId),
    placeholderData: keepPreviousData,
  });

  const columns = useMemo(
    () => [
      {
        key: 'id',
        label: 'Conteo',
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
        key: 'cantidad_inicial',
        label: 'Inicial',
        align: 'right',
        sortable: true,
        render: (r) => formatNumber(r.cantidad_inicial ?? r.stock_inicial ?? 0),
      },
      {
        key: 'reimpresiones',
        label: 'Reimp.',
        align: 'right',
        render: (r) => formatNumber(r.reimpresiones ?? r.reimpresiones_intermedias ?? 0),
      },
      {
        key: 'cantidad_final',
        label: 'Final',
        align: 'right',
        sortable: true,
        render: (r) => {
          const finalVal = r.cantidad_final ?? r.stock_final;
          return finalVal === null || finalVal === undefined ? (
            <StatusBadge tone="warning" label="Pendiente" />
          ) : (
            formatNumber(finalVal)
          );
        },
      },
      {
        key: 'vendidas',
        label: 'Vendidas (dif.)',
        align: 'right',
        render: (r) => {
          const finalVal = r.cantidad_final ?? r.stock_final;
          if (finalVal === null || finalVal === undefined) return '—';
          const inicial = Number(r.cantidad_inicial ?? r.stock_inicial ?? 0);
          const reimp = Number(r.reimpresiones ?? r.reimpresiones_intermedias ?? 0);
          const diff =
            r.unidades_vendidas ?? r.diferencia_vendida ?? inicial + reimp - Number(finalVal);
          return <strong>{formatNumber(diff)}</strong>;
        },
      },
      {
        key: 'acciones',
        label: 'Acción',
        align: 'right',
        render: (r) => {
          const cerrado =
            (r.cantidad_final !== null && r.cantidad_final !== undefined) ||
            (r.stock_final !== null && r.stock_final !== undefined);
          return (
            <Button
              size="sm"
              variant={cerrado ? 'secondary' : 'primary'}
              onClick={() => setCierreTarget(r)}
            >
              {cerrado ? 'Actualizar cierre' : 'Cerrar conteo'}
            </Button>
          );
        },
      },
    ],
    [],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Conteos Pre y Post Feria</h1>
          <p className={styles.subtitle}>
            Registra el stock llevado y el sobrante final por diseño para calcular unidades vendidas
            sin sobrantes imposibles (RN-13).
          </p>
        </div>

        <Button disabled={!selectedFeriaId} onClick={() => setOpenInicialModal(true)}>
          Nuevo conteo inicial
        </Button>
      </div>

      <section className={styles.feriaSelectorCard} aria-label="Selección de feria">
        <div className={styles.filterField} style={{ maxWidth: '520px' }}>
          <label className={styles.filterLabel} htmlFor="cnt-feria-combobox">
            Feria
          </label>
          <AsyncCombobox
            id="cnt-feria-combobox"
            queryKey={['inventario', 'ferias-lookup']}
            fetchOptions={async ({ q, signal }) => {
              const res = await fetchFeriasLookup({ q, page: 1, page_size: 20 }, { signal });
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
            placeholder="Buscar feria por nombre o ciudad..."
            emptyMessage="No se encontraron ferias."
          />
        </div>
      </section>

      {recentFeriasQuery.error && !selectedFeriaId ? (
        <ErrorState
          title="No se pudieron cargar las ferias"
          message={recentFeriasQuery.error?.mensaje || recentFeriasQuery.error?.message}
          onRetry={() => recentFeriasQuery.refetch()}
        />
      ) : !selectedFeriaId ? (
        <EmptyState
          title="Selecciona una feria"
          description="Busca y elige una feria en el campo superior para ver o registrar sus conteos."
        />
      ) : (
        <DataTable
          caption="Listado paginado de conteos pre y post feria"
          columns={columns}
          items={conteosQuery.data?.items || []}
          meta={conteosQuery.data?.meta}
          isLoading={conteosQuery.isLoading}
          isFetching={conteosQuery.isFetching}
          error={conteosQuery.error}
          onRetry={() => conteosQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="Esta feria aún no tiene conteos registrados"
          emptyDescription="Registra el conteo inicial antes de abrir el stand para calcular diferencias al cierre."
          emptyAction={
            <Button onClick={() => setOpenInicialModal(true)}>Registrar primer conteo</Button>
          }
        />
      )}

      <ConteoInicialModal
        open={openInicialModal}
        feria={
          selectedFeria ||
          (selectedFeriaId ? { id: selectedFeriaId, nombre: `Feria #${selectedFeriaId}` } : null)
        }
        onClose={() => setOpenInicialModal(false)}
      />

      <CierreConteoModal
        conteo={cierreTarget}
        feriaId={selectedFeriaId}
        onClose={() => setCierreTarget(null)}
      />
    </div>
  );
}