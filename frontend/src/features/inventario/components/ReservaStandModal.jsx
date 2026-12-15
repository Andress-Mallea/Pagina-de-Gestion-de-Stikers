import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AsyncCombobox, Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatNumber } from '../../../shared/utils/formatters';
import { createReservaStand, fetchDisenosLookup } from '../api/inventarioApi';
import styles from '../styles/Inventario.module.css';

const KNOWN_FIELDS = ['diseno_id', 'cantidad', 'tipo_pago', 'nombre_cliente'];

export function ReservaStandModal({ open, onClose, feria }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [selectedDiseno, setSelectedDiseno] = useState(null);
  const [values, setValues] = useState({
    diseno_id: '',
    cantidad: '1',
    tipo_pago: 'SIN_PAGAR',
    nombre_cliente: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setSelectedDiseno(null);
    setValues({ diseno_id: '', cantidad: '1', tipo_pago: 'SIN_PAGAR', nombre_cliente: '' });
    setFieldErrors({});
    setServerError(null);
  }, [open, feria?.id]);

  const mutation = useMutation({
    mutationFn: (payload) => createReservaStand(feria.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inventario', 'reservas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Reserva en stand registrada correctamente.', 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { producto_id: 'diseno_id', cliente_nombre: 'nombre_cliente' },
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
    const disenoId = Number(values.diseno_id);
    const cantidad = Number(values.cantidad);

    if (!Number.isInteger(disenoId) || disenoId <= 0) {
      errors.diseno_id = 'Busca y selecciona un diseño.';
    }
    if (!Number.isInteger(cantidad) || cantidad <= 0) {
      errors.cantidad = 'La cantidad debe ser un entero ≥ 1.';
    }
    if (values.nombre_cliente.trim().length < 2) {
      errors.nombre_cliente = 'Ingresa el nombre de quien realiza la reserva (mín. 2 caracteres).';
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
      title={feria ? `Nueva reserva en stand · ${feria.nombre}` : 'Nueva reserva en stand'}
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="reserva-stand-form" loading={mutation.isPending}>
            Registrar reserva
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form
        id="reserva-stand-form"
        className={styles.formStack}
        onSubmit={handleSubmit}
        noValidate
      >
        <FormField
          id="rst-nombre-cliente"
          label="Nombre del cliente"
          required
          hint="No necesita tener cuenta registrada; sirve para identificar quién retira la pieza en el stand."
          error={fieldErrors.nombre_cliente}
        >
          {(props) => (
            <input
              {...props}
              name="nombre_cliente"
              type="text"
              maxLength={120}
              value={values.nombre_cliente}
              onChange={handleChange}
              placeholder="Ej. María López"
            />
          )}
        </FormField>

        <FormField id="rst-diseno-id" label="Diseño" required error={fieldErrors.diseno_id}>
          {(props) => (
            <AsyncCombobox
              {...props}
              enabled={open}
              queryKey={['inventario', 'disenos-lookup']}
              fetchOptions={async ({ q, signal }) => {
                const res = await fetchDisenosLookup({ q, page: 1, page_size: 20 }, { signal });
                return res.items;
              }}
              value={values.diseno_id}
              selectedLabel={
                selectedDiseno ? `${selectedDiseno.titulo} (#${selectedDiseno.id})` : ''
              }
              onSelect={(d) => {
                setSelectedDiseno(d);
                setValues((prev) => ({ ...prev, diseno_id: d ? String(d.id) : '' }));
                setFieldErrors((prev) => ({ ...prev, diseno_id: undefined }));
                if (serverError) setServerError(null);
              }}
              getOptionLabel={(d) => `${d.titulo} (#${d.id})`}
              renderOption={(d) => (
                <div>
                  <strong>{d.titulo}</strong>{' '}
                  <span className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
                    #{d.id}
                  </span>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    Stock disponible: {formatNumber(d.stock_actual ?? 0)}
                  </div>
                </div>
              )}
              placeholder="Buscar diseño por título..."
            />
          )}
        </FormField>

        <FormGrid>
          <FormField id="rst-cantidad" label="Cantidad" required error={fieldErrors.cantidad}>
            {(props) => (
              <input
                {...props}
                name="cantidad"
                type="number"
                min="1"
                step="1"
                value={values.cantidad}
                onChange={handleChange}
              />
            )}
          </FormField>

          <FormField
            id="rst-tipo-pago"
            label="Tipo de pago (RN-10)"
            required
            error={fieldErrors.tipo_pago}
          >
            {(props) => (
              <select
                {...props}
                name="tipo_pago"
                value={values.tipo_pago}
                onChange={handleChange}
              >
                <option value="SIN_PAGAR">Sin pagar (expira tras 90 min / Día 1)</option>
                <option value="PAGADA">Pagada (bloquea hasta entrega)</option>
              </select>
            )}
          </FormField>
        </FormGrid>
      </form>
    </Modal>
  );
}