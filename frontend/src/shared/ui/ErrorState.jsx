export function ErrorState({
  title = 'No se pudo cargar esta sección',
  message = 'Ocurrió un error inesperado al comunicarse con el servidor.',
  onRetry,
}) {
  return (
    <section
      role="alert"
      style={{
        background: 'var(--color-surface)',
        border: '1px solid var(--color-danger)',
        borderRadius: 'var(--radius-md)',
        padding: '24px',
        maxWidth: '560px',
        margin: '24px auto',
      }}
    >
      <h2 style={{ margin: '0 0 8px', fontSize: '1.125rem', color: 'var(--color-danger)' }}>
        {title}
      </h2>
      <p style={{ margin: '0 0 16px', color: 'var(--color-text-muted)' }}>{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          style={{
            background: 'var(--color-primary)',
            color: '#ffffff',
            border: 'none',
            borderRadius: 'var(--radius-sm)',
            padding: '10px 16px',
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          Reintentar
        </button>
      )}
    </section>
  );
}