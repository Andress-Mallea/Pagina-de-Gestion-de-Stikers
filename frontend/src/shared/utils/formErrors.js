import { ApiError } from '../api/errors';

/**
 * Distribuye errores del backend ({ error: { codigo, mensaje, campo } }) sin borrar
 * los valores que escribió el usuario. Si `campo` coincide con un campo conocido del
 * formulario lo ubica debajo del input; en caso contrario lo muestra en alerta global.
 */
export function applyApiFormError(
  err,
  { setFieldErrors, setServerError, knownFields = [], fieldMap = {} },
) {
  if (err instanceof ApiError) {
    const mappedField = err.campo ? fieldMap[err.campo] || err.campo : null;
    const canAttachToField =
      Boolean(mappedField) &&
      (knownFields.length === 0 || knownFields.includes(mappedField));

    if (canAttachToField && setFieldErrors) {
      setFieldErrors((prev) => ({ ...prev, [mappedField]: err.mensaje }));
      setServerError?.(null);
      return;
    }

    setServerError?.(err.mensaje);
    return;
  }

  setServerError?.(err?.message || 'No se pudo guardar el registro. Intenta nuevamente.');
}