import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { getDefaultRouteForRole } from '../../../app/roleConfig';
import { LoadingState } from '../../../shared/ui/LoadingState';
import { useAuth } from '../context/AuthContext';
import styles from '../styles/AuthPages.module.css';

export function OAuthCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { completeOAuthLogin } = useAuth();
  const [errorMessage, setErrorMessage] = useState(null);

  const code = searchParams.get('code');
  const oauthError = searchParams.get('error');

  useEffect(() => {
    let active = true;

    async function runExchange() {
      if (oauthError) {
        setErrorMessage('El proveedor OAuth canceló o rechazó la autorización.');
        return;
      }

      if (!code) {
        setErrorMessage('Falta el código temporal de autenticación en la URL.');
        return;
      }

      try {
        const loggedUser = await completeOAuthLogin(code);
        if (!active) return;
        // Limpia ?code=... del historial del navegador al redirigir con replace
        navigate(getDefaultRouteForRole(loggedUser.rol), { replace: true });
      } catch (err) {
        if (!active) return;
        setErrorMessage(
          err?.mensaje || err?.message || 'El código de inicio de sesión venció o ya fue usado.',
        );
      }
    }

    runExchange();
    return () => {
      active = false;
    };
  }, [code, oauthError, completeOAuthLogin, navigate]);

  if (errorMessage) {
    return (
      <main id="main-content" className={styles.page}>
        <section className={styles.card} role="alert">
          <h1 className={styles.title}>No se pudo completar el acceso</h1>
          <p className={styles.subtitle}>{errorMessage}</p>
          <Link to="/login" className={styles.primaryBtn} style={{ display: 'block', textAlign: 'center', textDecoration: 'none' }}>
            Volver al inicio de sesión
          </Link>
        </section>
      </main>
    );
  }

  return <LoadingState fullScreen label="Completando inicio de sesión seguro..." />;
}