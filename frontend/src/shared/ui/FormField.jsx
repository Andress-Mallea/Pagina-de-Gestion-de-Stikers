import styles from './FormField.module.css';

export function FormField({ id, label, required = false, hint, error, children }) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;

  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>
        {label}
        {required && (
          <span className={styles.required} aria-hidden="true">
            *
          </span>
        )}
      </label>

      {typeof children === 'function'
        ? children({
            id,
            className: `${styles.control} ${error ? styles.controlError : ''}`,
            'aria-invalid': Boolean(error) || undefined,
            'aria-describedby': [errorId, hintId].filter(Boolean).join(' ') || undefined,
          })
        : children}

      {hint && !error && (
        <p id={hintId} className={styles.hint}>
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} role="alert" className={styles.error}>
          {error}
        </p>
      )}
    </div>
  );
}

export function FormAlert({ message }) {
  if (!message) return null;
  return (
    <div role="alert" className={styles.formAlert}>
      {message}
    </div>
  );
}

export function FormGrid({ children }) {
  return <div className={styles.formGrid}>{children}</div>;
}

export { styles as formFieldStyles };