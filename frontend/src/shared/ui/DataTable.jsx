import { formatNumber } from '../utils/formatters';
import { Button } from './Button';
import { EmptyState } from './EmptyState';
import { ErrorState } from './ErrorState';
import { SkeletonTable } from './SkeletonTable';
import styles from './DataTable.module.css';

const DEFAULT_PAGE_SIZES = [10, 20, 50, 100];

export function DataTable({
  caption,
  columns,
  items = [],
  meta,
  rowKey = (row) => row.id,
  isLoading = false,
  isFetching = false,
  error = null,
  onRetry,
  sort = '',
  order = 'desc',
  onSortChange,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = DEFAULT_PAGE_SIZES,
  filters = null,
  emptyTitle = 'No se encontraron registros',
  emptyDescription = 'Ajusta los filtros o crea un nuevo registro.',
  emptyAction = null,
}) {
  const page = meta?.page ?? 1;
  const pageSize = meta?.page_size ?? 20;
  const totalItems = meta?.total_items ?? items.length;
  const totalPages = Math.max(1, meta?.total_pages ?? 1);

  const rangeStart = totalItems === 0 ? 0 : (page - 1) * pageSize + 1;
  const rangeEnd = Math.min(page * pageSize, totalItems);

  return (
    <div className={styles.container}>
      {filters && <div className={styles.toolbar}>{filters}</div>}

      {isLoading ? (
        <SkeletonTable columns={columns.length} rows={Math.min(pageSize, 8)} />
      ) : error ? (
        <ErrorState
          title="No se pudieron cargar los datos"
          message={error?.mensaje || error?.message || 'Error al consultar el servidor.'}
          onRetry={onRetry}
        />
      ) : items.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptyDescription} action={emptyAction} />
      ) : (
        <div className={styles.tableCard}>
          {isFetching && (
            <div className={styles.fetchingBar} role="status" aria-label="Actualizando resultados" />
          )}

          <div className={styles.scrollArea}>
            <table className={`${styles.table} ${isFetching ? styles.tableFetching : ''}`}>
              {caption && <caption className="sr-only">{caption}</caption>}

              <thead className={styles.thead}>
                <tr>
                  {columns.map((col) => {
                    const sortField = col.sortKey || col.key;
                    const isSorted = col.sortable && sort === sortField;
                    const ariaSort = !col.sortable
                      ? undefined
                      : isSorted
                        ? order === 'asc'
                          ? 'ascending'
                          : 'descending'
                        : 'none';

                    const alignClass =
                      col.align === 'right'
                        ? styles.alignRight
                        : col.align === 'center'
                          ? styles.alignCenter
                          : '';

                    return (
                      <th
                        key={col.key}
                        scope="col"
                        aria-sort={ariaSort}
                        className={`${styles.th} ${alignClass} ${col.mobileHide ? styles.mobileHide : ''}`}
                      >
                        {col.sortable && onSortChange ? (
                          <button
                            type="button"
                            className={styles.sortBtn}
                            onClick={() => onSortChange(sortField)}
                          >
                            <span>{col.label}</span>
                            <span aria-hidden="true">
                              {isSorted ? (order === 'asc' ? '▲' : '▼') : '⇅'}
                            </span>
                          </button>
                        ) : (
                          col.label
                        )}
                      </th>
                    );
                  })}
                </tr>
              </thead>

              <tbody className={styles.tbody}>
                {items.map((row, idx) => (
                  <tr key={rowKey(row, idx)} className={styles.tr}>
                    {columns.map((col) => {
                      const alignClass =
                        col.align === 'right'
                          ? styles.alignRight
                          : col.align === 'center'
                            ? styles.alignCenter
                            : '';

                      return (
                        <td
                          key={col.key}
                          data-label={col.label}
                          className={`${styles.td} ${alignClass} ${col.mobileHide ? styles.mobileHide : ''}`}
                        >
                          {col.render ? col.render(row) : (row[col.key] ?? '—')}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className={styles.footer}>
            <span aria-live="polite">
              Mostrando <strong>{formatNumber(rangeStart)}</strong>–
              <strong>{formatNumber(rangeEnd)}</strong> de{' '}
              <strong>{formatNumber(totalItems)}</strong> registros
            </span>

            <div className={styles.paginationControls}>
              {onPageSizeChange && (
                <label className={styles.pageSizeLabel}>
                  <span>Filas:</span>
                  <select
                    className={styles.pageSizeSelect}
                    value={pageSize}
                    onChange={(e) => onPageSizeChange(Number(e.target.value))}
                    aria-label="Registros por página"
                  >
                    {pageSizeOptions.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {onPageChange && (
                <>
                  <Button
                    size="sm"
                    variant="secondary"
                    aria-label="Primera página"
                    disabled={page <= 1 || isFetching}
                    onClick={() => onPageChange(1)}
                  >
                    «
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    aria-label="Página anterior"
                    disabled={page <= 1 || isFetching}
                    onClick={() => onPageChange(page - 1)}
                  >
                    Anterior
                  </Button>
                  <span className={styles.pageIndicator}>
                    Página {formatNumber(page)} de {formatNumber(totalPages)}
                  </span>
                  <Button
                    size="sm"
                    variant="secondary"
                    aria-label="Página siguiente"
                    disabled={page >= totalPages || isFetching}
                    onClick={() => onPageChange(page + 1)}
                  >
                    Siguiente
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    aria-label="Última página"
                    disabled={page >= totalPages || isFetching}
                    onClick={() => onPageChange(totalPages)}
                  >
                    »
                  </Button>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}