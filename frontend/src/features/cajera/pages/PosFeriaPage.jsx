import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import {
  AsyncCombobox,
  Button,
  EmptyState,
  ErrorState,
  FormAlert,
  FormField,
  LoadingState,
  StatusBadge,
  useToast,
} from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatCurrency, formatDate, formatNumber } from '../../../shared/utils/formatters';
import {
  createVentaPos,
  fetchCategorias,
  fetchFeriaDetalle,
  fetchFeriasLookup,
  fetchStickersCatalogoLookup,
} from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

function formatFeriaLabel(f) {
  if (!f) return '';
  const fecha = f.fecha_inicio ? ` (${formatDate(f.fecha_inicio)})` : '';
  const estado = f.estado ? ` [${f.estado.replaceAll('_', ' ')}]` : '';
  return `${f.nombre}${fecha}${estado}`;
}

function isArteGrandeCategory(cat) {
  const text = `${cat?.nombre || ''} ${cat?.codigo || ''}`.toLowerCase();
  return (
    text.includes('arte') &&
    (text.includes('grande') || text.includes('a4') || text.includes('print'))
  );
}

export function PosFeriaPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFeriaId = searchParams.get('feria_id') || '';

  const [selectedFeriaObj, setSelectedFeriaObj] = useState(null);
  const [cart, setCart] = useState({});
  const [montoRecibido, setMontoRecibido] = useState('');
  const [optimizarPromo, setOptimizarPromo] = useState(true);
  const [selectedStickerRegalo, setSelectedStickerRegalo] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);
  const [lastReceipt, setLastReceipt] = useState(null);

  const categoriasQuery = useQuery({
    queryKey: ['categorias'],
    queryFn: ({ signal }) => fetchCategorias({ signal }),
    staleTime: 5 * 60_000,
  });

  // Filtra en servidor exclusivamente ferias EN_CURSO
  const feriasEnCursoQuery = useQuery({
    queryKey: ['cajera', 'ferias-lookup', 'EN_CURSO'],
    queryFn: ({ signal }) =>
      fetchFeriasLookup({ q: '', estado: 'EN_CURSO', page: 1, page_size: 20 }, { signal }),
    placeholderData: keepPreviousData,
  });

  const feriaDetalleQuery = useQuery({
    queryKey: ['cajera', 'feria-detalle', selectedFeriaId],
    queryFn: ({ signal }) => fetchFeriaDetalle(selectedFeriaId, { signal }),
    enabled: Boolean(selectedFeriaId),
  });

  const feriasEnCurso = feriasEnCursoQuery.data?.items || [];

  useEffect(() => {
    if (!selectedFeriaId && feriasEnCurso.length > 0) {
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
  }, [selectedFeriaId, feriasEnCurso, setSearchParams]);

  const selectedFeria = useMemo(() => {
    if (feriaDetalleQuery.data && String(feriaDetalleQuery.data.id) === String(selectedFeriaId)) {
      return feriaDetalleQuery.data;
    }
    if (selectedFeriaObj && String(selectedFeriaObj.id) === String(selectedFeriaId)) {
      return selectedFeriaObj;
    }
    return feriasEnCurso.find((f) => String(f.id) === String(selectedFeriaId)) || null;
  }, [feriaDetalleQuery.data, selectedFeriaObj, feriasEnCurso, selectedFeriaId]);

  const isFeriaEnCurso = String(selectedFeria?.estado || '').toUpperCase() === 'EN_CURSO';
  const categorias = categoriasQuery.data || [];

  const cartItems = useMemo(() => {
    return Object.entries(cart)
      .filter(([, qty]) => qty > 0)
      .map(([catId, cantidad]) => {
        const cat = categorias.find((c) => String(c.id) === String(catId));
        return {
          categoria_id: Number(catId),
          nombre: cat?.nombre || `Categoría #${catId}`,
          precio_unitario: Number(cat?.precio_unitario ?? 0),
          cantidad,
          isArteGrande: isArteGrandeCategory(cat),
        };
      });
  }, [cart, categorias]);

  const hasArteGrande = useMemo(() => cartItems.some((i) => i.isArteGrande), [cartItems]);

  const subtotalReferencia = useMemo(
    () => cartItems.reduce((acc, item) => acc + item.precio_unitario * item.cantidad, 0),
    [cartItems],
  );

  function handleSelectFeria(feria) {
    setSelectedFeriaObj(feria);
    setLastReceipt(null);
    setServerError(null);
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (feria?.id) next.set('feria_id', String(feria.id));
        else next.delete('feria_id');
        return next;
      },
      { replace: true },
    );
  }

  function updateQuantity(categoriaId, delta) {
    setCart((prev) => {
      const current = prev[categoriaId] || 0;
      const nextQty = Math.max(0, current + delta);
      if (nextQty === 0) {
        const copy = { ...prev };
        delete copy[categoriaId];
        return copy;
      }
      return { ...prev, [categoriaId]: nextQty };
    });
    setServerError(null);
    setFieldErrors({});
  }

  function clearCart() {
    setCart({});
    setMontoRecibido('');
    setSelectedStickerRegalo(null);
    setFieldErrors({});
    setServerError(null);
  }

  const ventaMutation = useMutation({
    mutationFn: (payload) => createVentaPos(selectedFeriaId, payload),
    onSuccess: (receipt) => {
      setLastReceipt(receipt);
      clearCart();
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ventas'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'feria-detalle'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'liquidacion'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      notify(
        `Venta registrada (${receipt?.codigo_comprobante || `#${receipt?.id}`}). Vuelto: ${formatCurrency(receipt?.vuelto ?? 0)}`,
        'success',
      );
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: ['monto_recibido', 'sticker_regalo_id'],
      });
    },
  });

  function handleCheckout(event) {
    event.preventDefault();
    const errors = {};
    if (!selectedFeriaId || !isFeriaEnCurso) {
      setServerError('Selecciona una feria EN CURSO antes de registrar la venta.');
      return;
    }
    if (cartItems.length === 0) {
      setServerError('Agrega al menos un producto al carrito.');
      return;
    }
    const recibido = Number(montoRecibido);
    if (montoRecibido === '' || !Number.isFinite(recibido) || recibido <= 0) {
      errors.monto_recibido = 'Ingresa el monto recibido del cliente en Bs.';
    }
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    ventaMutation.mutate({
      items: cartItems,
      monto_recibido: recibido,
      optimizar_promo: optimizarPromo,
      sticker_regalo_id:
        hasArteGrande && selectedStickerRegalo?.id ? selectedStickerRegalo.id : undefined,
    });
  }

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Caja Rápida</h1>
          <p className={styles.subtitle}>
            Cobra tocando categorías sin elegir diseño. El servidor aplica automáticamente{' '}
            <strong>5 stickers × Bs 15</strong> (excluye paquetes, RN-05) y calcula el vuelto.
          </p>
        </div>
      </div>

      <section className={styles.selectorCard} aria-label="Feria en curso para cobro">
        <div className={styles.filterField} style={{ maxWidth: '520px' }}>
          <label className={styles.filterLabel} htmlFor="pos-feria-combobox">
            Feria en curso
          </label>
          <AsyncCombobox
            id="pos-feria-combobox"
            queryKey={['cajera', 'ferias-lookup', 'pos-en-curso']}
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
            placeholder="Buscar feria EN CURSO..."
            emptyMessage="No hay ferias EN CURSO disponibles."
          />
        </div>

        {selectedFeria && <StatusBadge status={selectedFeria.estado} />}
      </section>

      {selectedFeria && !isFeriaEnCurso && (
        <div
          role="alert"
          className={styles.infoBanner}
          style={{ borderLeftColor: 'var(--color-danger)' }}
        >
          La feria <strong>{selectedFeria.nombre}</strong> está en estado{' '}
          <strong>{selectedFeria.estado?.replaceAll('_', ' ')}</strong>. En{' '}
          <strong>Caja Rápida</strong> solo se puede cobrar sobre ferias{' '}
          <strong>EN CURSO</strong>.
        </div>
      )}

      {lastReceipt && (
        <section className={styles.receiptCard} aria-live="polite">
          <div className={styles.receiptHeader}>
            <div>
              <strong>Último comprobante emitido</strong>{' '}
              <span className={styles.mono}>
                {lastReceipt.codigo_comprobante || `#${lastReceipt.id}`}
              </span>
            </div>
            <Button size="sm" variant="secondary" onClick={() => setLastReceipt(null)}>
              Ocultar
            </Button>
          </div>
          <div className={styles.kpiGrid}>
            <div>
              <span className={styles.kpiLabel}>Subtotal</span>
              <div className={styles.kpiValue}>{formatCurrency(lastReceipt.subtotal)}</div>
            </div>
            <div>
              <span className={styles.kpiLabel}>Descuento promo 5×15</span>
              <div className={styles.kpiValue}>
                {formatCurrency(lastReceipt.descuento_promo ?? 0)}
              </div>
            </div>
            <div>
              <span className={styles.kpiLabel}>Total cobrado</span>
              <div className={styles.kpiValue}>{formatCurrency(lastReceipt.total)}</div>
            </div>
            <div>
              <span className={styles.kpiLabel}>Vuelto a entregar</span>
              <div className={styles.kpiValue}>{formatCurrency(lastReceipt.vuelto ?? 0)}</div>
            </div>
          </div>
        </section>
      )}

      {!selectedFeriaId && !feriasEnCursoQuery.isLoading ? (
        <EmptyState
          title="No hay ninguna feria en curso"
          description="Pasa una feria confirmada a estado EN CURSO desde 'Ferias y Anulaciones' para comenzar a cobrar en Caja Rápida."
        />
      ) : categoriasQuery.isLoading ? (
        <LoadingState label="Cargando categorías de cobro..." />
      ) : categoriasQuery.error ? (
        <ErrorState
          title="No se pudieron cargar las categorías"
          message={categoriasQuery.error?.mensaje || categoriasQuery.error?.message}
          onRetry={() => categoriasQuery.refetch()}
        />
      ) : (
        <div className={styles.posLayout}>
          <section className={styles.panelCard} aria-labelledby="pos-cat-heading">
            <h2 id="pos-cat-heading" className={styles.panelTitle}>
              1. Selecciona productos por categoría
            </h2>
            {categorias.length === 0 ? (
              <EmptyState
                title="Sin categorías configuradas"
                description="No se encontraron categorías de producto en Django."
              />
            ) : (
              <div className={styles.categoryGrid}>
                {categorias.map((cat) => {
                  const qty = cart[cat.id] || 0;
                  return (
                    <button
                      key={cat.id}
                      type="button"
                      disabled={!isFeriaEnCurso || ventaMutation.isPending}
                      className={`${styles.categoryBtn} ${qty > 0 ? styles.categoryBtnActive : ''}`}
                      onClick={() => updateQuantity(cat.id, 1)}
                    >
                      <span className={styles.categoryName}>{cat.nombre}</span>
                      <span className={styles.categoryPriceRow}>
                        <span className={styles.categoryPrice}>
                          {formatCurrency(cat.precio_unitario)}
                        </span>
                        {qty > 0 && <span className={styles.qtyBadge}>×{formatNumber(qty)}</span>}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          <section className={styles.panelCard} aria-labelledby="pos-cart-heading">
            <div className={styles.headerRow} style={{ marginBottom: '12px' }}>
              <h2 id="pos-cart-heading" className={styles.panelTitle} style={{ margin: 0 }}>
                2. Carrito y cobro
              </h2>
              {cartItems.length > 0 && (
                <Button size="sm" variant="ghost" onClick={clearCart}>
                  Vaciar
                </Button>
              )}
            </div>

            <FormAlert message={serverError} />

            {cartItems.length === 0 ? (
              <EmptyState
                title="Carrito vacío"
                description="Toca cualquier categoría a la izquierda (o presiona Enter sobre ella) para sumar unidades."
              />
            ) : (
              <form className={styles.formStack} onSubmit={handleCheckout} noValidate>
                <ul className={styles.cartList}>
                  {cartItems.map((item) => (
                    <li key={item.categoria_id} className={styles.cartItem}>
                      <div>
                        <strong>{item.nombre}</strong>
                        <div style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>
                          {formatCurrency(item.precio_unitario)} c/u
                        </div>
                      </div>
                      <div className={styles.qtyStepper}>
                        <button
                          type="button"
                          className={styles.stepBtn}
                          aria-label={`Restar ${item.nombre}`}
                          onClick={() => updateQuantity(item.categoria_id, -1)}
                        >
                          −
                        </button>
                        <strong style={{ minWidth: '24px', textAlign: 'center' }}>
                          {item.cantidad}
                        </strong>
                        <button
                          type="button"
                          className={styles.stepBtn}
                          aria-label={`Sumar ${item.nombre}`}
                          onClick={() => updateQuantity(item.categoria_id, 1)}
                        >
                          +
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>

                <div className={styles.totalsBox}>
                  <div className={styles.totalRow}>
                    <span>Subtotal de referencia (sin promo):</span>
                    <strong>{formatCurrency(subtotalReferencia)}</strong>
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    El descuento <strong>5 × Bs 15</strong> y el vuelto exacto se calculan en el
                    servidor al confirmar (RN-05).
                  </div>
                </div>

                <label className={styles.checkboxRow} htmlFor="pos-optimizar-promo">
                  <input
                    id="pos-optimizar-promo"
                    type="checkbox"
                    checked={optimizarPromo}
                    onChange={(e) => setOptimizarPromo(e.target.checked)}
                  />
                  <span>
                    <strong>Optimizar promo 5 × Bs 15</strong> (dejar stickers chiquitos como
                    sobrantes para maximizar el ahorro del cliente).
                  </span>
                </label>

                {hasArteGrande && (
                  <FormField
                    id="pos-sticker-regalo"
                    label="Sticker promocional de regalo (RN-06 · Bs 0)"
                    hint="Opcional: al vender un Arte grande puedes descontar atómicamente 1 sticker relacionado."
                    error={fieldErrors.sticker_regalo_id}
                  >
                    {(props) => (
                      <AsyncCombobox
                        {...props}
                        queryKey={['cajera', 'sticker-regalo-lookup']}
                        fetchOptions={async ({ q, signal }) => {
                          const res = await fetchStickersCatalogoLookup(
                            { q, page: 1, page_size: 20 },
                            { signal },
                          );
                          return res.items;
                        }}
                        value={selectedStickerRegalo?.id ? String(selectedStickerRegalo.id) : ''}
                        selectedLabel={
                          selectedStickerRegalo
                            ? `${selectedStickerRegalo.titulo} (#${selectedStickerRegalo.id})`
                            : ''
                        }
                        onSelect={(item) => {
                          setSelectedStickerRegalo(item);
                          setFieldErrors((prev) => ({ ...prev, sticker_regalo_id: undefined }));
                        }}
                        getOptionLabel={(d) => `${d.titulo} (#${d.id})`}
                        placeholder="Buscar sticker de regalo en catálogo..."
                      />
                    )}
                  </FormField>
                )}

                <FormField
                  id="pos-monto-recibido"
                  label="Monto recibido del cliente (Bs)"
                  required
                  error={fieldErrors.monto_recibido}
                >
                  {(props) => (
                    <input
                      {...props}
                      type="number"
                      min="0.5"
                      step="0.5"
                      value={montoRecibido}
                      onChange={(e) => {
                        setMontoRecibido(e.target.value);
                        setFieldErrors((prev) => ({ ...prev, monto_recibido: undefined }));
                        if (serverError) setServerError(null);
                      }}
                      placeholder={`Ej. ${Math.ceil(subtotalReferencia)}`}
                    />
                  )}
                </FormField>

                <Button
                  type="submit"
                  loading={ventaMutation.isPending}
                  disabled={!isFeriaEnCurso || !selectedFeriaId}
                >
                  Cobrar y emitir comprobante
                </Button>
              </form>
            )}
          </section>
        </div>
      )}
    </div>
  );
}