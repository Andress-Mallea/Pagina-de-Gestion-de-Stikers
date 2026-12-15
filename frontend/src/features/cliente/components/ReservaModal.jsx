import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AsyncCombobox, Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatDate } from '../../../shared/utils/formatters';
import { createReserva, fetchFeriasDisponibles } from '../api/clienteApi';
import styles from '../styles/Cliente.module.css';

const KNOWN_FIELDS = ['feria_id', 'diseno_id', 'cantidad', 'pagada'];

function formatFeriaLabel(f) {
  if (!f) return '';
  const ciudad = f.ciudad ? ` — ${f.ciudad}` : '';
  const fecha = f.fecha_inicio ? ` (${formatDate(f.fecha_inicio)})` : '';
  return `${f.nombre}${ciudad}${fecha}`;
}

function validateReserva(values) {
  const errors = {};
  const feriaId = Number(values.feria_id);
  const disenoId = Number(values.diseno_id);
  const cantidad = Number(values.cantidad);

  if (!Number.isInteger(feriaId) || feriaId <= 0) {
    errors.feria_id = 'Busca y selecciona una feria disponible.';
  }
  if (!Number.isInteger(disenoId) || disenoId <= 0) {
    errors.diseno_id = 'Selecciona o ingresa un diseño válido.';
  }
  if (!Number.isInteger(cantidad) || cantidad <= 0) {
    errors.cantidad = 'La cantidad debe ser al menos 1 unidad.';
  }
  return errors;
}

export function ReservaModal({ open, onClose, initialDiseno = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [selectedFeria, setSelectedFeria] = useState(null);
  const [values, setValues] = useState({
    feria_id: '',
    diseno_id: initialDiseno?.id ? String(initialDiseno.id) : '',
    cantidad: '1',
    pagada: false,
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (open) {
      setValues((prev) => ({
        ...prev,
        diseno_id: initialDiseno?.id ? String(initialDiseno.id) : prev.diseno_id,
      }));
      setFieldErrors({});
      setServerError(null);
    }
  }, [open, initialDiseno]);

  const mutation = useMutation({
    mutationFn: createReserva,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cliente', 'reservas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Reserva creada correctamente.', 'success');
      setSelectedFeria(null);
      setValues({ feria_id: '', diseno_id: '', cantidad: '1', pagada: false });
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { producto_id: 'diseno_id', tipo_pago: 'pagada' },
      });
    },
  });

  function handleChange(event) {
    const { name, type, value, checked } = event.target;
    setValues((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: undefined }));
    }
    if (serverError) setServerError(null);
  }

  function handleSubmit(event) {
    event.preventDefault();
    const errors = validateReserva(values);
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
        initialDiseno?.titulo
          ? `Reservar diseño: ${initialDiseno.titulo}`
          : 'Nueva reserva en feria'
      }
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="reserva-form" loading={mutation.isPending}>
            Confirmar reserva
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="reserva-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField
          id="res-feria-id"
          label="Feria"
          required
          hint="Solo se muestran ferias abiertas a reservas (nunca liquidadas)."
          error={fieldErrors.feria_id}
        >
          {(props) => (
            <AsyncCombobox
              {...props}
              enabled={open}
              queryKey={['cliente', 'ferias-disponibles']}
              fetchOptions={async ({ q, signal }) => {
                const res = await fetchFeriasDisponibles({ q, page: 1, page_size: 20 }, { signal });
                return res.items;
              }}
              value={values.feria_id}
              selectedLabel={formatFeriaLabel(selectedFeria)}
              onSelect={(feria) => {
                setSelectedFeria(feria);
                setValues((prev) => ({ ...prev, feria_id: feria ? String(feria.id) : '' }));
                setFieldErrors((prev) => ({ ...prev, feria_id: undefined }));
                if (serverError) setServerError(null);
              }}
              getOptionLabel={formatFeriaLabel}
              renderOption={(f) => (
                <div>
                  <strong>{f.nombre}</strong>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    {f.ciudad ? `${f.ciudad} · ` : ''}
                    {f.fecha_inicio ? formatDate(f.fecha_inicio) : 'Sin fecha'}
                    {f.estado ? ` · ${f.estado.replaceAll('_', ' ')}` : ''}
                  </div>
                </div>
              )}
              placeholder="Buscar feria por nombre o ciudad..."
              emptyMessage="No hay ferias disponibles con esa búsqueda."
            />
          )}
        </FormField>

        <FormGrid>
          <FormField
            id="res-diseno-id"
            label="ID de diseño"
            required
            hint={initialDiseno?.titulo ? `Diseño seleccionado: ${initialDiseno.titulo}` : undefined}
            error={fieldErrors.diseno_id}
          >
            {(props) => (
              <input
                {...props}
                name="diseno_id"
                type="number"
                min="1"
                step="1"
                value={values.diseno_id}
                onChange={handleChange}
                placeholder="Ej. 42"
              />
            )}
          </FormField>

          <FormField id="res-cantidad" label="Cantidad" required error={fieldErrors.cantidad}>
            {(props) => (
              <input
                {...props}
                name="cantidad"
                type="number"
                min="1"
                max="50"
                step="1"
                value={values.cantidad}
                onChange={handleChange}
              />
            )}
          </FormField>
        </FormGrid>

        <label className={styles.checkboxRow} htmlFor="res-pagada">
          <input
            id="res-pagada"
            name="pagada"
            type="checkbox"
            checked={values.pagada}
            onChange={handleChange}
          />
          <span>
            <strong>Marcar como reserva pagada</strong>
            <br />
            <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>
              Si queda sin pagar, el apartado vence automáticamente a los 90 minutos (RN-10).
            </span>
          </span>
        </label>
        {fieldErrors.pagada && (
          <p role="alert" style={{ margin: 0, color: 'var(--color-danger)', fontSize: '0.83rem' }}>
            {fieldErrors.pagada}
          </p>
        )}
      </form>
    </Modal>
  );
}