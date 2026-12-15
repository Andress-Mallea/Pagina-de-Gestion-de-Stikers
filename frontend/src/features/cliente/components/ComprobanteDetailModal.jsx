import { useQuery } from '@tanstack/react-query';
import { Button, ErrorState, LoadingState, Modal, StatusBadge } from '../../../shared/ui';
import { formatCurrency, formatDateTime } from '../../../shared/utils/formatters';
import { fetchMiComprobanteDetalle } from '../api/clienteApi';
import styles from '../styles/Cliente.module.css';

export function ComprobanteDetailModal({ comprobanteId, onClose }) {
  const open = Boolean(comprobanteId);

  const query = useQuery({
    queryKey: ['cliente', 'comprobante', comprobanteId],
    queryFn: ({ signal }) => fetchMiComprobanteDetalle(comprobanteId, { signal }),
    enabled: open,
  });

  const data = query.data;
  const items = Array.isArray(data?.items) ? data.items : [];

  return (
    <Modal
      open={open}
      title={
        data?.codigo_comprobante
          ? `Comprobante ${data.codigo_comprobante}`
          : 'Detalle del comprobante'
      }
      size="lg"
      onClose={onClose}
      footer={
        <Button variant="secondary" onClick={onClose}>
          Cerrar
        </Button>
      }
    >
      {query.isLoading ? (
        <LoadingState label="Cargando detalle del comprobante..." />
      ) : query.error ? (
        <ErrorState
          title="No se pudo cargar el comprobante"
          message={query.error?.mensaje || query.error?.message}
          onRetry={() => query.refetch()}
        />
      ) : data ? (
        <>
          <div className={styles.detailGrid}>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Código único</span>
              <span className={`${styles.detailValue} ${styles.mono}`}>
                {data.codigo_comprobante || `#${data.id}`}
              </span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Fecha</span>
              <span className={styles.detailValue}>
                {formatDateTime(data.creado_en || data.fecha)}
              </span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Feria</span>
              <span className={styles.detailValue}>
                {data.feria_nombre || `Feria #${data.feria_id ?? '—'}`}
              </span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Estado y cambios (RN-04)</span>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '4px' }}>
                <StatusBadge status={data.estado || 'ACTIVA'} />
                <StatusBadge
                  tone={data.puede_devolver ? 'success' : 'neutral'}
                  label={
                    data.puede_devolver
                      ? 'Apto para cambio (feria en curso)'
                      : 'Ventana de cambio cerrada'
                  }
                />
              </div>
            </div>
          </div>

          {items.length > 0 && (
            <div style={{ overflowX: 'auto', marginBottom: '16px' }}>
              <table className={styles.itemsTable}>
                <thead>
                  <tr>
                    <th>Categoría / Producto</th>
                    <th>Cant.</th>
                    <th>Precio unit.</th>
                    <th>Subtotal</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item, idx) => (
                    <tr key={item.id ?? idx}>
                      <td>{item.categoria_nombre || item.categoria || `Cat. #${item.categoria_id}`}</td>
                      <td>{item.cantidad}</td>
                      <td>{formatCurrency(item.precio_unitario)}</td>
                      <td>{formatCurrency(item.subtotal ?? item.cantidad * item.precio_unitario)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className={styles.detailGrid}>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Subtotal</span>
              <span className={styles.detailValue}>{formatCurrency(data.subtotal)}</span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Descuento promo (5 × Bs 15)</span>
              <span className={styles.detailValue}>{formatCurrency(data.descuento_promo ?? 0)}</span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Total pagado</span>
              <span className={styles.detailValue}>{formatCurrency(data.total)}</span>
            </div>
            {data.vuelto !== undefined && (
              <div className={styles.detailItem}>
                <span className={styles.detailLabel}>Vuelto entregado</span>
                <span className={styles.detailValue}>{formatCurrency(data.vuelto)}</span>
              </div>
            )}
          </div>
        </>
      ) : null}
    </Modal>
  );
}