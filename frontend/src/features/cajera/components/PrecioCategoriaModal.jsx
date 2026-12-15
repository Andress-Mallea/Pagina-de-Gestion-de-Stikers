import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { updateCategoriaPrecio } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

export function PrecioCategoriaModal({ categoria, onClose }) {
  const open = Boolean(categoria?.id);
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [precio, setPrecio] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open || !categoria) return;
    setPrecio(
      categoria.precio_unitario !== undefined && categoria.precio_unitario !== null
        ? String(categoria.precio_unitario)
        : '',
    );
    setFieldErrors({});
    setServerError(null);
  }, [open, categoria]);

  const mutation = useMutation({
    mutationFn: (nextPrice) => updateCategoriaPrecio(categoria.id, nextPrice),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categorias'] });
      queryClient.invalidateQueries({ queryKey: ['catalogo'] });
      notify(`Tarifa de "${categoria.nombre}" actualizada en el POS y catálogo.`, 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: ['precio_unitario'],
      });
    },
  });

  function handleSubmit(event) {
    event.preventDefault();
    const num = Number(precio);
    if (precio === '' || !Number.isFinite(num) || num <= 0) {
      setFieldErrors({ precio_unitario: 'Ingresa un precio unitario mayor a 0.' });
      return;
    }
    mutation.mutate(num);
  }

  return (
    <Modal
      open={open}
      title={categoria ? `Actualizar precio · ${categoria.nombre}` : 'Actualizar precio'}
      size="sm"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="precio-cat-form" loading={mutation.isPending}>
            Guardar tarifa
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="precio-cat-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField
          id="cat-precio-input"
          label="Nuevo precio unitario (Bs)"
          required
          hint="Se aplicará de inmediato en el POS y en el catálogo sin reiniciar el sistema."
          error={fieldErrors.precio_unitario}
        >
          {(props) => (
            <input
              {...props}
              type="number"
              min="0.5"
              step="0.5"
              value={precio}
              onChange={(e) => {
                setPrecio(e.target.value);
                setFieldErrors({});
                if (serverError) setServerError(null);
              }}
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}