import { Button, Modal, StatusBadge } from '../../../shared/ui';
import { formatCurrency, formatDate, formatPercent } from '../../../shared/utils/formatters';
import { extractFeriaName } from '../api/adminApi';
import styles from '../styles/Admin.module.css';

function normalizeRubros(feria) {
  const raw =
    feria?.gastos_por_rubro ||
    feria?.desglose_gastos ||
    feria?.rubros ||
    feria?.gastos_rubros ||
    null;

  if (Array.isArray(raw)) {
    return raw.map((item, idx) => ({
      key: item.id ?? item.rubro ?? item.nombre ?? idx,
      nombre: item.nombre || item.rubro || item.tipo_gasto || `Rubro #${idx + 1}`,
      monto: Number(item.total ?? item.monto ?? 0),
    }));
  }

  if (raw && typeof raw === 'object') {
    return Object.entries(raw).map(([nombre, monto]) => ({
      key: nombre,
      nombre,
      monto: Number(monto ?? 0),
    }));
  }

  return [];
}

export function RentabilidadDetalleModal({ feria, onClose }) {
  const open = Boolean(feria);
  const rubros = normalizeRubros(feria);

  const recomendada =
    feria?.recomendada_volver !== undefined ? Boolean(feria.recomendada_volver) : null;

  return (
    <Modal
      open={open}
      title={feria ? `Detalle financiero · ${extractFeriaName(feria)}` : 'Detalle de feria'}
      size="lg"
      onClose={onClose}
      footer={
        <Button variant="secondary" onClick={onClose}>
          Cerrar
        </Button>
      }
    >
      {feria && (
        <>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '14px' }}>
            {feria.estado && <StatusBadge status={feria.estado} />}
            {recomendada !== null && (
              <StatusBadge
                tone={recomendada ? 'success' : 'danger'}
                label={
                  recomendada
                    ? 'Recomendada volver (margen > +20% · RN-09)'
                    : 'No recomendada (< +20% · RN-09)'
                }
              />
            )}
            {feria.ciudad && (
              <span style={{ color: 'var(--color-text-muted)', fontSize: '0.88rem' }}>
                {feria.ciudad}
                {feria.fecha_inicio ? ` · ${formatDate(feria.fecha_inicio)}` : ''}
              </span>
            )}
          </div>

          <div className={styles.detailGrid}>
            <div className={styles.detailBox}>
              <span className={styles.kpiLabel}>Total ventas</span>
              <div className={styles.kpiValue}>{formatCurrency(feria.total_ventas)}</div>
            </div>
            <div className={styles.detailBox}>
              <span className={styles.kpiLabel}>Total gastos</span>
              <div className={styles.kpiValue}>{formatCurrency(feria.total_gastos)}</div>
            </div>
            <div className={styles.detailBox}>
              <span className={styles.kpiLabel}>Ganancia neta (RN-08)</span>
              <div className={styles.kpiValue}>{formatCurrency(feria.ganancia_neta)}</div>
            </div>
            <div className={styles.detailBox}>
              <span className={styles.kpiLabel}>Margen sobre gastos (RN-09)</span>
              <div className={styles.kpiValue}>{formatPercent(feria.porcentaje_margen)}</div>
            </div>
            {feria.asignacion_por_hermano !== undefined && (
              <div className={styles.detailBox}>
                <span className={styles.kpiLabel}>Asignación por hermano (RN-08)</span>
                <div className={styles.kpiValue}>
                  {formatCurrency(feria.asignacion_por_hermano)}
                </div>
              </div>
            )}
            {feria.fondo_comun !== undefined && (
              <div className={styles.detailBox}>
                <span className={styles.kpiLabel}>Fondo común</span>
                <div className={styles.kpiValue}>{formatCurrency(feria.fondo_comun)}</div>
              </div>
            )}
          </div>

          <h3 style={{ margin: '0 0 10px', fontSize: '0.98rem' }}>
            Desglose de gastos por rubro
          </h3>
          {rubros.length === 0 ? (
            <p style={{ margin: 0, color: 'var(--color-text-muted)', fontSize: '0.9rem' }}>
              No hay rubros de gasto desglosados para esta feria.
            </p>
          ) : (
            <div style={{ overflowX: 'auto' }}>
              <table className={styles.rubrosTable}>
                <thead>
                  <tr>
                    <th>Rubro de gasto</th>
                    <th style={{ textAlign: 'right' }}>Monto</th>
                  </tr>
                </thead>
                <tbody>
                  {rubros.map((r) => (
                    <tr key={r.key}>
                      <td>{r.nombre}</td>
                      <td style={{ textAlign: 'right', fontWeight: 700 }}>
                        {formatCurrency(r.monto)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </Modal>
  );
}