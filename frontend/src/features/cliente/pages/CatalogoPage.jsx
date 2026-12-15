import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, ImageThumbnail, Modal, StatusBadge } from '../../../shared/ui';
import { formatCurrency } from '../../../shared/utils/formatters';
import { extractImageUrl } from '../../../shared/utils/media';
import { useAuth } from '../../auth/context/AuthContext';
import { fetchCatalogo, fetchCategorias } from '../api/clienteApi';
import { EncargoModal } from '../components/EncargoModal';
import { ReglasArtistaBanner } from '../components/ReglasArtistaBanner';
import styles from '../styles/Cliente.module.css';

export function CatalogoPage({ isPublic = false }) {
  const { user } = useAuth();
  const isCliente = user?.rol === 'CLIENTE';

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['q', 'categoria_id'],
  });

  const [searchInput, setSearchInput] = useState(table.filters.q);
  const debouncedSearch = useDebouncedValue(searchInput, 300);

  // null = cerrado | {} = nuevo encargo libre | row = encargo preseleccionado de ese diseño
  const [encargoTarget, setEncargoTarget] = useState(null);
  const [imagePreview, setImagePreview] = useState(null); // { src, alt }

  useEffect(() => {
    if (debouncedSearch !== table.filters.q) {
      table.setFilter('q', debouncedSearch);
    }
  }, [debouncedSearch, table.filters.q, table.setFilter]);

  useEffect(() => {
    setSearchInput(table.filters.q);
  }, [table.filters.q]);

  const categoriasQuery = useQuery({
    queryKey: ['categorias'],
    queryFn: ({ signal }) => fetchCategorias({ signal }),
    staleTime: 5 * 60_000,
  });

  const catalogoQuery = useQuery({
    queryKey: ['catalogo', table.queryParams],
    queryFn: ({ signal }) => fetchCatalogo(table.queryParams, { signal }),
    placeholderData: keepPreviousData,
  });

  const categorias = categoriasQuery.data || [];

  const columns = useMemo(
    () => [
      {
        key: 'imagen',
        label: 'Imagen',
        render: (row) => (
          <ImageThumbnail
            src={extractImageUrl(row)}
            alt={row.titulo || row.nombre || `Diseño #${row.id}`}
            size="md"
            onPreview={(src, alt) => setImagePreview({ src, alt })}
          />
        ),
      },
      {
        key: 'titulo',
        label: 'Diseño',
        sortable: true,
        render: (row) => (
          <div>
            <strong>{row.titulo || row.nombre || `Diseño #${row.id}`}</strong>
            {row.codigo && (
              <div className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
                {row.codigo}
              </div>
            )}
          </div>
        ),
      },
      {
        key: 'categoria',
        label: 'Categoría',
        render: (row) => row.categoria_nombre || row.categoria?.nombre || '—',
      },
      {
        key: 'tipo',
        label: 'Popularidad',
        render: (row) =>
          row.tipo || row.clasificacion ? (
            <StatusBadge status={row.tipo || row.clasificacion} />
          ) : (
            '—'
          ),
      },
      {
        key: 'precio_unitario',
        label: 'Precio',
        align: 'right',
        render: (row) =>
          row.precio_unitario !== undefined
            ? formatCurrency(row.precio_unitario)
            : row.categoria?.precio_unitario !== undefined
              ? formatCurrency(row.categoria.precio_unitario)
              : 'Según categoría',
      },
      {
        key: 'disponibilidad',
        label: 'Disponibilidad',
        render: (row) => {
          // RN-14: jamás mostrar stock interno numérico al cliente/público
          const disponible =
            row.disponible !== undefined ? Boolean(row.disponible) : row.activo !== false;
          return (
            <StatusBadge
              tone={disponible ? 'success' : 'neutral'}
              label={disponible ? 'Disponible' : 'Agotado'}
            />
          );
        },
      },
      {
        key: 'acciones',
        label: 'Acciones',
        align: 'right',
        render: (row) =>
          isCliente ? (
            <Button size="sm" variant="secondary" onClick={() => setEncargoTarget(row)}>
              Encargar
            </Button>
          ) : (
            <Link to="/login" style={{ fontSize: '0.86rem', fontWeight: 600 }}>
              Inicia sesión
            </Link>
          ),
      },
    ],
    [isCliente],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Catálogo de Diseños</h1>
          <p className={styles.subtitle}>
            Explora stickers, prints, pines y llaveros disponibles, o solicita un encargo de un
            diseño existente o personalizado.
          </p>
        </div>

        {isCliente && (
          <div className={styles.actionsRow}>
            <Button onClick={() => setEncargoTarget({})}>Solicitar encargo</Button>
          </div>
        )}
      </div>

      <ReglasArtistaBanner />

      {categorias.length > 0 && (
        <section aria-label="Tarifario por categoría">
          <div className={styles.pricesStrip}>
            {categorias.map((cat) => (
              <div key={cat.id} className={styles.priceCard}>
                <span className={styles.priceName}>{cat.nombre}</span>
                <span className={styles.priceValue}>{formatCurrency(cat.precio_unitario)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      <DataTable
        caption="Catálogo paginado de diseños"
        columns={columns}
        items={catalogoQuery.data?.items || []}
        meta={catalogoQuery.data?.meta}
        isLoading={catalogoQuery.isLoading}
        isFetching={catalogoQuery.isFetching}
        error={catalogoQuery.error}
        onRetry={() => catalogoQuery.refetch()}
        sort={table.sort}
        order={table.order}
        onSortChange={table.setSort}
        onPageChange={table.setPage}
        onPageSizeChange={table.setPageSize}
        emptyTitle="No encontramos diseños con ese filtro"
        emptyDescription="Prueba otro término de búsqueda o selecciona todas las categorías."
        emptyAction={
          table.hasActiveFilters ? (
            <Button variant="secondary" onClick={table.resetFilters}>
              Limpiar filtros
            </Button>
          ) : null
        }
        filters={
          <div className={styles.filtersGroup}>
            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="cat-search">
                Buscar diseño
              </label>
              <input
                id="cat-search"
                type="search"
                className={styles.filterControl}
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Título o palabra clave..."
              />
            </div>

            <div className={styles.filterField}>
              <label className={styles.filterLabel} htmlFor="cat-categoria">
                Categoría
              </label>
              <select
                id="cat-categoria"
                className={styles.filterControl}
                value={table.filters.categoria_id}
                onChange={(e) => table.setFilter('categoria_id', e.target.value)}
              >
                <option value="">Todas las categorías</option>
                {categorias.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.nombre} ({formatCurrency(cat.precio_unitario)})
                  </option>
                ))}
              </select>
            </div>

            {table.hasActiveFilters && (
              <Button variant="secondary" size="sm" onClick={table.resetFilters}>
                Limpiar
              </Button>
            )}
          </div>
        }
      />

      {!isPublic && isCliente && (
        <EncargoModal
          open={Boolean(encargoTarget)}
          initialDiseno={encargoTarget?.id ? encargoTarget : null}
          onClose={() => setEncargoTarget(null)}
        />
      )}

      <Modal
        open={Boolean(imagePreview)}
        title={imagePreview?.alt || 'Vista previa'}
        size="md"
        onClose={() => setImagePreview(null)}
        footer={
          <Button variant="secondary" onClick={() => setImagePreview(null)}>
            Cerrar
          </Button>
        }
      >
        {imagePreview && (
          <img
            src={imagePreview.src}
            alt={imagePreview.alt}
            className={styles.fullPreviewImg}
          />
        )}
      </Modal>
    </div>
  );
}