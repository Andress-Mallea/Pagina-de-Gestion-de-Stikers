import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AsyncCombobox, Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatNumber } from '../../../shared/utils/formatters';
import { createMerma, fetchDisenosLookup, getCategoriaLabel } from '../api/inventarioApi';
import styles from '../styles/Inventario.module.css';

const KNOWN_FIELDS = [
  'diseno_id',
  'cantidad',
  'tipo_resolucion',
  'descuento_porcentaje',
  'motivo',
];

const RESOLUCIONES_MERMA = [
  { value: 'PERDIDA', label: 'Pérdida (no vendible / arte dañado)' },
  { value: 'PRECIO_BS1', label: 'Precio fijo Bs 1 (stickers defectuosos)' },
  { value: 'DESCUENTO', label: 'Venta con descuento (pines/llaveros ≤ 80%)' },
  { value: 'BAJA_VENDIDO', label: 'Baja por vendido / rematado' },
];

const RESOLUCIONES_VALIDAS = new Set(RESOLUCIONES_MERMA.map((opt) => opt.value));

export function MermaFormModal({ open, onClose, categoriasById }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [selectedDiseno, setSelectedDiseno] = useState(null);
  const [values, setValues] = useState({
    diseno_id: '',
    cantidad: '1',
    tipo_resolucion: 'PERDIDA',
    descuento_porcentaje: '',
    motivo: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setSelectedDiseno(null);
    setValues({
      diseno_id: '',
      cantidad: '1',
      tipo_resolucion: 'PERDIDA',
      descuento_porcentaje: '',
      motivo: '',
    });
    setFieldErrors({});
    setServerError(null);
  }, [open]);

  const selectedCategory = selectedDiseno ? getCategoriaLabel(selectedDiseno, categoriasById) : '';

  const mutation = useMutation({
    mutationFn: createMerma,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inventario', 'mermas'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'alertas'] });
      queryClient.invalidateQueries({ queryKey: ['inventario', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Merma registrada y stock actualizado.', 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { porcentaje_descuento: 'descuento_porcentaje' },
      });
    },
  });

  function handleChange(event) {
    const { name, value } = event.target;
    setValues((prev) => ({
      ...prev,
      [name]: value,
      ...(name === 'tipo_resolucion' && value !== 'DESCUENTO' ? { descuento_porcentaje: '' } : {}),
    }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: undefined }));
    }
    if (name === 'tipo_resolucion' && fieldErrors.descuento_porcentaje) {
      setFieldErrors((prev) => ({ ...prev, descuento_porcentaje: undefined }));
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
      errors.cantidad = 'La cantidad dañada debe ser un entero ≥ 1.';
    }
    if (!RESOLUCIONES_VALIDAS.has(values.tipo_resolucion)) {
      errors.tipo_resolucion = 'Selecciona un tipo de resolución válido.';
    }
    if (values.tipo_resolucion === 'DESCUENTO') {
      const desc = Number(values.descuento_porcentaje);
      if (values.descuento_porcentaje === '' || !Number.isFinite(desc) || desc <= 0 || desc > 100) {
        errors.descuento_porcentaje = 'Ingresa un porcentaje mayor a 0 y hasta 100.';
      }
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    mutation.mutate({
      ...values,
      descuento_porcentaje:
        values.tipo_resolucion === 'DESCUENTO' ? values.descuento_porcentaje : '',
    });
  }

  return (
    <Modal
      open={open}
      title="Registrar merma o producto defectuoso"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="merma-form" loading={mutation.isPending}>
            Registrar merma
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="merma-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <div className={styles.infoBanner}>
          <strong>Regla RN-11:</strong> Stickers vendibles salen a <strong>Precio fijo Bs 1</strong>{' '}
          · Pines y llaveros admiten <strong>Descuento</strong> hasta 80% · Artes dañados solo
          admiten <strong>PERDIDA</strong> (el backend bloquea descuentos con <code>422</code>).
        </div>

        <FormField
          id="mer-diseno-id"
          label="Diseño afectado"
          required
          hint={
            selectedCategory
              ? `Categoría detectada: ${selectedCategory}`
              : 'Escribe para buscar el diseño por título.'
          }
          error={fieldErrors.diseno_id}
        >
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
                    {getCategoriaLabel(d, categoriasById)} · Stock: {formatNumber(d.stock_actual ?? 0)}
                  </div>
                </div>
              )}
              placeholder="Buscar diseño (Sticker, Pin, Arte...)"
            />
          )}
        </FormField>

        <FormGrid>
          <FormField id="mer-cantidad" label="Cantidad" required error={fieldErrors.cantidad}>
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
            id="mer-resolucion"
            label="Resolución"
            required
            error={fieldErrors.tipo_resolucion}
          >
            {(props) => (
              <select
                {...props}
                name="tipo_resolucion"
                value={values.tipo_resolucion}
                onChange={handleChange}
              >
                {RESOLUCIONES_MERMA.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            )}
          </FormField>
        </FormGrid>

        {values.tipo_resolucion === 'DESCUENTO' && (
          <FormField
            id="mer-descuento"
            label="Descuento % (para pines/llaveros)"
            required
            hint="Máximo permitido por RN-11: 80%."
            error={fieldErrors.descuento_porcentaje}
          >
            {(props) => (
              <input
                {...props}
                name="descuento_porcentaje"
                type="number"
                min="1"
                max="100"
                step="1"
                value={values.descuento_porcentaje}
                onChange={handleChange}
                placeholder="Ej. 50"
              />
            )}
          </FormField>
        )}

        <FormField id="mer-motivo" label="Motivo / detalle del defecto" error={fieldErrors.motivo}>
          {(props) => (
            <textarea
              {...props}
              name="motivo"
              rows={2}
              value={values.motivo}
              onChange={handleChange}
              placeholder="Ej. Corte desfasado en laminado o esquina doblada en transporte"
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}