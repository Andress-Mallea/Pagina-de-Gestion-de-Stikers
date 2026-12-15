import { Link } from 'react-router';
import { getDefaultRouteForRole } from '../../../app/roleConfig';
import { useAuth } from '../../auth/context/AuthContext';
import { CatalogoPage } from './CatalogoPage';
import styles from '../styles/Cliente.module.css';

export function PublicCatalogPage() {
  const { isAuthenticated, user } = useAuth();

  return (
    <div className={styles.publicShell}>
      <a href="#main-content" className="skip-link">
        Saltar al catálogo
      </a>

      <header className={styles.publicTopbar}>
        <Link to="/catalogo" className={styles.publicBrand}>
          Stickers & Arte en Ferias
        </Link>

        <nav aria-label="Acceso de usuario" className={styles.actionsRow}>
          {isAuthenticated && user ? (
            <Link to={getDefaultRouteForRole(user.rol)} style={{ fontWeight: 700 }}>
              Ir a mi panel ({user.rol})
            </Link>
          ) : (
            <>
              <Link to="/login" style={{ fontWeight: 600 }}>
                Iniciar sesión
              </Link>
              <Link to="/registro" style={{ fontWeight: 700 }}>
                Crear cuenta
              </Link>
            </>
          )}
        </nav>
      </header>

      <main id="main-content" className={styles.publicMain}>
        <CatalogoPage isPublic />
      </main>
    </div>
  );
}