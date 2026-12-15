import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { useServerTableParams } from '../../../shared/hooks/useServerTableParams';
import { Button, DataTable, StatusBadge } from '../../../shared/ui';
import { formatCurrency, formatDateTime } from '../../../shared/utils/formatters';
import {
  extractFeriaName,
  extractResponsable,
  extractRoleCode,
  extractUserActive,
  fetchAdminRoles,
  fetchAdminUsuarios,
  fetchAuditoriaAnulaciones,
  fetchAuditoriaCaja,
} from '../api/adminApi';
import { RolesMatrixCard } from '../components/RolesMatrixCard';
import { UsuarioAdminModal } from '../components/UsuarioAdminModal';
import styles from '../styles/Admin.module.css';

const VALID_TABS = new Set(['caja', 'anulaciones', 'usuarios']);

export function AdminAuditoriaUsuariosPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const rawTab = searchParams.get('tab');
  const activeTab = VALID_TABS.has(rawTab) ? rawTab : 'caja';

  const table = useServerTableParams({
    defaultSort: 'id',
    defaultOrder: 'desc',
    filterKeys: ['q', 'solo_con_diferencia', 'estado', 'motivo', 'rol', 'activo'],
  });

  const [searchInput, setSearchInput] = useState(table.filters.q);
  const debouncedSearch = useDebouncedValue(searchInput, 300);
  const [editUserTarget, setEditUserTarget] = useState(null);

  useEffect(() => {
    if (debouncedSearch !== table.filters.q) {
      table.setFilter('q', debouncedSearch);
    }
  }, [debouncedSearch, table.filters.q, table.setFilter]);

  useEffect(() => {
    setSearchInput(table.filters.q);
  }, [table.filters.q]);

  function switchTab(nextTab) {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('tab', nextTab);
        next.delete('page');
        next.delete('sort');
        next.delete('order');
        next.delete('q');
        next.delete('solo_con_diferencia');
        next.delete('estado');
        next.delete('motivo');
        next.delete('rol');
        next.delete('activo');
        return next;
      },
      { replace: true },
    );
  }

  const cajaQuery = useQuery({
    queryKey: ['admin', 'auditoria-caja', table.queryParams],
    queryFn: ({ signal }) => fetchAuditoriaCaja(table.queryParams, { signal }),
    enabled: activeTab === 'caja',
    placeholderData: keepPreviousData,
  });

  const anulacionesQuery = useQuery({
    queryKey: ['admin', 'auditoria-anulaciones', table.queryParams],
    queryFn: ({ signal }) => fetchAuditoriaAnulaciones(table.queryParams, { signal }),
    enabled: activeTab === 'anulaciones',
    placeholderData: keepPreviousData,
  });

  const usuariosQuery = useQuery({
    queryKey: ['admin', 'usuarios', table.queryParams],
    queryFn: ({ signal }) => fetchAdminUsuarios(table.queryParams, { signal }),
    enabled: activeTab === 'usuarios',
    placeholderData: keepPreviousData,
  });

  const rolesQuery = useQuery({
    queryKey: ['admin', 'roles'],
    queryFn: ({ signal }) => fetchAdminRoles({ signal }),
    enabled: activeTab === 'usuarios',
    staleTime: 10 * 60_000,
  });

  const roles = rolesQuery.data || [];

  const cajaColumns = useMemo(
    () => [
      { key: 'id', label: 'Cierre', sortable: true, render: (r) => <span className={styles.mono}>#{r.id}</span> },
      { key: 'feria', label: 'Feria', render: (r) => extractFeriaName(r) },
      { key: 'responsable', label: 'Responsable', render: (r) => extractResponsable(r) },
      {
        key: 'ventas_registradas',
        label: 'Ventas POS',
        align: 'right',
        render: (r) =>
          formatCurrency(r.ventas_registradas ?? r.total_ventas_registradas ?? r.total_sistema ?? 0),
      },
      {
        key: 'efectivo_contado',
        label: 'Caja declarada',
        align: 'right',
        render: (r) =>
          formatCurrency(r.efectivo_contado ?? r.efectivo_declarado ?? r.monto_declarado ?? 0),
      },
      {
        key: 'diferencia',
        label: 'Diferencia',
        align: 'right',
        sortable: true,
        render: (r) => {
          const diff = Number(r.diferencia ?? 0);
          const cls =
            diff < 0 ? styles.dangerText : diff > 0 ? styles.warningText : styles.successText;
          return <span className={cls}>{formatCurrency(diff)}</span>;
        },
      },
      {
        key: 'creado_en',
        label: 'Fecha',
        sortable: true,
        render: (r) => formatDateTime(r.creado_en || r.fecha),
      },
    ],
    [],
  );

  const anulacionesColumns = useMemo(
    () => [
      {
        key: 'codigo_comprobante',
        label: 'Comprobante',
        render: (r) => (
          <span className={styles.mono}>{r.codigo_comprobante || `#${r.venta_id ?? r.id}`}</span>
        ),
      },
      { key: 'feria', label: 'Feria', render: (r) => extractFeriaName(r) },
      {
        key: 'estado',
        label: 'Operación',
        render: (r) => <StatusBadge status={r.estado || r.tipo || 'ANULADA'} />,
      },
      {
        key: 'motivo',
        label: 'Motivo (RN-04)',
        render: (r) => r.motivo_anulacion || r.motivo || '—',
      },
      {
        key: 'total',
        label: 'Monto',
        align: 'right',
        sortable: true,
        render: (r) => <strong>{formatCurrency(r.total ?? r.monto ?? 0)}</strong>,
      },
      { key: 'responsable', label: 'Responsable', render: (r) => extractResponsable(r) },
      {
        key: 'fecha',
        label: 'Fecha',
        sortable: true,
        render: (r) => formatDateTime(r.anulado_en || r.actualizado_en || r.creado_en || r.fecha),
      },
    ],
    [],
  );

  const usuariosColumns = useMemo(
    () => [
      {
        key: 'nombre',
        label: 'Usuario',
        sortable: true,
        render: (u) => (
          <div>
            <strong>{u.nombre || u.nombre_completo || 'Sin nombre'}</strong>
            <div style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>
              {u.email} · <span className={styles.mono}>#{u.id}</span>
            </div>
          </div>
        ),
      },
      {
        key: 'rol',
        label: 'Rol',
        render: (u) => <StatusBadge tone="info" label={extractRoleCode(u) || 'SIN ROL'} />,
      },
      {
        key: 'activo',
        label: 'Estado',
        render: (u) => {
          const isActive = extractUserActive(u);
          return (
            <StatusBadge
              tone={isActive ? 'success' : 'danger'}
              label={isActive ? 'Activo' : 'Inactivo'}
            />
          );
        },
      },
      {
        key: 'creado_en',
        label: 'Alta',
        sortable: true,
        render: (u) => formatDateTime(u.creado_en || u.date_joined),
      },
      {
        key: 'acciones',
        label: 'Acción',
        align: 'right',
        render: (u) => (
          <Button size="sm" variant="secondary" onClick={() => setEditUserTarget(u)}>
            Rol / Estado
          </Button>
        ),
      },
    ],
    [],
  );

  return (
    <div className={styles.page}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>Admin 3 · Auditoría de Caja y Gestión de Usuarios</h1>
          <p className={styles.subtitle}>
            Audita cuadres de caja por responsable, revisa la bitácora de anulaciones/cambios y
            administra roles sincronizados entre Django y Flask (HU-12).
          </p>
        </div>
      </div>

      <div role="tablist" aria-label="Secciones de auditoría y administración" className={styles.tabsBar}>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'caja'}
          className={`${styles.tabBtn} ${activeTab === 'caja' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('caja')}
        >
          Cuadre de Caja
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'anulaciones'}
          className={`${styles.tabBtn} ${activeTab === 'anulaciones' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('anulaciones')}
        >
          Bitácora de Anulaciones
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'usuarios'}
          className={`${styles.tabBtn} ${activeTab === 'usuarios' ? styles.tabBtnActive : ''}`}
          onClick={() => switchTab('usuarios')}
        >
          Usuarios y Roles
        </button>
      </div>

      {activeTab === 'caja' && (
        <DataTable
          caption="Auditoría paginada de cierres de caja"
          columns={cajaColumns}
          items={cajaQuery.data?.items || []}
          meta={cajaQuery.data?.meta}
          isLoading={cajaQuery.isLoading}
          isFetching={cajaQuery.isFetching}
          error={cajaQuery.error}
          onRetry={() => cajaQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="Sin cierres de caja con estos filtros"
          emptyDescription="Cuando se declaren cierres de caja aparecerán aquí para auditoría."
          filters={
            <div className={styles.filtersGroup}>
              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="aud-caja-q">
                  Buscar feria o responsable
                </label>
                <input
                  id="aud-caja-q"
                  type="search"
                  className={styles.filterControl}
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Nombre de feria o usuario..."
                />
              </div>

              <label className={styles.checkboxFilter} htmlFor="aud-caja-diff">
                <input
                  id="aud-caja-diff"
                  type="checkbox"
                  checked={table.filters.solo_con_diferencia === 'true'}
                  onChange={(e) =>
                    table.setFilter('solo_con_diferencia', e.target.checked ? 'true' : '')
                  }
                />
                <span>Solo cierres con diferencia (faltante/sobrante)</span>
              </label>

              {table.hasActiveFilters && (
                <Button variant="secondary" size="sm" onClick={table.resetFilters}>
                  Limpiar
                </Button>
              )}
            </div>
          }
        />
      )}

      {activeTab === 'anulaciones' && (
        <DataTable
          caption="Bitácora paginada de ventas anuladas y cambiadas"
          columns={anulacionesColumns}
          items={anulacionesQuery.data?.items || []}
          meta={anulacionesQuery.data?.meta}
          isLoading={anulacionesQuery.isLoading}
          isFetching={anulacionesQuery.isFetching}
          error={anulacionesQuery.error}
          onRetry={() => anulacionesQuery.refetch()}
          sort={table.sort}
          order={table.order}
          onSortChange={table.setSort}
          onPageChange={table.setPage}
          onPageSizeChange={table.setPageSize}
          emptyTitle="No hay anulaciones ni cambios con este filtro"
          emptyDescription="Las anulaciones y cambios realizados durante ferias en curso se registran aquí."
          filters={
            <div className={styles.filtersGroup}>
              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="aud-an-estado">
                  Operación
                </label>
                <select
                  id="aud-an-estado"
                  className={styles.filterControl}
                  value={table.filters.estado}
                  onChange={(e) => table.setFilter('estado', e.target.value)}
                >
                  <option value="">Todas</option>
                  <option value="ANULADA">Anulada</option>
                  <option value="CAMBIADA">Cambiada</option>
                </select>
              </div>

              <div className={styles.filterField}>
                <label className={styles.filterLabel} htmlFor="aud-an-motivo">
                  Motivo
                </label>
                <select
                  id="aud-an-motivo"
                  className={styles.filterControl}
                  value={table.filters.motivo}
                  onChange={(e) => table.setFilter('motivo', e.target.value)}
                >
                  <option value="">Todos</option>
                  <option value="ARREPENTIMIENTO">Arrepentimiento</option>
                  <option value="DANIO">Producto dañado</option>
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
      )}

      {activeTab === 'usuarios' && (
        <>
          <RolesMatrixCard
            roles={roles}
            isLoading={rolesQuery.isLoading}
            error={rolesQuery.error}
            onRetry={() => rolesQuery.refetch()}
          />

          <DataTable
            caption="Listado paginado de usuarios del sistema"
            columns={usuariosColumns}
            items={usuariosQuery.data?.items || []}
            meta={usuariosQuery.data?.meta}
            isLoading={usuariosQuery.isLoading}
            isFetching={usuariosQuery.isFetching}
            error={usuariosQuery.error}
            onRetry={() => usuariosQuery.refetch()}
            sort={table.sort}
            order={table.order}
            onSortChange={table.setSort}
            onPageChange={table.setPage}
            onPageSizeChange={table.setPageSize}
            emptyTitle="No se encontraron usuarios"
            emptyDescription="Ajusta la búsqueda por correo/nombre o el filtro de rol."
            filters={
              <div className={styles.filtersGroup}>
                <div className={styles.filterField}>
                  <label className={styles.filterLabel} htmlFor="adm-usr-q">
                    Buscar usuario
                  </label>
                  <input
                    id="adm-usr-q"
                    type="search"
                    className={styles.filterControl}
                    value={searchInput}
                    onChange={(e) => setSearchInput(e.target.value)}
                    placeholder="Nombre o correo..."
                  />
                </div>

                <div className={styles.filterField}>
                  <label className={styles.filterLabel} htmlFor="adm-usr-rol">
                    Rol
                  </label>
                  <select
                    id="adm-usr-rol"
                    className={styles.filterControl}
                    value={table.filters.rol}
                    onChange={(e) => table.setFilter('rol', e.target.value)}
                  >
                    <option value="">Todos los roles</option>
                    <option value="ADMIN">ADMIN</option>
                    <option value="PRODUCTOR">PRODUCTOR</option>
                    <option value="CAJERA">CAJERA</option>
                    <option value="GESTOR_INVENTARIO">GESTOR_INVENTARIO</option>
                    <option value="CLIENTE">CLIENTE</option>
                  </select>
                </div>

                <div className={styles.filterField}>
                  <label className={styles.filterLabel} htmlFor="adm-usr-activo">
                    Estado
                  </label>
                  <select
                    id="adm-usr-activo"
                    className={styles.filterControl}
                    value={table.filters.activo}
                    onChange={(e) => table.setFilter('activo', e.target.value)}
                  >
                    <option value="">Todos</option>
                    <option value="true">Activos</option>
                    <option value="false">Inactivos</option>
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
        </>
      )}

      <UsuarioAdminModal
        usuario={editUserTarget}
        roles={roles}
        onClose={() => setEditUserTarget(null)}
      />
    </div>
  );
}