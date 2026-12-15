import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Button,
  EmptyState,
  ErrorState,
  FormAlert,
  FormField,
  LoadingState,
  Modal,
  useToast,
} from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatDateTime } from '../../../shared/utils/formatters';
import {
  createConsentimiento,
  fetchConsentimientos,
  revokeConsentimiento,
} from '../api/productorApi';
import styles from '../styles/Productor.module.css';

const KNOWN_FIELDS = ['usuario_autorizado_id', 'nota'];

export function ConsentimientosModal({ diseno, onClose }) {
  const open = Boolean(diseno?.id);
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [values, setValues] = useState({ usuario_autorizado_id: '', nota: '' });
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);
  const [revokingId, setRevokingId] = useState(null);

  useEffect(() => {
    if (open) {
      setValues({ usuario_autorizado_id: '', nota: '' });
      setFieldErrors({});
      setServerError(null);
      setRevokingId(null);
    }
  }, [open, diseno?.id]);

  const query = useQuery({
    queryKey: ['productor', 'diseno-consentimientos', diseno?.id],
    queryFn: ({ signal }) => fetchConsentimientos(diseno.id, { signal }),
    enabled: open,
  });

  const grantMutation = useMutation({
    mutationFn: (payload) => createConsentimiento(diseno.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['productor', 'diseno-consentimientos', diseno.id],
      });
      notify('Consentimiento de autoría otorgado.', 'success');
      setValues({ usuario_autorizado_id: '', nota: '' });
      setFieldErrors({});
      setServerError(null);
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: KNOWN_FIELDS,
        fieldMap: { usuario_id: 'usuario_autorizado_id' },
      });
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (consentimientoId) => revokeConsentimiento(diseno.id, consentimientoId),
    onMutate: (cid) => {
      setRevokingId(cid);
      setServerError(null);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['productor', 'diseno-consentimientos', diseno.id],
      });
      notify('Consentimiento revocado.', 'info');
    },
    onError: (err) => {
      setServerError(err?.mensaje || err?.message || 'No se pudo revocar el consentimiento.');
    },
    onSettled: () => setRevokingId(null),
  });

  function handleSubmit(event) {
    event.preventDefault();
    const uid = Number(values.usuario_autorizado_id);
    if (!Number.isInteger(uid) || uid <= 0) {
      setFieldErrors({ usuario_autorizado_id: 'Ingresa un ID de usuario válido.' });
      return;
    }
    grantMutation.mutate(values);
  }

  const consentimientos = query.data || [];

  return (
    <Modal
      open={open}
      title={diseno ? `Consentimientos de autoría · ${diseno.titulo}` : 'Consentimientos'}
      size="md"
      preventClose={grantMutation.isPending || revokeMutation.isPending}
      onClose={onClose}
      footer={
        <Button
          variant="secondary"
          onClick={onClose}
          disabled={grantMutation.isPending || revokeMutation.isPending}
        >
          Cerrar
        </Button>
      }
    >
      <p style={{ margin: '0 0 14px', fontSize: '0.9rem', color: 'var(--color-text-muted)' }}>
        Solo el autor del diseño puede autorizar a otro integrante a editar o dar de baja esta
        pieza (RN-01).
      </p>

      <FormAlert message={serverError} />

      {query.isLoading ? (
        <LoadingState label="Consultando consentimientos activos..." />
      ) : query.error ? (
        <ErrorState
          title="No se pudieron cargar los consentimientos"
          message={query.error?.mensaje || query.error?.message}
          onRetry={() => query.refetch()}
        />
      ) : consentimientos.length === 0 ? (
        <EmptyState
          title="Sin terceros autorizados"
          description="Actualmente solo tú, como autor, puedes modificar o dar de baja este diseño."
        />
      ) : (
        <ul className={styles.consentList}>
          {consentimientos.map((item) => (
            <li key={item.id} className={styles.consentItem}>
              <div>
                <strong>
                  {item.usuario_autorizado_nombre ||
                    item.usuario_nombre ||
                    `Usuario #${item.usuario_autorizado_id ?? item.usuario_id}`}
                </strong>
                {item.usuario_autorizado_email && (
                  <div style={{ fontSize: '0.84rem', color: 'var(--color-text-muted)' }}>
                    {item.usuario_autorizado_email}
                  </div>
                )}
                {item.creado_en && (
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                    Otorgado: {formatDateTime(item.creado_en)}
                  </div>
                )}
              </div>

              <Button
                size="sm"
                variant="danger"
                loading={revokingId === item.id}
                disabled={revokeMutation.isPending}
                onClick={() => revokeMutation.mutate(item.id)}
              >
                Revocar
              </Button>
            </li>
          ))}
        </ul>
      )}

      <h3 className={styles.consentDivider}>Otorgar nuevo consentimiento</h3>

      <form className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <FormField
          id="cons-usuario-id"
          label="ID del usuario a autorizar"
          required
          hint="Ingresa el ID interno del hermano/integrante al que autorizas editar este diseño."
          error={fieldErrors.usuario_autorizado_id}
        >
          {(props) => (
            <input
              {...props}
              name="usuario_autorizado_id"
              type="number"
              min="1"
              step="1"
              value={values.usuario_autorizado_id}
              onChange={(e) => {
                setValues((prev) => ({ ...prev, usuario_autorizado_id: e.target.value }));
                setFieldErrors((prev) => ({ ...prev, usuario_autorizado_id: undefined }));
                if (serverError) setServerError(null);
              }}
              placeholder="Ej. 4"
            />
          )}
        </FormField>

        <FormField id="cons-nota" label="Motivo / nota (opcional)" error={fieldErrors.nota}>
          {(props) => (
            <input
              {...props}
              name="nota"
              type="text"
              maxLength={200}
              value={values.nota}
              onChange={(e) => setValues((prev) => ({ ...prev, nota: e.target.value }))}
              placeholder="Ej. Ajuste de inventario para feria de diciembre"
            />
          )}
        </FormField>

        <div>
          <Button type="submit" loading={grantMutation.isPending}>
            Otorgar consentimiento
          </Button>
        </div>
      </form>
    </Modal>
  );
}