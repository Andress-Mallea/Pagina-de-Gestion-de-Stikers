import { useEffect, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatDate } from '../../../shared/utils/formatters';
import { createReserva, fetchFeriasDisponibles } from '../api/clienteApi';
import styles from '../styles/Cliente.module.css';

const KNOWN_FIELDS = ['feria_id', 'diseno_id', 'cantidad', 'pagada'];

function validateReserva(values) {
  const errors = {};
  const feriaId = Number(values.feria_id);
  const disenoId = Number(values.diseno_id);
  const cantidad = Number(values.cantidad);

  if (!Number.isInteger(feriaId) || feriaId <= 0) {
    errors.feria_id = 'Selecciona una feria disponible.';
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

  const [feriaSearch, setFeriaSearch] = useState('');
  const debouncedFeriaSearch = useDebouncedValue(feriaSearch, 300);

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

  // Carga paginada y buscable en servidor (máx. 20 resultados) solo mientras el modal está abierto
  const feriasQuery = useQuery({
    queryKey: ['cliente', 'ferias-disponibles', debouncedFeriaSearch],
    queryFn: ({ signal }) =>
      fetchFeriasDisponibles({ q: debouncedFeriaSearch, page: 1, page_size: 20 }, { signal }),
    enabled: open,
    placeholderData: keepPreviousData,
  });

  const ferias = feriasQuery.data?.items || [];

  const mutation = useMutation({
    mutationFn: createReserva,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cliente', 'reservas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Reserva creada correctamente.', 'success');
      setFeriaSearch('');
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
          <Button
            type="submit"
            form="reserva-form"
            loading={mutation.isPending}
            disabled={feriasQuery.isLoading || Boolean(feriasQuery.error)}
          >
            Confirmar reserva
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="reserva-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField
          id="res-feria-search"
          label="Buscar feria por nombre o ciudad"
          hint="Solo se muestran ferias abiertas a reservas (nunca liquidadas)."
        >
          {(props) => (
            <input
              {...props}
              type="search"
              value={feriaSearch}
              onChange={(e) => setFeriaSearch(e.target.value)}
              placeholder="Ej. Comic Fest, Santa Cruz..."
            />
          )}
        </FormField>

        <FormField
          id="res-feria-id"
          label="Feria"
          required
          error={fieldErrors.feria_id}
        >
          {(props) => (
            <>
              <select
                {...props}
                name="feria_id"
                value={values.feria_id}
                onChange={handleChange}
                disabled={feriasQuery.isLoading || ferias.length === 0}
              >
                <option value="">
                  {feriasQuery.isLoading
                    ? 'Cargando ferias disponibles...'
                    : ferias.length === 0
                      ? 'No hay ferias disponibles con esa búsqueda'
                      : 'Selecciona una feria...'}
                </option>
                {ferias.map((feria) => (
                  <option key={feria.id} value={feria.id}>
                    {feria.nombre}
                    {feria.ciudad ? ` — ${feria.ciudad}` : ''}
                    {feria.fecha_inicio ? ` (${formatDate(feria.fecha_inicio)})` : ''}
                    {feria.estado ? ` [${feria.estado.replaceAll('_', ' ')}]` : ''}
                  </option>
                ))}
              </select>

              {feriasQuery.error && (
                <div
                  role="alert"
                  style={{
                    marginTop: '6px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '8px',
                    color: 'var(--color-danger)',
                    fontSize: '0.84rem',
                  }}
                >
                  <span>
                    {feriasQuery.error?.mensaje || 'No se pudieron cargar las ferias disponibles.'}
                  </span>
                  <Button size="sm" variant="secondary" onClick={() => feriasQuery.refetch()}>
                    Reintentar
                  </Button>
                </div>
              )}
            </>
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

          <FormField
            id="res-cantidad"
            label="Cantidad"
            required
            error={fieldErrors.cantidad}
          >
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