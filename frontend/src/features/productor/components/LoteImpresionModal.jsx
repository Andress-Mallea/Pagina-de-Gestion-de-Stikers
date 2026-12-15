import { useEffect, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { createLoteImpresion, fetchDisenos } from '../api/productorApi';
import styles from '../styles/Productor.module.css';

const KNOWN_FIELDS = ['diseno_id', 'cantidad', 'notas'];
const MAX_LOTE_BY_TIPO = { REGULAR: 9, FAVORITO: 30 };

export function LoteImpresionModal({ open, onClose, initialDiseno = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [disenoSearch, setDisenoSearch] = useState('');
  const debouncedSearch = useDebouncedValue(disenoSearch, 300);

  const [values, setValues] = useState({
    diseno_id: '',
    cantidad: '',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setValues({
      diseno_id: initialDiseno?.id ? String(initialDiseno.id) : '',
      cantidad: '',
      notas: '',
    });
    setDisenoSearch('');
    setFieldErrors({});
    setServerError(null);
  }, [open, initialDiseno]);

  const disenosQuery = useQuery({
    queryKey: ['productor', 'disenos-lookup', debouncedSearch],
    queryFn: ({ signal }) =>
      fetchDisenos({ q: debouncedSearch, page: 1, page_size: 20 }, { signal }),
    enabled: open && !initialDiseno?.id,
    placeholderData: keepPreviousData,
  });

  const disenos = disenosQuery.data?.items || [];
  const selectedDiseno =
    initialDiseno?.id
      ? initialDiseno
      : disenos.find((d) => String(d.id) === String(values.diseno_id)) || null;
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
      // Ante 422 LOTE_FUERA_DE_LIMITE conserva todos los datos escritos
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
      errors.diseno_id = 'Selecciona un diseño válido.';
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
          <>
            <FormField
              id="lote-diseno-search"
              label="Buscar diseño por título"
              hint="Búsqueda paginada en servidor (máx. 20 coincidencias)."
            >
              {(props) => (
                <input
                  {...props}
                  type="search"
                  value={disenoSearch}
                  onChange={(e) => setDisenoSearch(e.target.value)}
                  placeholder="Escribe para filtrar diseños..."
                />
              )}
            </FormField>

            <FormField id="lote-diseno-id" label="Diseño" required error={fieldErrors.diseno_id}>
              {(props) => (
                <select
                  {...props}
                  name="diseno_id"
                  value={values.diseno_id}
                  onChange={handleChange}
                  disabled={disenosQuery.isLoading}
                >
                  <option value="">
                    {disenosQuery.isLoading ? 'Buscando diseños...' : 'Selecciona un diseño...'}
                  </option>
                  {disenos.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.titulo} (#{d.id}) · {d.tipo || d.clasificacion || 'REGULAR'} · Stock:{' '}
                      {d.stock_actual ?? 0}
                    </option>
                  ))}
                </select>
              )}
            </FormField>
          </>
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