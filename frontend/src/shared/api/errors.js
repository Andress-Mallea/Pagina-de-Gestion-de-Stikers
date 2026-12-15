export class ApiError extends Error {
  /**
   * Normaliza el contrato de error estándar de Django y Flask:
   * { "error": { "codigo": "...", "mensaje": "...", "campo": "...|null" } }
   */
  constructor({ status, codigo, mensaje, campo = null, raw = null }) {
    super(mensaje || `Error HTTP ${status}`);
    this.name = 'ApiError';
    this.status = status;
    this.codigo = codigo || `HTTP_${status}`;
    this.mensaje = mensaje || `Error HTTP ${status}`;
    this.campo = campo;
    this.raw = raw;
  }

  static fromResponse(status, payload, statusText = '') {
    const err = payload?.error;
    if (err && typeof err === 'object') {
      return new ApiError({
        status,
        codigo: err.codigo,
        mensaje: err.mensaje,
        campo: err.campo ?? null,
        raw: payload,
      });
    }

    const fallbackMsg =
      (typeof err === 'string' && err) ||
      payload?.detail ||
      payload?.message ||
      statusText ||
      'No se pudo completar la operación.';

    return new ApiError({
      status,
      codigo: `HTTP_${status}`,
      mensaje: fallbackMsg,
      campo: null,
      raw: payload,
    });
  }

  static networkError() {
    return new ApiError({
      status: 0,
      codigo: 'NETWORK_ERROR',
      mensaje: 'Sin conexión con el servidor. Verifica tu red e intenta nuevamente.',
      campo: null,
    });
  }
}