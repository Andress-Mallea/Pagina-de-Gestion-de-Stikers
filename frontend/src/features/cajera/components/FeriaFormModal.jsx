import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { createFeria } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

const KNOWN_FIELDS = [
  'nombre',
  'ciudad',
  'fecha_inicio',
  'fecha_fin',
  'cierre_dia_1',
  'ubicacion',
  'notas',
];

function todayIsoDate() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

export function FeriaFormModal({ open, onClose }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [values, setValues] = useState(() => {
    const today = todayIsoDate();
    return {
      nombre: '',
      ciudad: 'Santa Cruz de la Sierra',
      fecha_inicio: today,
      fecha_fin: today,
      cierre_dia_1: `${today}T20:00`,
      ubicacion: '',
      notas: '',
    };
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
      cierre_dia_1: `${today}T20:00`,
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
    setValues((prev) => {
      const next = { ...prev, [name]: value };
      // Si cambia fecha_inicio y cierre_dia_1 seguía apuntando a la fecha anterior, se sincroniza manteniendo la hora
      if (name === 'fecha_inicio' && value) {
        const prevDatePart = prev.cierre_dia_1.slice(0, 10);
        const timePart = prev.cierre_dia_1.slice(11) || '20:00';
        if (!prev.cierre_dia_1 || prevDatePart === prev.fecha_inicio) {
          next.cierre_dia_1 = `${value}T${timePart}`;
        }
      }
      return next;
    });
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
    if (!values.cierre_dia_1) {
      errors.cierre_dia_1 = 'Indica la fecha y hora de cierre del día 1.';
    } else if (values.fecha_inicio && values.cierre_dia_1.slice(0, 10) < values.fecha_inicio) {
      errors.cierre_dia_1 = 'El cierre del día 1 no puede ser anterior a la fecha de inicio.';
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

          <FormField
            id="fer-ubicacion"
            label="Recinto / Stand (opcional)"
            error={fieldErrors.ubicacion}
          >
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

        <FormField
          id="fer-cierre-dia-1"
          label="Cierre del día 1 (fecha y hora)"
          required
          hint="Se prellena con la fecha de inicio a las 20:00; ajústalo si el primer día cierra a otra hora."
          error={fieldErrors.cierre_dia_1}
        >
          {(props) => (
            <input
              {...props}
              name="cierre_dia_1"
              type="datetime-local"
              value={values.cierre_dia_1}
              onChange={handleChange}
            />
          )}
        </FormField>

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