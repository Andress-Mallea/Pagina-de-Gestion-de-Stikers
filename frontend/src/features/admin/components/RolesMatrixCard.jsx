import { ErrorState, LoadingState, StatusBadge } from '../../../shared/ui';
import styles from '../styles/Admin.module.css';

export function RolesMatrixCard({ roles = [], isLoading, error, onRetry }) {
  return (
    <details className={styles.rolesPanel}>
      <summary className={styles.rolesSummary}>
        Ver catálogo de roles y matriz de permisos ({roles.length})
      </summary>

      {isLoading ? (
        <LoadingState label="Cargando matriz de roles..." />
      ) : error ? (
        <ErrorState
          title="No se pudo cargar el catálogo de roles"
          message={error?.mensaje || error?.message}
          onRetry={onRetry}
        />
      ) : (
        <div className={styles.rolesGrid}>
          {roles.map((role) => {
            const code = role.codigo || role.nombre || `ROL_${role.id}`;
            const perms = Array.isArray(role.permisos) ? role.permisos : [];
            return (
              <div key={role.id ?? code} className={styles.roleCard}>
                <div>
                  <StatusBadge tone="info" label={code} />
                </div>
                {role.descripcion && (
                  <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--color-text-muted)' }}>
                    {role.descripcion}
                  </p>
                )}
                {perms.length > 0 && (
                  <ul className={styles.permList}>
                    {perms.map((p, idx) => (
                      <li key={idx}>{typeof p === 'string' ? p : p.codigo || p.nombre}</li>
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      )}
    </details>
  );
}