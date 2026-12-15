import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AsyncCombobox, Button, FormAlert, FormField, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatNumber } from '../../../shared/utils/formatters';
import { createConteoInicial, fetchDisenosLookup } from '../api/inventarioApi';
import styles from '../styles/Inventario.module.css';

const KNOWN_FIELDS = ['diseno_id', 'cantidad_inicial', 'notas'];

export function ConteoInicialModal({ open, onClose, feria }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [selectedDiseno, setSelectedDiseno] = useState(null);
  const [values, setValues] = useState({
    diseno_id: '',
    cantidad_inicial: '',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setSelectedDiseno(null);
    setValues({ diseno_id: '', cantidad_inicial: '', notas: '' });
    setFieldErrors({});
    setServerError(null);
  }, [open, feria?.id]);

  const mutation = useMutation({
    mutationFn: (payload) => createConteoInicial(feria.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inventario', 'conteos'] });
      notify('Conteo pre-feria registrado correctamente.', 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { stock_inicial: 'cantidad_inicial' },
      });
    },
  });

  function handleSelectDiseno(diseno) {
    setSelectedDiseno(diseno);
    setValues((prev) => ({
      ...prev,
      diseno_id: diseno ? String(diseno.id) : '',
      // Prellena con el stock actual del producto; el usuario puede editarlo libremente
      cantidad_inicial:
        diseno && diseno.stock_actual !== undefined && diseno.stock_actual !== null
          ? String(diseno.stock_actual)
          : '',
    }));
    setFieldErrors((prev) => ({
      ...prev,
      diseno_id: undefined,
      cantidad_inicial: undefined,
    }));
    if (serverError) setServerError(null);
  }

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
    const inicial = Number(values.cantidad_inicial);

    if (!Number.isInteger(disenoId) || disenoId <= 0) {
      errors.diseno_id = 'Busca y selecciona un diseño.';
    }
    if (values.cantidad_inicial === '' || !Number.isInteger(inicial) || inicial < 0) {
      errors.cantidad_inicial = 'Ingresa una cantidad inicial entera (≥ 0).';
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    mutation.mutate(values);
  }

  const stockActual =
    selectedDiseno && selectedDiseno.stock_actual !== undefined
      ? Number(selectedDiseno.stock_actual)
      : null;

  return (
    <Modal
      open={open}
      title={feria ? `Registrar conteo pre-feria · ${feria.nombre}` : 'Conteo pre-feria'}
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="conteo-inicial-form" loading={mutation.isPending}>
            Guardar conteo inicial
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form
        id="conteo-inicial-form"
        className={styles.formStack}
        onSubmit={handleSubmit}
        noValidate
      >
        <FormField
          id="cnt-diseno-id"
          label="Diseño"
          required
          hint="Escribe para buscar entre todos los diseños y elige una opción."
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
              onSelect={handleSelectDiseno}
              getOptionLabel={(d) => `${d.titulo} (#${d.id})`}
              renderOption={(d) => (
                <div>
                  <strong>{d.titulo}</strong>{' '}
                  <span className={styles.mono} style={{ color: 'var(--color-text-muted)' }}>
                    #{d.id}
                  </span>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    Stock actual: {formatNumber(d.stock_actual ?? 0)}
                  </div>
                </div>
              )}
              placeholder="Buscar diseño por título..."
              emptyMessage="No se encontraron diseños con ese texto."
            />
          )}
        </FormField>

        <FormField
          id="cnt-inicial"
          label="Cantidad llevada (inicial)"
          required
          hint={
            stockActual !== null
              ? `Prellenado con el stock actual (${formatNumber(stockActual)}). Puedes editarlo si llevarás menos unidades.`
              : 'Al elegir un diseño se prellenará con su stock actual (editable).'
          }
          error={fieldErrors.cantidad_inicial}
        >
          {(props) => (
            <input
              {...props}
              name="cantidad_inicial"
              type="number"
              min="0"
              step="1"
              value={values.cantidad_inicial}
              onChange={handleChange}
              placeholder="Ej. 20"
            />
          )}
        </FormField>

        <FormField id="cnt-notas" label="Observaciones (opcional)" error={fieldErrors.notas}>
          {(props) => (
            <input
              {...props}
              name="notas"
              type="text"
              maxLength={200}
              value={values.notas}
              onChange={handleChange}
              placeholder="Ej. Carpeta 1 de stickers"
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}