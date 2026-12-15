import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router';
import { useAuth } from '../features/auth/context/AuthContext';
import { ROLE_NAVIGATION } from './roleConfig';
import styles from './Layout.module.css';

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef(null);

  const roleConfig = user ? ROLE_NAVIGATION[user.rol] : null;
  const navItems = roleConfig?.items || [];

  // Cierra el menú móvil al cambiar de ruta
  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  // Cierre con Escape y devolución del foco al botón de menú
  useEffect(() => {
    if (!menuOpen) return undefined;

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [menuOpen]);

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  // key por usuario+rol: desmonta cualquier estado interno al cambiar de cuenta
  return (
    <div key={`${user?.id || 'anon'}:${user?.rol || 'none'}`} className={styles.shell}>
      <a href="#main-content" className="skip-link">
        Saltar al contenido principal
      </a>

      <div
        className={`${styles.backdrop} ${menuOpen ? styles.backdropOpen : ''}`}
        aria-hidden="true"
        onClick={() => setMenuOpen(false)}
      />

      <aside
        id="role-sidebar"
        aria-label="Navegación del rol"
        className={`${styles.sidebar} ${menuOpen ? styles.sidebarOpen : ''}`}
      >
        <p className={styles.brandTitle}>Stickers & Ferias</p>
        <nav>
          <ul className={styles.navList}>
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  className={({ isActive }) =>
                    isActive ? `${styles.navLink} ${styles.navLinkActive}` : styles.navLink
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </aside>

      <header className={styles.topbar}>
        <div className={styles.topbarLeft}>
          <button
            ref={menuButtonRef}
            type="button"
            className={styles.menuButton}
            aria-expanded={menuOpen}
            aria-controls="role-sidebar"
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            ☰ Menú
          </button>
          <span className={styles.roleBadge}>{roleConfig?.label || user?.rol}</span>
        </div>

        <div className={styles.userControls}>
          <span className={styles.userEmail} title={user?.email}>
            {user?.nombre} ({user?.email})
          </span>
          <button type="button" className={styles.logoutBtn} onClick={handleLogout}>
            Cerrar sesión
          </button>
        </div>
      </header>

      <main id="main-content" className={styles.main} tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}