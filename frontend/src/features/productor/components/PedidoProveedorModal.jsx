import { useEffect, useMemo, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatDate } from '../../../shared/utils/formatters';
import { createPedidoProveedor, fetchFeriasLookup } from '../api/productorApi';
import styles from '../styles/Productor.module.css';

const KNOWN_FIELDS = ['feria_id', 'categoria_id', 'cantidad', 'proveedor', 'fecha_pedido', 'notas'];

function todayIsoDate() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

function diffDays(startIso, endIso) {
  if (!startIso || !endIso) return null;
  const start = new Date(`${startIso.slice(0, 10)}T00:00:00`);
  const end = new Date(`${endIso.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return null;
  return Math.round((end.getTime() - start.getTime()) / (1000 * 60 * 60 * 24));
}

export function PedidoProveedorModal({ open, onClose, categorias = [] }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [feriaSearch, setFeriaSearch] = useState('');
  const debouncedFeriaSearch = useDebouncedValue(feriaSearch, 300);

  const [values, setValues] = useState({
    feria_id: '',
    categoria_id: '',
    cantidad: '',
    proveedor: '',
    fecha_pedido: todayIsoDate(),
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setFeriaSearch('');
    setValues({
      feria_id: '',
      categoria_id: categorias[0]?.id ? String(categorias[0].id) : '',
      cantidad: '',
      proveedor: '',
      fecha_pedido: todayIsoDate(),
      notas: '',
    });
    setFieldErrors({});
    setServerError(null);
  }, [open, categorias]);

  const feriasQuery = useQuery({
    queryKey: ['productor', 'ferias-lookup', debouncedFeriaSearch],
    queryFn: ({ signal }) =>
      fetchFeriasLookup({ q: debouncedFeriaSearch, page: 1, page_size: 20 }, { signal }),
    enabled: open,
    placeholderData: keepPreviousData,
  });

  const ferias = feriasQuery.data?.items || [];

  const selectedFeria = useMemo(
    () => ferias.find((f) => String(f.id) === String(values.feria_id)) || null,
    [ferias, values.feria_id],
  );

  const diasRestantes = useMemo(
    () => diffDays(values.fecha_pedido, selectedFeria?.fecha_inicio),
    [values.fecha_pedido, selectedFeria?.fecha_inicio],
  );

  const mutation = useMutation({
    mutationFn: createPedidoProveedor,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['productor', 'pedidos-proveedor'] });
      notify('Pedido a proveedor registrado correctamente.', 'success');
      onClose();
    },
    onError: (err) => {
      // Ante 422 PLAZO_PROVEEDOR_VENCIDO conserva todo el formulario intacto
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
    if (!values.feria_id) errors.feria_id = 'Selecciona la feria destino.';
    if (!values.categoria_id) errors.categoria_id = 'Selecciona una categoría.';
    const cant = Number(values.cantidad);
    if (!Number.isInteger(cant) || cant <= 0) {
      errors.cantidad = 'La cantidad debe ser un entero positivo.';
    }
    if (!values.fecha_pedido) errors.fecha_pedido = 'Indica la fecha del pedido.';

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    mutation.mutate(values);
  }

  return (
    <Modal
      open={open}
      title="Nuevo pedido a proveedor (RN-02)"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="pedido-prov-form" loading={mutation.isPending}>
            Registrar pedido
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="pedido-prov-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <div className={styles.infoBanner}>
          <strong>Plazos mínimos antes de la feria (RN-02):</strong> 30 días para pines y llaveros;
          7 días para artes grandes. El backend rechaza con <code>422</code> pedidos fuera de plazo.
        </div>

        <FormField
          id="ped-feria-search"
          label="Buscar feria por nombre o ciudad"
          hint="Consulta paginada en servidor (máx. 20 resultados)."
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

        <FormField id="ped-feria-id" label="Feria destino" required error={fieldErrors.feria_id}>
          {(props) => (
            <select
              {...props}
              name="feria_id"
              value={values.feria_id}
              onChange={handleChange}
              disabled={feriasQuery.isLoading}
            >
              <option value="">
                {feriasQuery.isLoading ? 'Cargando ferias...' : 'Selecciona una feria...'}
              </option>
              {ferias.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.nombre}
                  {f.fecha_inicio ? ` — Inicia: ${formatDate(f.fecha_inicio)}` : ''}
                  {f.estado ? ` [${f.estado.replaceAll('_', ' ')}]` : ''}
                </option>
              ))}
            </select>
          )}
        </FormField>

        {diasRestantes !== null && (
          <div
            className={`${styles.inlineAlert} ${
              diasRestantes < 7 ? styles.inlineAlertWarning : styles.inlineAlertOk
            }`}
          >
            Anticipación respecto a la feria seleccionada:{' '}
            <strong>{diasRestantes} día(s)</strong>.
          </div>
        )}

        <FormGrid>
          <FormField
            id="ped-categoria"
            label="Categoría solicitada"
            required
            error={fieldErrors.categoria_id}
          >
            {(props) => (
              <select
                {...props}
                name="categoria_id"
                value={values.categoria_id}
                onChange={handleChange}
              >
                <option value="">Selecciona categoría...</option>
                {categorias.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.nombre}
                  </option>
                ))}
              </select>
            )}
          </FormField>

          <FormField id="ped-cantidad" label="Cantidad" required error={fieldErrors.cantidad}>
            {(props) => (
              <input
                {...props}
                name="cantidad"
                type="number"
                min="1"
                step="1"
                value={values.cantidad}
                onChange={handleChange}
                placeholder="Ej. 50"
              />
            )}
          </FormField>
        </FormGrid>

        <FormGrid>
          <FormField
            id="ped-fecha"
            label="Fecha de pedido"
            required
            error={fieldErrors.fecha_pedido}
          >
            {(props) => (
              <input
                {...props}
                name="fecha_pedido"
                type="date"
                value={values.fecha_pedido}
                onChange={handleChange}
              />
            )}
          </FormField>

          <FormField id="ped-proveedor" label="Proveedor (opcional)" error={fieldErrors.proveedor}>
            {(props) => (
              <input
                {...props}
                name="proveedor"
                type="text"
                maxLength={120}
                value={values.proveedor}
                onChange={handleChange}
                placeholder="Ej. Imprenta Láser SCZ"
              />
            )}
          </FormField>
        </FormGrid>

        <FormField id="ped-notas" label="Notas (opcional)" error={fieldErrors.notas}>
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