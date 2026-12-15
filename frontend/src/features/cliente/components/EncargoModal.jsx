import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { createEncargo } from '../api/clienteApi';
import styles from '../styles/Cliente.module.css';

const KNOWN_FIELDS = ['titulo', 'descripcion', 'etiqueta_contenido', 'diseno_id', 'notas'];

const ETIQUETAS_CONTENIDO = [
  { value: 'APTO', label: 'Apto para todo público' },
  { value: 'FANART', label: 'Fanart / cultura pop' },
  { value: 'ORIGINAL', label: 'Personaje original' },
  { value: 'NSFW', label: 'NSFW (restringido por RN-12)' },
  { value: 'IMPUDICO', label: 'Impúdico (restringido por RN-12)' },
  { value: 'VIOLENTO', label: 'Violento (restringido por RN-12)' },
];

const ETIQUETAS_PROHIBIDAS = new Set(['NSFW', 'IMPUDICO', 'VIOLENTO']);

function validateEncargo(values) {
  const errors = {};
  if (values.descripcion.trim().length < 10) {
    errors.descripcion = 'Describe tu encargo con al menos 10 caracteres.';
  }
  if (!values.etiqueta_contenido) {
    errors.etiqueta_contenido = 'Selecciona una clasificación de contenido.';
  } else if (ETIQUETAS_PROHIBIDAS.has(values.etiqueta_contenido)) {
    errors.etiqueta_contenido =
      'El artista no acepta contenido NSFW, impúdico o violento (RN-12).';
  }
  if (values.diseno_id !== '' && (!Number.isInteger(Number(values.diseno_id)) || Number(values.diseno_id) <= 0)) {
    errors.diseno_id = 'Si indicas un diseño base, debe ser un ID válido.';
  }
  return errors;
}

export function EncargoModal({ open, onClose, initialDiseno = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [values, setValues] = useState({
    titulo: '',
    descripcion: '',
    etiqueta_contenido: 'APTO',
    diseno_id: initialDiseno?.id ? String(initialDiseno.id) : '',
    notas: '',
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
    mutationFn: createEncargo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cliente', 'encargos'] });
      notify('Encargo enviado al productor correctamente.', 'success');
      setValues({
        titulo: '',
        descripcion: '',
        etiqueta_contenido: 'APTO',
        diseno_id: '',
        notas: '',
      });
      onClose();
    },
    onError: (err) => {
      // Ante 422 CONTENIDO_NO_APTO u otro 400/422, conserva intactos todos los campos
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
    const errors = validateEncargo(values);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    mutation.mutate(values);
  }

  return (
    <Modal
      open={open}
      title="Solicitar encargo personalizado"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="encargo-form" loading={mutation.isPending}>
            Enviar encargo
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="encargo-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormGrid>
          <FormField
            id="enc-titulo"
            label="Título corto (opcional)"
            error={fieldErrors.titulo}
          >
            {(props) => (
              <input
                {...props}
                name="titulo"
                type="text"
                maxLength={120}
                value={values.titulo}
                onChange={handleChange}
                placeholder="Ej. Llavero gatito espacial"
              />
            )}
          </FormField>

          <FormField
            id="enc-etiqueta"
            label="Clasificación de contenido"
            required
            error={fieldErrors.etiqueta_contenido}
          >
            {(props) => (
              <select
                {...props}
                name="etiqueta_contenido"
                value={values.etiqueta_contenido}
                onChange={handleChange}
              >
                {ETIQUETAS_CONTENIDO.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            )}
          </FormField>
        </FormGrid>

        <FormField
          id="enc-descripcion"
          label="Descripción del pedido"
          required
          hint="Indica personaje, colores, formato deseado y detalles clave."
          error={fieldErrors.descripcion}
        >
          {(props) => (
            <textarea
              {...props}
              name="descripcion"
              rows={4}
              value={values.descripcion}
              onChange={handleChange}
            />
          )}
        </FormField>

        <FormField
          id="enc-diseno-id"
          label="Diseño base de referencia (ID opcional)"
          hint={initialDiseno?.titulo ? `Referencia: ${initialDiseno.titulo}` : undefined}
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
              placeholder="Opcional"
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}