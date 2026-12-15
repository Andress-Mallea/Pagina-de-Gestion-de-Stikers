import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router';
import { getDefaultRouteForRole } from '../../../app/roleConfig';
import { ApiError } from '../../../shared/api/errors';
import { useAuth } from '../context/AuthContext';
import styles from '../styles/AuthPages.module.css';

function validateRegister(values) {
  const errors = {};
  if (values.nombre.trim().length < 2) {
    errors.nombre = 'Ingresa tu nombre (mínimo 2 caracteres).';
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) {
    errors.email = 'Ingresa un correo electrónico válido.';
  }
  if (values.password.length < 8) {
    errors.password = 'La contraseña debe tener al menos 8 caracteres.';
  }
  if (values.password !== values.confirmPassword) {
    errors.confirmPassword = 'Las contraseñas no coinciden.';
  }
  return errors;
}

export function RegisterPage() {
  const { isAuthenticated, user, register } = useAuth();
  const navigate = useNavigate();

  const [values, setValues] = useState({
    nombre: '',
    email: '',
    password: '',
    confirmPassword: '',
  });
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
    if (serverError) setServerError(null);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const errors = validateRegister(values);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    setServerError(null);

    try {
      const createdUser = await register({
        nombre: values.nombre,
        email: values.email,
        password: values.password,
      });
      navigate(getDefaultRouteForRole(createdUser.rol), { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.campo) {
          setFieldErrors((prev) => ({ ...prev, [err.campo]: err.mensaje }));
        } else {
          setServerError(err.mensaje);
        }
      } else {
        setServerError('No se pudo crear la cuenta. Intenta nuevamente.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className={styles.page}>
      <section className={styles.card} aria-labelledby="register-heading">
        <p className={styles.brand}>Stickers & Arte en Ferias</p>
        <h1 id="register-heading" className={styles.title}>
          Crear cuenta de cliente
        </h1>
        <p className={styles.subtitle}>
          Reserva piezas en feria, solicita encargos y consulta tus comprobantes de compra.
        </p>

        {serverError && (
          <div role="alert" className={styles.alert}>
            {serverError}
          </div>
        )}

        <form className={styles.form} onSubmit={handleSubmit} noValidate>
          <div className={styles.field}>
            <label className={styles.label} htmlFor="reg-nombre">
              Nombre completo
            </label>
            <input
              id="reg-nombre"
              name="nombre"
              type="text"
              autoComplete="name"
              required
              value={values.nombre}
              onChange={handleChange}
              aria-invalid={Boolean(fieldErrors.nombre)}
              aria-describedby={fieldErrors.nombre ? 'reg-nombre-err' : undefined}
              className={`${styles.input} ${fieldErrors.nombre ? styles.inputError : ''}`}
            />
            {fieldErrors.nombre && (
              <p id="reg-nombre-err" className={styles.fieldError}>
                {fieldErrors.nombre}
              </p>
            )}
          </div>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="reg-email">
              Correo electrónico
            </label>
            <input
              id="reg-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={values.email}
              onChange={handleChange}
              aria-invalid={Boolean(fieldErrors.email)}
              aria-describedby={fieldErrors.email ? 'reg-email-err' : undefined}
              className={`${styles.input} ${fieldErrors.email ? styles.inputError : ''}`}
            />
            {fieldErrors.email && (
              <p id="reg-email-err" className={styles.fieldError}>
                {fieldErrors.email}
              </p>
            )}
          </div>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="reg-password">
              Contraseña
            </label>
            <input
              id="reg-password"
              name="password"
              type="password"
              autoComplete="new-password"
              required
              value={values.password}
              onChange={handleChange}
              aria-invalid={Boolean(fieldErrors.password)}
              aria-describedby={fieldErrors.password ? 'reg-password-err' : undefined}
              className={`${styles.input} ${fieldErrors.password ? styles.inputError : ''}`}
            />
            {fieldErrors.password && (
              <p id="reg-password-err" className={styles.fieldError}>
                {fieldErrors.password}
              </p>
            )}
          </div>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="reg-confirm">
              Confirmar contraseña
            </label>
            <input
              id="reg-confirm"
              name="confirmPassword"
              type="password"
              autoComplete="new-password"
              required
              value={values.confirmPassword}
              onChange={handleChange}
              aria-invalid={Boolean(fieldErrors.confirmPassword)}
              aria-describedby={fieldErrors.confirmPassword ? 'reg-confirm-err' : undefined}
              className={`${styles.input} ${fieldErrors.confirmPassword ? styles.inputError : ''}`}
            />
            {fieldErrors.confirmPassword && (
              <p id="reg-confirm-err" className={styles.fieldError}>
                {fieldErrors.confirmPassword}
              </p>
            )}
          </div>

          <button type="submit" className={styles.primaryBtn} disabled={submitting}>
            {submitting ? 'Registrando...' : 'Crear cuenta'}
          </button>
        </form>

        <div className={styles.footerLinks}>
          <span>
            ¿Ya tienes cuenta? <Link to="/login">Iniciar sesión</Link>
          </span>
        </div>
      </section>
    </main>
  );
}