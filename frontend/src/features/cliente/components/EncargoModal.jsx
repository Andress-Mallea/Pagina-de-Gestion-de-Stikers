import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  AsyncCombobox,
  Button,
  FormAlert,
  FormField,
  FormGrid,
  ImageThumbnail,
  Modal,
  useToast,
} from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { extractImageUrl } from '../../../shared/utils/media';
import { createEncargo, fetchCatalogo } from '../api/clienteApi';
import styles from '../styles/Cliente.module.css';

const KNOWN_FIELDS = [
  'tipo_encargo',
  'titulo',
  'descripcion',
  'etiqueta_contenido',
  'diseno_id',
  'cantidad',
  'notas',
];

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
  const cantidad = Number(values.cantidad);
  if (!Number.isInteger(cantidad) || cantidad < 1 || cantidad > 50) {
    errors.cantidad = 'La cantidad debe ser un entero entre 1 y 50.';
  }

  if (values.tipo_encargo === 'EXISTENTE') {
    const disenoId = Number(values.diseno_id);
    if (!Number.isInteger(disenoId) || disenoId <= 0) {
      errors.diseno_id = 'Busca y selecciona un diseño existente del catálogo.';
    }
    return errors;
  }

  // Modalidad NUEVO (diseño personalizado)
  if (values.descripcion.trim().length < 10) {
    errors.descripcion = 'Describe tu diseño personalizado con al menos 10 caracteres.';
  }
  if (!values.etiqueta_contenido) {
    errors.etiqueta_contenido = 'Selecciona una clasificación de contenido.';
  } else if (ETIQUETAS_PROHIBIDAS.has(values.etiqueta_contenido)) {
    errors.etiqueta_contenido =
      'El artista no acepta contenido NSFW, impúdico o violento (RN-12).';
  }
  return errors;
}

export function EncargoModal({ open, onClose, initialDiseno = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [selectedDiseno, setSelectedDiseno] = useState(null);
  const [values, setValues] = useState({
    tipo_encargo: 'NUEVO',
    titulo: '',
    descripcion: '',
    etiqueta_contenido: 'APTO',
    diseno_id: '',
    cantidad: '1',
    notas: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;

    if (initialDiseno?.id) {
      setSelectedDiseno(initialDiseno);
      setValues({
        tipo_encargo: 'EXISTENTE',
        titulo: '',
        descripcion: '',
        etiqueta_contenido: 'APTO',
        diseno_id: String(initialDiseno.id),
        cantidad: '1',
        notas: '',
      });
    } else {
      setSelectedDiseno(null);
      setValues({
        tipo_encargo: 'NUEVO',
        titulo: '',
        descripcion: '',
        etiqueta_contenido: 'APTO',
        diseno_id: '',
        cantidad: '1',
        notas: '',
      });
    }
    setFieldErrors({});
    setServerError(null);
  }, [open, initialDiseno]);

  const mutation = useMutation({
    mutationFn: createEncargo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cliente', 'encargos'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify('Encargo enviado al productor correctamente.', 'success');
      onClose();
    },
    onError: (err) => {
      // Ante 400/422 (ej. CONTENIDO_NO_APTO) preserva intacto lo escrito por el usuario
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
      });
    },
  });

  function handleModeChange(nextMode) {
    setValues((prev) => ({
      ...prev,
      tipo_encargo: nextMode,
      ...(nextMode === 'NUEVO' ? { diseno_id: '' } : {}),
    }));
    if (nextMode === 'NUEVO') {
      setSelectedDiseno(null);
    }
    setFieldErrors({});
    setServerError(null);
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
    const errors = validateEncargo(values);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    if (values.tipo_encargo === 'EXISTENTE') {
      const disenoTitulo = selectedDiseno?.titulo || `Diseño #${values.diseno_id}`;
      const baseDesc = `Encargo de diseño existente: ${disenoTitulo} (×${values.cantidad})`;
      const fullDesc = values.notas.trim() ? `${baseDesc}. ${values.notas.trim()}` : baseDesc;

      mutation.mutate({
        tipo_encargo: 'EXISTENTE',
        titulo: disenoTitulo,
        diseno_id: values.diseno_id,
        cantidad: values.cantidad,
        etiqueta_contenido: 'APTO',
        descripcion: fullDesc,
        notas: values.notas,
      });
      return;
    }

    mutation.mutate({
      tipo_encargo: 'NUEVO',
      titulo: values.titulo,
      descripcion: values.descripcion,
      etiqueta_contenido: values.etiqueta_contenido,
      cantidad: values.cantidad,
      notas: values.notas,
    });
  }

  const isExistente = values.tipo_encargo === 'EXISTENTE';

  return (
    <Modal
      open={open}
      title={
        isExistente && selectedDiseno?.titulo
          ? `Encargar diseño: ${selectedDiseno.titulo}`
          : 'Solicitar encargo'
      }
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
        <fieldset className={styles.modeFieldset}>
          <legend className={styles.modeLegend}>¿Qué tipo de encargo deseas hacer?</legend>
          <div className={styles.modeGrid}>
            <label
              className={`${styles.modeCard} ${isExistente ? styles.modeCardActive : ''}`}
              htmlFor="enc-mode-existente"
            >
              <input
                id="enc-mode-existente"
                type="radio"
                name="tipo_encargo"
                value="EXISTENTE"
                checked={isExistente}
                onChange={() => handleModeChange('EXISTENTE')}
              />
              <span>
                <strong>Diseño del catálogo</strong>
                <span className={styles.modeHint}>
                  Elige un sticker o arte que ya existe en el sistema.
                </span>
              </span>
            </label>

            <label
              className={`${styles.modeCard} ${!isExistente ? styles.modeCardActive : ''}`}
              htmlFor="enc-mode-nuevo"
            >
              <input
                id="enc-mode-nuevo"
                type="radio"
                name="tipo_encargo"
                value="NUEVO"
                checked={!isExistente}
                onChange={() => handleModeChange('NUEVO')}
              />
              <span>
                <strong>Diseño nuevo personalizado</strong>
                <span className={styles.modeHint}>
                  Describe una idea o personaje desde cero para el artista.
                </span>
              </span>
            </label>
          </div>
        </fieldset>

        {isExistente ? (
          <>
            <FormField
              id="enc-diseno-combobox"
              label="Diseño del catálogo"
              required
              hint="Busca por nombre entre los diseños existentes."
              error={fieldErrors.diseno_id}
            >
              {(props) => (
                <AsyncCombobox
                  {...props}
                  enabled={open && isExistente}
                  queryKey={['cliente', 'catalogo-encargo-lookup']}
                  fetchOptions={async ({ q, signal }) => {
                    const res = await fetchCatalogo({ q, page: 1, page_size: 20 }, { signal });
                    return res.items;
                  }}
                  value={values.diseno_id}
                  selectedLabel={
                    selectedDiseno
                      ? `${selectedDiseno.titulo || selectedDiseno.nombre} (#${selectedDiseno.id})`
                      : ''
                  }
                  onSelect={(item) => {
                    setSelectedDiseno(item);
                    setValues((prev) => ({
                      ...prev,
                      diseno_id: item ? String(item.id) : '',
                    }));
                    setFieldErrors((prev) => ({ ...prev, diseno_id: undefined }));
                    if (serverError) setServerError(null);
                  }}
                  getOptionLabel={(d) => `${d.titulo || d.nombre} (#${d.id})`}
                  renderOption={(d) => (
                    <div className={styles.optionWithThumb}>
                      <ImageThumbnail
                        src={extractImageUrl(d)}
                        alt={d.titulo || `Diseño #${d.id}`}
                        size="sm"
                      />
                      <div>
                        <strong>{d.titulo || d.nombre}</strong>
                        <div style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)' }}>
                          {d.categoria_nombre || d.categoria?.nombre || 'Catálogo'} · #{d.id}
                        </div>
                      </div>
                    </div>
                  )}
                  placeholder="Buscar diseño del catálogo..."
                  emptyMessage="No encontramos diseños con ese nombre."
                />
              )}
            </FormField>

            {selectedDiseno && (
              <div className={styles.selectedPreviewCard}>
                <ImageThumbnail
                  src={extractImageUrl(selectedDiseno)}
                  alt={selectedDiseno.titulo || `Diseño #${selectedDiseno.id}`}
                  size="md"
                />
                <div>
                  <strong>{selectedDiseno.titulo || selectedDiseno.nombre}</strong>
                  <div style={{ fontSize: '0.84rem', color: 'var(--color-text-muted)' }}>
                    {selectedDiseno.categoria_nombre || selectedDiseno.categoria?.nombre || 'Diseño del catálogo'}{' '}
                    · <span className={styles.mono}>#{selectedDiseno.id}</span>
                  </div>
                </div>
              </div>
            )}

            <FormGrid>
              <FormField id="enc-cantidad-ex" label="Cantidad" required error={fieldErrors.cantidad}>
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

              <FormField
                id="enc-notas-ex"
                label="Notas adicionales (opcional)"
                error={fieldErrors.notas}
              >
                {(props) => (
                  <input
                    {...props}
                    name="notas"
                    type="text"
                    maxLength={250}
                    value={values.notas}
                    onChange={handleChange}
                    placeholder="Ej. Acabado holográfico o entrega en próxima feria"
                  />
                )}
              </FormField>
            </FormGrid>
          </>
        ) : (
          <>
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
              label="Descripción del diseño personalizado"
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

            <FormField id="enc-cantidad-nv" label="Cantidad" required error={fieldErrors.cantidad}>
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
          </>
        )}
      </form>
    </Modal>
  );
}