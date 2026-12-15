import { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router';
import { getDefaultRouteForRole, isAdminSubdomain } from '../../../app/roleConfig';
import { ApiError } from '../../../shared/api/errors';
import { getOAuthLoginUrl } from '../api/authApi';
import { useAuth } from '../context/AuthContext';
import styles from '../styles/AuthPages.module.css';

const DEMO_ACCOUNTS = [
  { label: 'Admin', email: 'admin@negocio.bo' },
  { label: 'Productor', email: 'leonardo@negocio.bo' },
  { label: 'Cajera', email: 'camille@negocio.bo' },
  { label: 'Inventario', email: 'andres@negocio.bo' },
  { label: 'Cliente', email: 'cliente@negocio.bo' },
];

function validateLogin(values) {
  const errors = {};
  const email = values.email.trim();
  if (!email) {
    errors.email = 'Ingresa tu correo electrónico.';
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.email = 'El formato del correo no es válido.';
  }

  if (!values.password) {
    errors.password = 'Ingresa tu contraseña.';
  }
  return errors;
}

export function LoginPage() {
  const { isAuthenticated, user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [values, setValues] = useState({ email: '', password: '' });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated && user) {
    return <Navigate to={getDefaultRouteForRole(user.rol)} replace />;
  }

  function handleChange(event) {
    const { name, value } = event.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: undefined }));
    }
    if (serverError) {
      setServerError(null);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const errors = validateLogin(values);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    setServerError(null);

    try {
      const loggedUser = await login(values);
      const from = location.state?.from;
      const defaultPath = getDefaultRouteForRole(loggedUser.rol);
      // Solo redirige a `from` si pertenece al prefijo del rol autenticado; si no, a su inicio
      const rolePrefix = `/${defaultPath.split('/')[1]}`;
      const target =
        typeof from === 'string' && from.startsWith(rolePrefix) ? from : defaultPath;
      navigate(target, { replace: true });
    } catch (err) {
      // Preserva intacto lo que escribió el usuario ante 400/401/422/429
      if (err instanceof ApiError) {
        if (err.campo) {
          setFieldErrors((prev) => ({ ...prev, [err.campo]: err.mensaje }));
        } else {
          setServerError(err.mensaje);
        }
      } else {
        setServerError('No se pudo iniciar sesión. Intenta nuevamente.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className={styles.page}>
      <section className={styles.card} aria-labelledby="login-heading">
        <p className={styles.brand}>
          {isAdminSubdomain() ? 'Panel de Administración' : 'Stickers & Arte en Ferias'}
        </p>
        <h1 id="login-heading" className={styles.title}>
          Iniciar sesión
        </h1>
        <p className={styles.subtitle}>
          Accede con tu cuenta única para gestionar ferias, inventario, catálogo o pedidos.
        </p>

        {serverError && (
          <div role="alert" className={styles.alert}>
            {serverError}
          </div>
        )}

        <form className={styles.form} onSubmit={handleSubmit} noValidate>
          <div className={styles.field}>
            <label className={styles.label} htmlFor="login-email">
              Correo electrónico
            </label>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={values.email}
              onChange={handleChange}
              aria-invalid={Boolean(fieldErrors.email)}
              aria-describedby={fieldErrors.email ? 'login-email-error' : undefined}
              className={`${styles.input} ${fieldErrors.email ? styles.inputError : ''}`}
            />
            {fieldErrors.email && (
              <p id="login-email-error" className={styles.fieldError}>
                {fieldErrors.email}
              </p>
            )}
          </div>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="login-password">
              Contraseña
            </label>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={values.password}
              onChange={handleChange}
              aria-invalid={Boolean(fieldErrors.password)}
              aria-describedby={fieldErrors.password ? 'login-password-error' : undefined}
              className={`${styles.input} ${fieldErrors.password ? styles.inputError : ''}`}
            />
            {fieldErrors.password && (
              <p id="login-password-error" className={styles.fieldError}>
                {fieldErrors.password}
              </p>
            )}
          </div>

          <button type="submit" className={styles.primaryBtn} disabled={submitting}>
            {submitting ? 'Ingresando...' : 'Entrar con contraseña'}
          </button>
        </form>

        <div className={styles.divider}>o continúa con</div>

        <div className={styles.oauthGrid}>
          <a href={getOAuthLoginUrl('github')} className={styles.oauthBtn}>
            GitHub
          </a>
          <a href={getOAuthLoginUrl('google')} className={styles.oauthBtn}>
            Google
          </a>
        </div>

        <div className={styles.footerLinks}>
          {!isAdminSubdomain() && (
            <>
              <span>
                ¿Eres cliente nuevo? <Link to="/registro">Crear cuenta</Link>
              </span>
              <span>
                <Link to="/catalogo">Ver catálogo público</Link>
              </span>
            </>
          )}
        </div>

        {import.meta.env.DEV && (
          <details className={styles.demoBox}>
            <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
              Accesos rápidos de prueba (solo desarrollo)
            </summary>
            <div className={styles.demoButtons}>
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  className={styles.demoBtn}
                  onClick={() => {
                    setValues({ email: acc.email, password: 'Password123!' });
                    setFieldErrors({});
                    setServerError(null);
                  }}
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </details>
        )}
      </section>
    </main>
  );
}