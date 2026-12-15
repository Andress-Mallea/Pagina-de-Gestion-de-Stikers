import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatNumber } from '../../../shared/utils/formatters';
import { cerrarConteoFeria, getDisenoInfo } from '../api/inventarioApi';
import styles from '../styles/Inventario.module.css';

const KNOWN_FIELDS = ['cantidad_final', 'reimpresiones', 'notas'];

export function CierreConteoModal({ conteo, feriaId, onClose }) {
  const open = Boolean(conteo?.id);
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const inicial = Number(conteo?.cantidad_inicial ?? conteo?.stock_inicial ?? 0);
  const reimpInicial = Number(conteo?.reimpresiones ?? conteo?.reimpresiones_intermedias ?? 0);

  const [values, setValues] = useState({
    cantidad_final: '',
    reimpresiones: '0',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open || !conteo) return;
    setValues({
      cantidad_final:
        conteo.cantidad_final !== null && conteo.cantidad_final !== undefined
          ? String(conteo.cantidad_final)
          : conteo.stock_final !== null && conteo.stock_final !== undefined
            ? String(conteo.stock_final)
            : '',
      reimpresiones: String(reimpInicial),
      notas: conteo.notas || '',
    });
    setFieldErrors({});
    setServerError(null);
  }, [open, conteo, reimpInicial]);

  const reimpNum = Number(values.reimpresiones || 0);
  const maximoPermitido = inicial + (Number.isFinite(reimpNum) && reimpNum >= 0 ? reimpNum : 0);
  const finalNum = values.cantidad_final === '' ? null : Number(values.cantidad_final);
  const diferenciaVendida =
    finalNum !== null && Number.isFinite(finalNum) ? maximoPermitido - finalNum : null;
  const excedeTope = finalNum !== null && Number.isFinite(finalNum) && finalNum > maximoPermitido;

  const mutation = useMutation({
    mutationFn: (payload) => cerrarConteoFeria(feriaId, conteo.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inventario', 'conteos'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'alertas'] });
      notify('Conteo post-feria cerrado correctamente.', 'success');
      onClose();
    },
    onError: (err) => {
      // Preserva intactos los datos si Django responde 422 CONTEO_FINAL_EXCEDE_INICIAL
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { stock_final: 'cantidad_final', reimpresiones_intermedias: 'reimpresiones' },
      });
    },
  });

  function handleChange(event) {
    const { name, value } = event.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: undefined }));
    }
    if (serverError) setServerError(null);
  }

  function handleSubmit(event) {
    event.preventDefault();
    const errors = {};
    const finalParsed = Number(values.cantidad_final);
    const reimpParsed = values.reimpresiones === '' ? 0 : Number(values.reimpresiones);

    if (values.cantidad_final === '' || !Number.isInteger(finalParsed) || finalParsed < 0) {
      errors.cantidad_final = 'Ingresa una cantidad final entera (≥ 0).';
    }
    if (!Number.isInteger(reimpParsed) || reimpParsed < 0) {
      errors.reimpresiones = 'Las reimpresiones deben ser un entero ≥ 0.';
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    mutation.mutate(values);
  }

  const { id: disenoId, titulo: disenoTitulo } = getDisenoInfo(conteo);

  return (
    <Modal
      open={open}
      title={
        conteo
          ? `Cerrar conteo post-feria · ${disenoTitulo || `Diseño #${disenoId ?? conteo.id}`}`
          : 'Cerrar conteo post-feria'
      }
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="cierre-conteo-form" loading={mutation.isPending}>
            Guardar cierre post-feria
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <div className={styles.summaryStrip} style={{ marginBottom: '14px' }}>
        <div className={styles.summaryBox}>
          <span className={styles.summaryLabel}>Inicial llevado</span>
          <span className={styles.summaryValue}>{formatNumber(inicial)}</span>
        </div>
        <div className={styles.summaryBox}>
          <span className={styles.summaryLabel}>Tope máximo final (RN-13)</span>
          <span className={styles.summaryValue}>{formatNumber(maximoPermitido)}</span>
        </div>
        <div className={styles.summaryBox}>
          <span className={styles.summaryLabel}>Vendidas por diferencia</span>
          <span className={styles.summaryValue}>
            {diferenciaVendida === null ? '—' : formatNumber(diferenciaVendida)}
          </span>
        </div>
      </div>

      {excedeTope && (
        <div role="alert" className={styles.inlineWarning} style={{ marginBottom: '14px' }}>
          Atención (RN-13): el conteo final ({formatNumber(finalNum)}) supera el inicial +
          reimpresiones ({formatNumber(maximoPermitido)}). El servidor rechazará sobrantes
          imposibles con <code>422</code>.
        </div>
      )}

      <form id="cierre-conteo-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormGrid>
          <FormField
            id="cierre-final"
            label="Cantidad final contada"
            required
            hint={`No puede superar ${formatNumber(maximoPermitido)} unidades (RN-13).`}
            error={fieldErrors.cantidad_final}
          >
            {(props) => (
              <input
                {...props}
                name="cantidad_final"
                type="number"
                min="0"
                step="1"
                value={values.cantidad_final}
                onChange={handleChange}
                placeholder="Ej. 8"
              />
            )}
          </FormField>

          <FormField
            id="cierre-reimp"
            label="Reimpresiones intermedias"
            error={fieldErrors.reimpresiones}
          >
            {(props) => (
              <input
                {...props}
                name="reimpresiones"
                type="number"
                min="0"
                step="1"
                value={values.reimpresiones}
                onChange={handleChange}
              />
            )}
          </FormField>
        </FormGrid>

        <FormField id="cierre-notas" label="Observación (opcional)" error={fieldErrors.notas}>
          {(props) => (
            <input
              {...props}
              name="notas"
              type="text"
              maxLength={200}
              value={values.notas}
              onChange={handleChange}
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}