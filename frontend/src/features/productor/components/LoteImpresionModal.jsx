import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AsyncCombobox, Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatNumber } from '../../../shared/utils/formatters';
import { createLoteImpresion, fetchDisenos } from '../api/productorApi';
import styles from '../styles/Productor.module.css';

const KNOWN_FIELDS = ['diseno_id', 'cantidad', 'notas'];
const MAX_LOTE_BY_TIPO = { REGULAR: 9, FAVORITO: 30 };

export function LoteImpresionModal({ open, onClose, initialDiseno = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [pickedDiseno, setPickedDiseno] = useState(null);
  const [values, setValues] = useState({
    diseno_id: '',
    cantidad: '',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setPickedDiseno(null);
    setValues({
      diseno_id: initialDiseno?.id ? String(initialDiseno.id) : '',
      cantidad: '',
      notas: '',
    });
    setFieldErrors({});
    setServerError(null);
  }, [open, initialDiseno]);

  const selectedDiseno = initialDiseno?.id ? initialDiseno : pickedDiseno;
  const selectedTipo = (selectedDiseno?.tipo || selectedDiseno?.clasificacion || '').toUpperCase();
  const maxSugerido = MAX_LOTE_BY_TIPO[selectedTipo] || null;

  const mutation = useMutation({
    mutationFn: createLoteImpresion,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['productor', 'lotes'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'alertas'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Lote de impresión registrado y stock actualizado.', 'success');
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
    const disenoId = Number(values.diseno_id);
    const cantidad = Number(values.cantidad);

    if (!Number.isInteger(disenoId) || disenoId <= 0) {
      errors.diseno_id = 'Busca y selecciona un diseño.';
    }
    if (!Number.isInteger(cantidad) || cantidad <= 0) {
      errors.cantidad = 'La cantidad del lote debe ser un entero positivo.';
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
        initialDiseno?.titulo
          ? `Registrar lote · ${initialDiseno.titulo}`
          : 'Nuevo lote de impresión casera'
      }
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="lote-form" loading={mutation.isPending}>
            Registrar lote
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="lote-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        {initialDiseno?.id ? (
          <div className={styles.infoBanner}>
            <strong>Diseño seleccionado:</strong> {initialDiseno.titulo} (#{initialDiseno.id}) ·{' '}
            Stock actual: <strong>{initialDiseno.stock_actual ?? '—'}</strong> / Mínimo:{' '}
            <strong>{initialDiseno.stock_minimo ?? '—'}</strong>
          </div>
        ) : (
          <FormField id="lote-diseno-id" label="Diseño" required error={fieldErrors.diseno_id}>
            {(props) => (
              <AsyncCombobox
                {...props}
                enabled={open}
                queryKey={['productor', 'disenos-lookup']}
                fetchOptions={async ({ q, signal }) => {
                  const res = await fetchDisenos({ q, page: 1, page_size: 20 }, { signal });
                  return res.items;
                }}
                value={values.diseno_id}
                selectedLabel={
                  pickedDiseno ? `${pickedDiseno.titulo} (#${pickedDiseno.id})` : ''
                }
                onSelect={(d) => {
                  setPickedDiseno(d);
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
                      {d.tipo || d.clasificacion || 'REGULAR'} · Stock:{' '}
                      {formatNumber(d.stock_actual ?? 0)}
                    </div>
                  </div>
                )}
                placeholder="Buscar diseño por título..."
              />
            )}
          </FormField>
        )}

        <FormGrid>
          <FormField
            id="lote-cantidad"
            label="Cantidad a imprimir"
            required
            hint={
              maxSugerido
                ? `Límite RN-07 para ${selectedTipo}: máximo ${maxSugerido} unidades por lote.`
                : 'Límite RN-07: REGULAR máx. 9 · FAVORITO máx. 30.'
            }
            error={fieldErrors.cantidad}
          >
            {(props) => (
              <input
                {...props}
                name="cantidad"
                type="number"
                min="1"
                step="1"
                value={values.cantidad}
                onChange={handleChange}
                placeholder={maxSugerido ? `1 a ${maxSugerido}` : 'Ej. 9'}
              />
            )}
          </FormField>

          <FormField id="lote-notas" label="Observación (opcional)" error={fieldErrors.notas}>
            {(props) => (
              <input
                {...props}
                name="notas"
                type="text"
                maxLength={200}
                value={values.notas}
                onChange={handleChange}
                placeholder="Ej. Reposición papel holográfico"
              />
            )}
          </FormField>
        </FormGrid>
      </form>
    </Modal>
  );
}