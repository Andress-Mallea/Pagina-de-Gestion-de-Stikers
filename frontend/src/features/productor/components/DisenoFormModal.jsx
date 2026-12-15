import { useEffect, useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, FormGrid, ImageThumbnail, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatCurrency } from '../../../shared/utils/formatters';
import {
  ACCEPTED_IMAGE_TYPES,
  extractImageUrl,
  validateImageFile,
} from '../../../shared/utils/media';
import { createDiseno, updateDiseno } from '../api/productorApi';
import styles from '../styles/Productor.module.css';

const KNOWN_FIELDS = [
  'titulo',
  'categoria_id',
  'tipo',
  'stock_minimo',
  'stock_actual',
  'descripcion',
  'imagen',
];

const DEFAULT_MIN_STOCK_BY_TIPO = {
  REGULAR: '6',
  FAVORITO: '9',
};

function validateDiseno(values, imagenFile, isEdit) {
  const errors = {};
  if (values.titulo.trim().length < 2) {
    errors.titulo = 'Ingresa un título de al menos 2 caracteres.';
  }
  if (!values.categoria_id) {
    errors.categoria_id = 'Selecciona una categoría de producto.';
  }
  if (!['REGULAR', 'FAVORITO'].includes(values.tipo)) {
    errors.tipo = 'Selecciona REGULAR o FAVORITO.';
  }
  const stockMin = Number(values.stock_minimo);
  if (!Number.isInteger(stockMin) || stockMin < 0) {
    errors.stock_minimo = 'El stock mínimo debe ser un entero mayor o igual a 0.';
  }
  if (!isEdit && values.stock_actual !== '') {
    const stockAct = Number(values.stock_actual);
    if (!Number.isInteger(stockAct) || stockAct < 0) {
      errors.stock_actual = 'El stock inicial debe ser un entero mayor o igual a 0.';
    }
  }
  if (!isEdit && !imagenFile) {
    errors.imagen = 'Debes subir la imagen del diseño para registrarlo.';
  } else if (imagenFile) {
    const fileErr = validateImageFile(imagenFile);
    if (fileErr) errors.imagen = fileErr;
  }
  return errors;
}

export function DisenoFormModal({ open, onClose, diseno = null, categorias = [] }) {
  const isEdit = Boolean(diseno?.id);
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const fileInputRef = useRef(null);

  const [values, setValues] = useState({
    titulo: '',
    categoria_id: '',
    tipo: 'REGULAR',
    stock_minimo: '6',
    stock_actual: '0',
    descripcion: '',
  });
  const [imagenFile, setImagenFile] = useState(null);
  const [localPreviewUrl, setLocalPreviewUrl] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;

    if (diseno?.id) {
      const tipo = (diseno.tipo || diseno.clasificacion || 'REGULAR').toUpperCase();
      setValues({
        titulo: diseno.titulo || diseno.nombre || '',
        categoria_id: String(diseno.categoria_id ?? diseno.categoria?.id ?? ''),
        tipo: tipo === 'FAVORITO' ? 'FAVORITO' : 'REGULAR',
        stock_minimo: String(diseno.stock_minimo ?? DEFAULT_MIN_STOCK_BY_TIPO[tipo] ?? 6),
        stock_actual: String(diseno.stock_actual ?? 0),
        descripcion: diseno.descripcion || '',
      });
    } else {
      setValues({
        titulo: '',
        categoria_id: categorias[0]?.id ? String(categorias[0].id) : '',
        tipo: 'REGULAR',
        stock_minimo: '6',
        stock_actual: '0',
        descripcion: '',
      });
    }
    setImagenFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    setFieldErrors({});
    setServerError(null);
  }, [open, diseno, categorias]);

  // Limpieza obligatoria del ObjectURL para evitar fugas de memoria durante jornadas largas
  useEffect(() => {
    if (!imagenFile) {
      setLocalPreviewUrl(null);
      return undefined;
    }
    const url = URL.createObjectURL(imagenFile);
    setLocalPreviewUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [imagenFile]);

  const mutation = useMutation({
    mutationFn: (payload) => (isEdit ? updateDiseno(diseno.id, payload) : createDiseno(payload)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['productor', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'alertas'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify(isEdit ? 'Diseño actualizado correctamente.' : 'Diseño creado correctamente.', 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { clasificacion: 'tipo', imagen_url: 'imagen' },
      });
    },
  });

  function handleChange(event) {
    const { name, value } = event.target;
    setValues((prev) => {
      const next = { ...prev, [name]: value };
      if (name === 'tipo' && !isEdit && (prev.stock_minimo === '6' || prev.stock_minimo === '9')) {
        next.stock_minimo = DEFAULT_MIN_STOCK_BY_TIPO[value] || '6';
      }
      return next;
    });
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: undefined }));
    }
    if (serverError) setServerError(null);
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0] || null;
    if (!file) {
      setImagenFile(null);
      return;
    }
    const err = validateImageFile(file);
    if (err) {
      setImagenFile(null);
      setFieldErrors((prev) => ({ ...prev, imagen: err }));
      return;
    }
    setImagenFile(file);
    setFieldErrors((prev) => ({ ...prev, imagen: undefined }));
    if (serverError) setServerError(null);
  }

  function handleSubmit(event) {
    event.preventDefault();
    const errors = validateDiseno(values, imagenFile, isEdit);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    mutation.mutate({ ...values, imagen: imagenFile });
  }

  const currentRemoteImage = isEdit ? extractImageUrl(diseno) : null;
  const previewSrc = localPreviewUrl || currentRemoteImage;

  return (
    <Modal
      open={open}
      title={isEdit ? `Editar diseño #${diseno.id}` : 'Nuevo diseño'}
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="diseno-form" loading={mutation.isPending}>
            {isEdit ? 'Guardar cambios' : 'Crear diseño'}
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="diseno-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField id="dis-titulo" label="Título del diseño" required error={fieldErrors.titulo}>
          {(props) => (
            <input
              {...props}
              name="titulo"
              type="text"
              maxLength={140}
              value={values.titulo}
              onChange={handleChange}
              placeholder="Ej. Capibara tomando mate"
            />
          )}
        </FormField>

        <FormField
          id="dis-imagen"
          label={isEdit ? 'Imagen del diseño (opcional al editar)' : 'Imagen del diseño'}
          required={!isEdit}
          hint="Formatos JPG, PNG o WebP (máx. 5 MB). Se mostrará en el catálogo de clientes y en Mis Diseños."
          error={fieldErrors.imagen}
        >
          {(props) => (
            <div className={styles.imageUploadRow}>
              <ImageThumbnail
                src={previewSrc}
                alt={values.titulo || 'Vista previa del diseño'}
                size="lg"
              />
              <div style={{ flex: 1 }}>
                <input
                  {...props}
                  ref={fileInputRef}
                  type="file"
                  accept={ACCEPTED_IMAGE_TYPES.join(',')}
                  onChange={handleFileChange}
                />
                {imagenFile && (
                  <p style={{ margin: '6px 0 0', fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    Archivo seleccionado: <strong>{imagenFile.name}</strong>
                  </p>
                )}
              </div>
            </div>
          )}
        </FormField>

        <FormGrid>
          <FormField
            id="dis-categoria"
            label="Categoría"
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
                    {cat.nombre} ({formatCurrency(cat.precio_unitario)})
                  </option>
                ))}
              </select>
            )}
          </FormField>

          <FormField
            id="dis-tipo"
            label="Clasificación (RN-07)"
            required
            hint="REGULAR: mín. 6 / máx. lote 9 · FAVORITO: mín. 9 / máx. lote 30."
            error={fieldErrors.tipo}
          >
            {(props) => (
              <select {...props} name="tipo" value={values.tipo} onChange={handleChange}>
                <option value="REGULAR">Regular</option>
                <option value="FAVORITO">Favorito</option>
              </select>
            )}
          </FormField>
        </FormGrid>

        <FormGrid>
          <FormField
            id="dis-stock-min"
            label="Stock mínimo de alerta"
            required
            error={fieldErrors.stock_minimo}
          >
            {(props) => (
              <input
                {...props}
                name="stock_minimo"
                type="number"
                min="0"
                step="1"
                value={values.stock_minimo}
                onChange={handleChange}
              />
            )}
          </FormField>

          {!isEdit && (
            <FormField
              id="dis-stock-inicial"
              label="Stock inicial"
              hint="Usa Lotes de Impresión para registrar producción posterior."
              error={fieldErrors.stock_actual}
            >
              {(props) => (
                <input
                  {...props}
                  name="stock_actual"
                  type="number"
                  min="0"
                  step="1"
                  value={values.stock_actual}
                  onChange={handleChange}
                />
              )}
            </FormField>
          )}
        </FormGrid>

        <FormField
          id="dis-descripcion"
          label="Notas / descripción (opcional)"
          error={fieldErrors.descripcion}
        >
          {(props) => (
            <textarea
              {...props}
              name="descripcion"
              rows={3}
              value={values.descripcion}
              onChange={handleChange}
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}