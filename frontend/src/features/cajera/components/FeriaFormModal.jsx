import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { createFeria } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

const KNOWN_FIELDS = ['nombre', 'ciudad', 'fecha_inicio', 'fecha_fin', 'ubicacion', 'notas'];

function todayIsoDate() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

export function FeriaFormModal({ open, onClose }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [values, setValues] = useState({
    nombre: '',
    ciudad: 'Santa Cruz de la Sierra',
    fecha_inicio: todayIsoDate(),
    fecha_fin: todayIsoDate(),
    ubicacion: '',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    const today = todayIsoDate();
    setValues({
      nombre: '',
      ciudad: 'Santa Cruz de la Sierra',
      fecha_inicio: today,
      fecha_fin: today,
      ubicacion: '',
      notas: '',
    });
    setFieldErrors({});
    setServerError(null);
  }, [open]);

  const mutation = useMutation({
    mutationFn: createFeria,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ferias'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ferias-lookup'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      notify('Feria registrada en estado POSTULADA.', 'success');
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
    if (values.nombre.trim().length < 3) {
      errors.nombre = 'Ingresa el nombre de la feria (mínimo 3 caracteres).';
    }
    if (values.ciudad.trim().length < 2) {
      errors.ciudad = 'Indica la ciudad.';
    }
    if (!values.fecha_inicio) {
      errors.fecha_inicio = 'Indica la fecha de inicio.';
    }
    if (!values.fecha_fin) {
      errors.fecha_fin = 'Indica la fecha de cierre.';
    } else if (values.fecha_inicio && values.fecha_fin < values.fecha_inicio) {
      errors.fecha_fin = 'La fecha de cierre no puede ser anterior al inicio.';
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
      title="Registrar nueva feria"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="feria-create-form" loading={mutation.isPending}>
            Crear feria
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="feria-create-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField id="fer-nombre" label="Nombre de la feria" required error={fieldErrors.nombre}>
          {(props) => (
            <input
              {...props}
              name="nombre"
              type="text"
              maxLength={140}
              value={values.nombre}
              onChange={handleChange}
              placeholder="Ej. Glitter 9na Edición"
            />
          )}
        </FormField>

        <FormGrid>
          <FormField id="fer-ciudad" label="Ciudad" required error={fieldErrors.ciudad}>
            {(props) => (
              <input
                {...props}
                name="ciudad"
                type="text"
                maxLength={100}
                value={values.ciudad}
                onChange={handleChange}
              />
            )}
          </FormField>

          <FormField id="fer-ubicacion" label="Recinto / Stand (opcional)" error={fieldErrors.ubicacion}>
            {(props) => (
              <input
                {...props}
                name="ubicacion"
                type="text"
                maxLength={140}
                value={values.ubicacion}
                onChange={handleChange}
                placeholder="Ej. Teatro CBA · Stand B1"
              />
            )}
          </FormField>
        </FormGrid>

        <FormGrid>
          <FormField id="fer-inicio" label="Fecha inicio" required error={fieldErrors.fecha_inicio}>
            {(props) => (
              <input
                {...props}
                name="fecha_inicio"
                type="date"
                value={values.fecha_inicio}
                onChange={handleChange}
              />
            )}
          </FormField>

          <FormField id="fer-fin" label="Fecha fin" required error={fieldErrors.fecha_fin}>
            {(props) => (
              <input
                {...props}
                name="fecha_fin"
                type="date"
                value={values.fecha_fin}
                onChange={handleChange}
              />
            )}
          </FormField>
        </FormGrid>

        <FormField id="fer-notas" label="Notas (opcional)" error={fieldErrors.notas}>
          {(props) => (
            <textarea
              {...props}
              name="notas"
              rows={2}
              value={values.notas}
              onChange={handleChange}
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}