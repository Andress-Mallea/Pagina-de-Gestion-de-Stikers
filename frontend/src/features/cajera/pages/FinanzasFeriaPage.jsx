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
  LoadingState,
  StatusBadge,
} from '../../../shared/ui';
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatPercent,
} from '../../../shared/utils/formatters';
import {
  fetchFeriaDetalle,
  fetchFeriasLookup,
  fetchGastosFeria,
  fetchLiquidacionFeria,
  fetchTiposGasto,
  getTipoGastoLabel,
  getGastoFecha,
} from '../api/cajeraApi';
import { CierreCajaModal } from '../components/CierreCajaModal';
import { GastoFormModal } from '../components/GastoFormModal';
import { LiquidarFeriaModal } from '../components/LiquidarFeriaModal';
import styles from '../styles/Cajera.module.css';

function formatFeriaLabel(f) {
  if (!f) return '';
  const fecha = f.fecha_inicio ? ` (${formatDate(f.fecha_inicio)})` : '';
  const estado = f.estado ? ` [${f.estado.replaceAll('_', ' ')}]` : '';
  return `${f.nombre}${fecha}${estado}`;
}

export function FinanzasFeriaPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFeriaId = searchParams.get('feria_id') || '';

  const [selectedFeriaObj, setSelectedFeriaObj] = useState(null);
  const [openGastoModal, setOpenGastoModal] = useState(false);
  const [openLiquidarModal, setOpenLiquidarModal] = useState(false);
  const [openCierreModal, setOpenCierreModal] = useState(false);

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['tipo_gasto_id'],
  });

  // Solo ferias en estado VENTAS_CERRADAS son seleccionables para gastos/cierre/liquidación
  const feriasCerradasQuery = useQuery({
    queryKey: ['cajera', 'ferias-lookup', 'VENTAS_CERRADAS'],
    queryFn: ({ signal }) =>
      fetchFeriasLookup({ q: '', estado: 'VENTAS_CERRADAS', page: 1, page_size: 20 }, { signal }),
    staleTime: 60_000,
  });

  const feriaDetalleQuery = useQuery({
    queryKey: ['cajera', 'feria-detalle', selectedFeriaId],
    queryFn: ({ signal }) => fetchFeriaDetalle(selectedFeriaId, { signal }),
    enabled: Boolean(selectedFeriaId),
  });

  const tiposGastoQuery = useQuery({
    queryKey: ['cajera', 'tipos-gasto'],
    queryFn: ({ signal }) => fetchTiposGasto({ signal }),
    staleTime: 10 * 60_000,
  });

  const feriasCerradas = feriasCerradasQuery.data?.items || [];

  useEffect(() => {
    if (!selectedFeriaId && feriasCerradas.length > 0) {
      setSelectedFeriaObj(feriasCerradas[0]);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('feria_id', String(feriasCerradas[0].id));
          return next;
        },
        { replace: true },
      );
    }
  }, [selectedFeriaId, feriasCerradas, setSearchParams]);

  const selectedFeria = useMemo(() => {
    if (feriaDetalleQuery.data && String(feriaDetalleQuery.data.id) === String(selectedFeriaId)) {
      return feriaDetalleQuery.data;
    }
    if (selectedFeriaObj && String(selectedFeriaObj.id) === String(selectedFeriaId)) {
      return selectedFeriaObj;
    }
    return feriasCerradas.find((f) => String(f.id) === String(selectedFeriaId)) || null;
  }, [feriaDetalleQuery.data, selectedFeriaObj, feriasCerradas, selectedFeriaId]);

  const gastosQuery = useQuery({
    queryKey: ['cajera', 'gastos', selectedFeriaId, table.queryParams],
    queryFn: ({ signal }) => fetchGastosFeria(selectedFeriaId, table.queryParams, { signal }),
    enabled: Boolean(selectedFeriaId),
    placeholderData: keepPreviousData,
  });

  const liquidacionQuery = useQuery({
    queryKey: ['cajera', 'liquidacion', selectedFeriaId],
    queryFn: ({ signal }) => fetchLiquidacionFeria(selectedFeriaId, { signal }),
    enabled: Boolean(selectedFeriaId),
  });

  const tiposGasto = tiposGastoQuery.data || [];
  const tiposById = useMemo(() => {
    const map = new Map();
    tiposGasto.forEach((t) => {
      if (t?.id !== undefined && t?.nombre) map.set(Number(t.id), t.nombre);
    });
    return map;
  }, [tiposGasto]);

  const liquidacion = liquidacionQuery.data;
  const estadoActual = String(selectedFeria?.estado || '').toUpperCase();
  const isVentasCerradas = estadoActual === 'VENTAS_CERRADAS';
  const isLiquidada = estadoActual === 'LIQUIDADA' || Boolean(liquidacion);

  // Totales agregados desde Flask (GET /api/ferias/{id}) sin sumar filas en el cliente
  const totalVentasPos =
    selectedFeria?.total_ventas_activas ?? selectedFeria?.total_ventas_pos ?? null;
  const ultimoCierreMonto =
    selectedFeria?.ultimo_cierre_caja?.efectivo_contado ??
    selectedFeria?.efectivo_contado_cierre ??
    null;
  const hasCierreDeclarado = ultimoCierreMonto !== null && ultimoCierreMonto !== undefined;

  function handleSelectFeria(feria) {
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
  }

  const gastosColumns = useMemo(
    () => [
      {
        key: 'id',
        label: 'Gasto',
        sortable: true,
        render: (r) => <span className={styles.mono}>#{r.id}</span>,
      },
      {
        key: 'tipo_gasto',
        label: 'Rubro',
        render: (r) => <strong>{getTipoGastoLabel(r, tiposById)}</strong>,
      },
      {
        key: 'descripcion',
        label: 'Detalle',
        render: (r) => r.descripcion || '—',
      },
      {
        key: 'fecha',
        label: 'Fecha',
        sortable: true,
        render: (r) => {
          const rawDate = getGastoFecha(r);
          if (!rawDate) return '—';
          // Si el backend devuelve solo fecha (YYYY-MM-DD), formatea sin hora para evitar desfase UTC
          if (typeof rawDate === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(rawDate.trim())) {
            return formatDate(rawDate);
          }
          return formatDateTime(rawDate);
        },
      },
      {
        key: 'monto',
        label: 'Monto',
        align: 'right',
        sortable: true,
        render: (r) => <strong>{formatCurrency(r.monto)}</strong>,
      },
    ],
    [tiposById],
  );

  const feriaTarget =
    selectedFeria ||
    (selectedFeriaId ? { id: selectedFeriaId, nombre: `Feria #${selectedFeriaId}` } : null);

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Gastos, Cierre de Caja y Liquidación</h1>
          <p className={styles.subtitle}>
            Flujo de cierre sobre ferias con <strong>VENTAS CERRADAS</strong>: 1) registra los 8
            rubros de gasto, 2) declara tu cierre de caja y 3) liquida la feria (RN-08 y RN-09).
          </p>
        </div>

        <div className={styles.actionsRow}>
          <Button
            variant="secondary"
            disabled={!selectedFeriaId || !isVentasCerradas || isLiquidada}
            onClick={() => setOpenGastoModal(true)}
          >
            Registrar gasto
          </Button>
          <Button
            variant="secondary"
            disabled={!selectedFeriaId || !isVentasCerradas || isLiquidada}
            onClick={() => setOpenCierreModal(true)}
          >
            Declarar cierre de caja
          </Button>
          <Button
            disabled={!selectedFeriaId || !isVentasCerradas || isLiquidada || !hasCierreDeclarado}
            title={
              !hasCierreDeclarado && isVentasCerradas
                ? 'Primero declara el cierre de caja para usar ese monto en la liquidación.'
                : undefined
            }
            onClick={() => setOpenLiquidarModal(true)}
          >
            Liquidar feria
          </Button>
        </div>
      </div>

      <section className={styles.selectorCard} aria-label="Selección de feria con ventas cerradas">
        <div className={styles.filterField} style={{ maxWidth: '520px' }}>
          <label className={styles.filterLabel} htmlFor="fin-feria-combobox">
            Feria con ventas cerradas
          </label>
          <AsyncCombobox
            id="fin-feria-combobox"
            queryKey={['cajera', 'ferias-lookup', 'finanzas-ventas-cerradas']}
            fetchOptions={async ({ q, signal }) => {
              const res = await fetchFeriasLookup(
                { q, estado: 'VENTAS_CERRADAS', page: 1, page_size: 20 },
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
            placeholder="Buscar feria en estado VENTAS CERRADAS..."
            emptyMessage="No hay ferias en estado VENTAS CERRADAS."
          />
        </div>

        {selectedFeria && <StatusBadge status={selectedFeria.estado} />}
      </section>

      {selectedFeria && !isVentasCerradas && !isLiquidada && (
        <div
          role="alert"
          className={styles.infoBanner}
          style={{ borderLeftColor: 'var(--color-danger)' }}
        >
          Esta feria está en estado <strong>{estadoActual.replaceAll('_', ' ')}</strong>. Para
          registrar gastos de cierre, declarar caja y liquidar, selecciona una feria en estado{' '}
          <strong>VENTAS CERRADAS</strong>.
        </div>
      )}

      {!selectedFeriaId ? (
        <EmptyState
          title="No hay ferias en estado VENTAS CERRADAS"
          description="Cierra las ventas de una feria desde 'Ferias y Anulaciones' para habilitar su registro de gastos, cierre de caja y liquidación."
        />
      ) : (
        <>
          <section className={styles.panelCard} aria-labelledby="liq-summary-heading">
            <div className={styles.headerRow} style={{ marginBottom: '12px' }}>
              <h2 id="liq-summary-heading" className={styles.panelTitle} style={{ margin: 0 }}>
                Resumen de caja y liquidación (RN-08 y RN-09)
              </h2>
              {liquidacion && (
                <StatusBadge
                  tone={liquidacion.recomendada_volver ? 'success' : 'danger'}
                  label={
                    liquidacion.recomendada_volver
                      ? 'Recomendada volver (≥ +20%)'
                      : 'No recomendada (< +20%)'
                  }
                />
              )}
            </div>

            {!liquidacion && (totalVentasPos !== null || hasCierreDeclarado) && (
              <div className={styles.kpiGrid} style={{ marginBottom: '12px' }}>
                {totalVentasPos !== null && (
                  <div className={styles.kpiCard}>
                    <span className={styles.kpiLabel}>Total registrado en Caja Rápida</span>
                    <span className={styles.kpiValue}>{formatCurrency(totalVentasPos)}</span>
                  </div>
                )}
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Cierre de caja declarado (base liquidación)</span>
                  <span className={styles.kpiValue}>
                    {hasCierreDeclarado ? formatCurrency(ultimoCierreMonto) : 'Pendiente'}
                  </span>
                </div>
              </div>
            )}

            {liquidacionQuery.isLoading ? (
              <LoadingState label="Consultando liquidación de la feria..." />
            ) : liquidacionQuery.error ? (
              <ErrorState
                title="No se pudo consultar la liquidación"
                message={liquidacionQuery.error?.mensaje || liquidacionQuery.error?.message}
                onRetry={() => liquidacionQuery.refetch()}
              />
            ) : !liquidacion ? (
              <div className={styles.infoBanner}>
                {hasCierreDeclarado
                  ? `Cierre de caja declarado (${formatCurrency(ultimoCierreMonto)}). Verifica tus gastos y pulsa 'Liquidar feria' para calcular el reparto y el margen.`
                  : 'Paso siguiente: registra tus gastos y pulsa "Declarar cierre de caja" (se prellenará con el total de Caja Rápida) para habilitar la liquidación.'}
              </div>
            ) : (
              <div className={styles.kpiGrid}>
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Base liquidada (Cierre de caja)</span>
                  <span className={styles.kpiValue}>{formatCurrency(liquidacion.total_ventas)}</span>
                </div>
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Total gastos</span>
                  <span className={styles.kpiValue}>{formatCurrency(liquidacion.total_gastos)}</span>
                </div>
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Ganancia neta</span>
                  <span className={styles.kpiValue}>{formatCurrency(liquidacion.ganancia_neta)}</span>
                </div>
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Margen sobre gastos (RN-09)</span>
                  <span className={styles.kpiValue}>
                    {formatPercent(liquidacion.porcentaje_margen)}
                  </span>
                </div>
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Asignación por hermano (RN-08)</span>
                  <span className={styles.kpiValue}>
                    {formatCurrency(liquidacion.asignacion_por_hermano)}
                  </span>
                </div>
                <div className={styles.kpiCard}>
                  <span className={styles.kpiLabel}>Fondo común</span>
                  <span className={styles.kpiValue}>{formatCurrency(liquidacion.fondo_comun)}</span>
                </div>
              </div>
            )}
          </section>

          <DataTable
            caption="Listado paginado de gastos de la feria"
            columns={gastosColumns}
            items={gastosQuery.data?.items || []}
            meta={gastosQuery.data?.meta}
            isLoading={gastosQuery.isLoading}
            isFetching={gastosQuery.isFetching}
            error={gastosQuery.error}
            onRetry={() => gastosQuery.refetch()}
            sort={table.sort}
            order={table.order}
            onSortChange={table.setSort}
            onPageChange={table.setPage}
            onPageSizeChange={table.setPageSize}
            emptyTitle="No hay gastos registrados en esta feria"
            emptyDescription="Registra stand, pasajes, comida, materiales o impresiones antes de liquidar."
            emptyAction={
              isVentasCerradas && !isLiquidada ? (
                <Button onClick={() => setOpenGastoModal(true)}>Registrar primer gasto</Button>
              ) : null
            }
            filters={
              <div className={styles.filtersGroup}>
                <div className={styles.filterField}>
                  <label className={styles.filterLabel} htmlFor="gas-rubro-filter">
                    Filtrar por rubro
                  </label>
                  <select
                    id="gas-rubro-filter"
                    className={styles.filterControl}
                    value={table.filters.tipo_gasto_id}
                    onChange={(e) => table.setFilter('tipo_gasto_id', e.target.value)}
                  >
                    <option value="">Todos los rubros</option>
                    {tiposGasto.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.nombre}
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
            }
          />
        </>
      )}

      <GastoFormModal
        open={openGastoModal}
        feria={feriaTarget}
        tiposGasto={tiposGasto}
        onClose={() => setOpenGastoModal(false)}
      />

      <CierreCajaModal
        open={openCierreModal}
        feria={feriaTarget}
        totalVentasPos={totalVentasPos}
        onClose={() => setOpenCierreModal(false)}
      />

      <LiquidarFeriaModal
        open={openLiquidarModal}
        feria={feriaTarget}
        cierreCajaMonto={ultimoCierreMonto}
        onClose={() => setOpenLiquidarModal(false)}
      />
    </div>
  );
}