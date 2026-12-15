import { Link } from 'react-router';
import { getDefaultRouteForRole } from '../../../app/roleConfig';
import { useAuth } from '../context/AuthContext';
import styles from '../styles/AuthPages.module.css';

export function ForbiddenPage({
  reason = 'Tu rol actual no tiene permisos para acceder a esta vista.',
}) {
  const { user, logout } = useAuth();
  const homePath = user ? getDefaultRouteForRole(user.rol) : '/login';

  return (
    <main id="main-content" className={styles.page}>
      <section className={styles.card} role="alert" aria-labelledby="forbidden-heading">
        <p className={styles.brand}>Error 403 · Acceso denegado</p>
        <h1 id="forbidden-heading" className={styles.title}>
          Vista restringida
        </h1>
        <p className={styles.subtitle}>{reason}</p>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <Link
            to={homePath}
            className={styles.primaryBtn}
            style={{ textAlign: 'center', textDecoration: 'none' }}
          >
            Ir a mi espacio ({user?.rol || 'Inicio'})
          </Link>
          {user && (
            <button type="button" className={styles.oauthBtn} onClick={logout}>
              Cerrar sesión y cambiar de cuenta
            </button>
          )}
        </div>
      </section>
    </main>
  );
}