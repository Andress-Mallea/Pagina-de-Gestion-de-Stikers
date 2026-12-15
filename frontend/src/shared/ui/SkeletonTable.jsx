import styles from './SkeletonTable.module.css';

export function SkeletonTable({ columns = 5, rows = 6, label = 'Cargando registros...' }) {
  const safeCols = Math.max(1, Math.min(columns, 8));

  return (
    <div className={styles.wrapper} role="status" aria-busy="true" aria-label={label}>
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div
          key={rowIndex}
          className={styles.row}
          style={{ gridTemplateColumns: `repeat(${safeCols}, minmax(0, 1fr))` }}
        >
          {Array.from({ length: safeCols }).map((__, colIndex) => (
            <div key={colIndex} className={styles.cell} aria-hidden="true" />
          ))}
        </div>
      ))}
      <span className="sr-only">{label}</span>
    </div>
  );
}