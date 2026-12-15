import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { updateEncargoEstado } from '../api/productorApi';
import styles from '../styles/Productor.module.css';

const ACTION_CONFIG = {
  ACEPTADO: {
    title: 'Aceptar encargo',
    buttonLabel: 'Confirmar aceptación',
    variant: 'primary',
    description:
      'Si el encargo está asociado a un diseño base, al aceptarlo se reservará stock automáticamente (RN-12).',
  },
  RECHAZADO: {
    title: 'Rechazar encargo',
    buttonLabel: 'Rechazar encargo',
    variant: 'danger',
    description:
      'El encargo quedará rechazado (p. ej. por restricciones de contenido o disponibilidad).',
  },
  ENTREGADO: {
    title: 'Marcar encargo como entregado',
    buttonLabel: 'Confirmar entrega',
    variant: 'primary',
    description: 'Confirma que el cliente retiró la pieza terminada.',
  },
};

export function EncargoAccionModal({ target, onClose }) {
  // target: { encargo, nextEstado } | null
  const open = Boolean(target?.encargo?.id);
  const nextEstado = target?.nextEstado || 'ACEPTADO';
  const cfg = ACTION_CONFIG[nextEstado] || ACTION_CONFIG.ACEPTADO;

  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [disenoId, setDisenoId] = useState('');
  const [motivo, setMotivo] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setDisenoId(target?.encargo?.diseno_id ? String(target.encargo.diseno_id) : '');
    setMotivo('');
    setFieldErrors({});
    setServerError(null);
  }, [open, target]);

  const mutation = useMutation({
    mutationFn: () =>
      updateEncargoEstado(target.encargo.id, {
        estado: nextEstado,
        diseno_id: nextEstado === 'ACEPTADO' && disenoId ? disenoId : undefined,
        motivo: nextEstado === 'RECHAZADO' ? motivo : undefined,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['productor', 'encargos'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'disenos'] });
      queryClient.invalidateQueries({ queryKey: ['productor', 'alertas'] });
      notify(`Encargo #${target.encargo.id} actualizado a ${nextEstado}.`, 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: ['diseno_id', 'motivo', 'estado'],
      });
    },
  });

  function handleSubmit(event) {
    event.preventDefault();
    if (nextEstado === 'ACEPTADO' && disenoId !== '') {
      const parsed = Number(disenoId);
      if (!Number.isInteger(parsed) || parsed <= 0) {
        setFieldErrors({ diseno_id: 'Debe ser un ID de diseño válido.' });
        return;
      }
    }
    mutation.mutate();
  }

  return (
    <Modal
      open={open}
      title={target ? `${cfg.title} #${target.encargo.id}` : cfg.title}
      size="sm"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Volver
          </Button>
          <Button
            type="submit"
            form="encargo-accion-form"
            variant={cfg.variant}
            loading={mutation.isPending}
          >
            {cfg.buttonLabel}
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="encargo-accion-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--color-text-muted)' }}>
          {cfg.description}
        </p>

        {target?.encargo?.descripcion && (
          <div className={styles.infoBanner}>
            <strong>Pedido:</strong> {target.encargo.descripcion}
          </div>
        )}

        {nextEstado === 'ACEPTADO' && (
          <FormField
            id="enc-acc-diseno"
            label="ID de diseño a reservar (opcional)"
            hint="Si el cliente ya indicó un diseño base, aparece prellenado."
            error={fieldErrors.diseno_id}
          >
            {(props) => (
              <input
                {...props}
                type="number"
                min="1"
                step="1"
                value={disenoId}
                onChange={(e) => {
                  setDisenoId(e.target.value);
                  setFieldErrors((prev) => ({ ...prev, diseno_id: undefined }));
                }}
              />
            )}
          </FormField>
        )}

        {nextEstado === 'RECHAZADO' && (
          <FormField
            id="enc-acc-motivo"
            label="Motivo del rechazo (opcional)"
            error={fieldErrors.motivo}
          >
            {(props) => (
              <textarea
                {...props}
                rows={3}
                value={motivo}
                onChange={(e) => setMotivo(e.target.value)}
                placeholder="Ej. Agenda llena para esta feria o fuera de línea artística."
              />
            )}
          </FormField>
        )}
      </form>
    </Modal>
  );
}