import styles from './StatusBadge.module.css';

const STATUS_TONE_MAP = {
  // Estados de feria (RN-03)
  POSTULADA: 'neutral',
  CONFIRMADA: 'info',
  EN_CURSO: 'success',
  VENTAS_CERRADAS: 'warning',
  LIQUIDADA: 'neutral',

  // Ventas (RN-04)
  ACTIVA: 'success',
  ANULADA: 'danger',
  CAMBIADA: 'warning',

  // Reservas y encargos (RN-10, RN-12)
  PAGADA: 'success',
  SIN_PAGAR: 'warning',
  EXPIRADA: 'neutral',
  ENTREGADA: 'info',
  ENTREGADO: 'info',
  PENDIENTE: 'warning',
  ACEPTADO: 'info',
  RECHAZADO: 'danger',
  CANCELADA: 'danger',
  CANCELADO: 'danger',

  // Mermas / alertas / usuarios
  PERDIDA: 'danger',
  VENDIBLE: 'warning',
  FAVORITO: 'info',
  REGULAR: 'neutral',
};

export function getStatusTone(status) {
  if (!status) return 'neutral';
  return STATUS_TONE_MAP[String(status).toUpperCase()] || 'neutral';
}

export function StatusBadge({ label, status, tone }) {
  const resolvedTone = tone || getStatusTone(status || label);
  const text = label || String(status || '').replaceAll('_', ' ');

  return <span className={`${styles.badge} ${styles[resolvedTone] || styles.neutral}`}>{text}</span>;
}