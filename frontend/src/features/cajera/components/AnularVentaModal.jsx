import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatCurrency } from '../../../shared/utils/formatters';
import { anularOCambiarVenta } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

const KNOWN_FIELDS = ['tipo', 'motivo', 'notas'];

export function AnularVentaModal({ venta, onClose }) {
  const open = Boolean(venta?.id);
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [values, setValues] = useState({
    tipo: 'ANULACION',
    motivo: 'ARREPENTIMIENTO',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setValues({ tipo: 'ANULACION', motivo: 'ARREPENTIMIENTO', notas: '' });
    setFieldErrors({});
    setServerError(null);
  }, [open, venta?.id]);

  const mutation = useMutation({
    mutationFn: (payload) => anularOCambiarVenta(venta.id, payload),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ventas'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'feria-detalle'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'liquidacion'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      notify(
        variables.tipo === 'CAMBIO'
          ? `Cambio registrado sobre la venta #${venta.id}.`
          : `Venta #${venta.id} anulada correctamente.`,
        'success',
      );
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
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
    if (!['ANULACION', 'CAMBIO'].includes(values.tipo)) {
      errors.tipo = 'Selecciona ANULACION o CAMBIO.';
    }
    if (!values.motivo) {
      errors.motivo = 'Selecciona el motivo de la operación.';
    }
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    mutation.mutate(values);
  }

  return (
    <Modal
      open={open}
      title={
        venta
          ? `Anular / cambiar venta ${venta.codigo_comprobante || `#${venta.id}`}`
          : 'Anular o cambiar venta'
      }
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Volver
          </Button>
          <Button
            type="submit"
            form="anular-venta-form"
            variant="danger"
            loading={mutation.isPending}
          >
            Confirmar operación
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="anular-venta-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <div className={styles.infoBanner}>
          <strong>Regla RN-04:</strong> solo se permiten anulaciones o cambios mientras la feria
          está <strong>EN CURSO</strong>. Quedará registrado tu usuario como responsable en la
          auditoría.
          {venta?.total !== undefined && (
            <>
              <br />
              Monto de la venta: <strong>{formatCurrency(venta.total)}</strong>
            </>
          )}
        </div>

        <FormGrid>
          <FormField id="an-tipo" label="Tipo de operación" required error={fieldErrors.tipo}>
            {(props) => (
              <select {...props} name="tipo" value={values.tipo} onChange={handleChange}>
                <option value="ANULACION">Anulación completa (devuelve monto)</option>
                <option value="CAMBIO">Cambio por otra pieza</option>
              </select>
            )}
          </FormField>

          <FormField id="an-motivo" label="Motivo (RN-04)" required error={fieldErrors.motivo}>
            {(props) => (
              <select {...props} name="motivo" value={values.motivo} onChange={handleChange}>
                <option value="ARREPENTIMIENTO">Arrepentimiento del cliente</option>
                <option value="DANIO">Producto dañado / defecto</option>
              </select>
            )}
          </FormField>
        </FormGrid>

        <FormField id="an-notas" label="Observación (opcional)" error={fieldErrors.notas}>
          {(props) => (
            <textarea
              {...props}
              name="notas"
              rows={2}
              value={values.notas}
              onChange={handleChange}
              placeholder="Ej. Comprobante verificado en stand"
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}