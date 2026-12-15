import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { createGastoFeria } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

const KNOWN_FIELDS = ['tipo_gasto_id', 'monto', 'descripcion', 'fecha'];

function todayIsoDate() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

export function GastoFormModal({ open, onClose, feria, tiposGasto = [] }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [values, setValues] = useState({
    tipo_gasto_id: '',
    monto: '',
    descripcion: '',
    fecha: todayIsoDate(),
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setValues({
      tipo_gasto_id: tiposGasto[0]?.id ? String(tiposGasto[0].id) : '',
      monto: '',
      descripcion: '',
      fecha: todayIsoDate(),
    });
    setFieldErrors({});
    setServerError(null);
  }, [open, feria?.id, tiposGasto]);

  const mutation = useMutation({
    mutationFn: (payload) => createGastoFeria(feria.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cajera', 'gastos'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'liquidacion'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      notify('Gasto registrado correctamente.', 'success');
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
    const monto = Number(values.monto);
    if (!values.tipo_gasto_id) {
      errors.tipo_gasto_id = 'Selecciona uno de los 8 rubros de gasto.';
    }
    if (values.monto === '' || !Number.isFinite(monto) || monto <= 0) {
      errors.monto = 'Ingresa un monto en Bs mayor a 0.';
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
      title={feria ? `Registrar gasto · ${feria.nombre}` : 'Registrar gasto de feria'}
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="gasto-feria-form" loading={mutation.isPending}>
            Guardar gasto
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="gasto-feria-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField id="gas-tipo" label="Rubro de gasto" required error={fieldErrors.tipo_gasto_id}>
          {(props) => (
            <select
              {...props}
              name="tipo_gasto_id"
              value={values.tipo_gasto_id}
              onChange={handleChange}
            >
              <option value="">Selecciona un rubro...</option>
              {tiposGasto.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.nombre}
                </option>
              ))}
            </select>
          )}
        </FormField>

        <FormGrid>
          <FormField id="gas-monto" label="Monto (Bs)" required error={fieldErrors.monto}>
            {(props) => (
              <input
                {...props}
                name="monto"
                type="number"
                min="0.5"
                step="0.5"
                value={values.monto}
                onChange={handleChange}
                placeholder="Ej. 150"
              />
            )}
          </FormField>

          <FormField id="gas-fecha" label="Fecha" error={fieldErrors.fecha}>
            {(props) => (
              <input
                {...props}
                name="fecha"
                type="date"
                value={values.fecha}
                onChange={handleChange}
              />
            )}
          </FormField>
        </FormGrid>

        <FormField
          id="gas-descripcion"
          label="Detalle / comprobante (opcional)"
          error={fieldErrors.descripcion}
        >
          {(props) => (
            <textarea
              {...props}
              name="descripcion"
              rows={2}
              value={values.descripcion}
              onChange={handleChange}
              placeholder="Ej. Alquiler stand A2, pasajes ida y vuelta, bolsas kraft"
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}