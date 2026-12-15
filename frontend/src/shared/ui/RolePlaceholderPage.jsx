export function RolePlaceholderPage({ title, role, hu, nextPr, description }) {
  return (
    <section
      style={{
        background: 'var(--color-surface)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-md)',
        padding: '24px',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      <p
        style={{
          margin: '0 0 6px',
          fontSize: '0.8rem',
          fontWeight: 700,
          textTransform: 'uppercase',
          letterSpacing: '0.04em',
          color: 'var(--color-primary)',
        }}
      >
        Rol {role} · {hu} · {nextPr}
      </p>
      <h1 style={{ margin: '0 0 8px', fontSize: '1.5rem' }}>{title}</h1>
      <p style={{ margin: 0, color: 'var(--color-text-muted)' }}>{description}</p>
    </section>
  );
}