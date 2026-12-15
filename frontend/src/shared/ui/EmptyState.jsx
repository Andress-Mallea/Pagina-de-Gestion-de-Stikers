export function EmptyState({
  title = 'Sin resultados',
  description = 'No se encontraron registros con los criterios actuales.',
  action = null,
}) {
  return (
    <div
      role="status"
      style={{
        textAlign: 'center',
        padding: '40px 20px',
        background: 'var(--color-surface)',
        border: '1px dashed var(--color-border)',
        borderRadius: 'var(--radius-md)',
      }}
    >
      <h3 style={{ margin: '0 0 6px', fontSize: '1.05rem' }}>{title}</h3>
      <p style={{ margin: '0 auto 16px', maxWidth: '460px', color: 'var(--color-text-muted)' }}>
        {description}
      </p>
      {action}
    </div>
  );
}