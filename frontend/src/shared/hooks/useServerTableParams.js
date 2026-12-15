import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router';

const MAX_PAGE_SIZE = 100;
const DEFAULT_PAGE_SIZE = 20;

function parsePositiveInt(raw, fallback) {
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

/**
 * Sincroniza los query params de paginación/orden/filtros con la URL:
 * page, page_size (máx. 100), sort, order (asc | desc) y filtros declarados.
 */
export function useServerTableParams({
  defaultSort = '',
  defaultOrder = 'desc',
  defaultPageSize = DEFAULT_PAGE_SIZE,
  filterKeys = [],
} = {}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const filterSignature = filterKeys.join('|');
  const stableFilterKeys = useMemo(
    () => (filterSignature ? filterSignature.split('|') : []),
    [filterSignature],
  );

  const page = parsePositiveInt(searchParams.get('page'), 1);
  const pageSize = Math.min(
    MAX_PAGE_SIZE,
    parsePositiveInt(searchParams.get('page_size'), defaultPageSize),
  );
  const sort = searchParams.get('sort') ?? defaultSort;
  const rawOrder = searchParams.get('order') ?? defaultOrder;
  const order = rawOrder === 'asc' || rawOrder === 'desc' ? rawOrder : defaultOrder;

  const filters = useMemo(() => {
    const acc = {};
    stableFilterKeys.forEach((key) => {
      acc[key] = searchParams.get(key) ?? '';
    });
    return acc;
  }, [searchParams, stableFilterKeys]);

  // Objeto plano listo para pasar a djangoApi/flaskApi y a queryKey de TanStack Query
  const queryParams = useMemo(() => {
    const params = {
      page,
      page_size: pageSize,
    };
    if (sort) {
      params.sort = sort;
      params.order = order;
    }
    stableFilterKeys.forEach((key) => {
      const val = filters[key];
      if (val !== undefined && val !== null && String(val).trim() !== '') {
        params[key] = String(val).trim();
      }
    });
    return params;
  }, [page, pageSize, sort, order, stableFilterKeys, filters]);

  const hasActiveFilters = useMemo(
    () => stableFilterKeys.some((key) => String(filters[key] || '').trim() !== ''),
    [stableFilterKeys, filters],
  );

  const setPage = useCallback(
    (nextPage) => {
      const safePage = Math.max(1, Number(nextPage) || 1);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (safePage === 1) {
            next.delete('page');
          } else {
            next.set('page', String(safePage));
          }
          return next;
        },
        { replace: false },
      );
    },
    [setSearchParams],
  );

  const setPageSize = useCallback(
    (nextSize) => {
      const safeSize = Math.min(MAX_PAGE_SIZE, Math.max(1, Number(nextSize) || defaultPageSize));
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('page_size', String(safeSize));
          next.delete('page'); // Volver a página 1 al cambiar tamaño de página
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams, defaultPageSize],
  );

  const setSort = useCallback(
    (columnKey) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          const currentSort = prev.get('sort') ?? defaultSort;
          const currentOrder = prev.get('order') ?? defaultOrder;
          const nextOrder =
            currentSort === columnKey && currentOrder === 'asc' ? 'desc' : 'asc';

          next.set('sort', columnKey);
          next.set('order', nextOrder);
          next.delete('page');
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams, defaultSort, defaultOrder],
  );

  const setFilter = useCallback(
    (key, value) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          const normalized = value === undefined || value === null ? '' : String(value).trim();
          if (normalized === '') {
            next.delete(key);
          } else {
            next.set(key, normalized);
          }
          next.delete('page'); // Volver siempre a página 1 al filtrar
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams],
  );

  const resetFilters = useCallback(() => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        stableFilterKeys.forEach((key) => next.delete(key));
        next.delete('page');
        return next;
      },
      { replace: true },
    );
  }, [setSearchParams, stableFilterKeys]);

  return {
    page,
    pageSize,
    sort,
    order,
    filters,
    queryParams,
    hasActiveFilters,
    setPage,
    setPageSize,
    setSort,
    setFilter,
    resetFilters,
  };
}