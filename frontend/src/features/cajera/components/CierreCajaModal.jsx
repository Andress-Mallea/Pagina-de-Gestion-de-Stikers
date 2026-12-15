import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatCurrency } from '../../../shared/utils/formatters';
import { createCierreCaja } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

export function CierreCajaModal({ open, onClose, feria, totalVentasPos = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [efectivo, setEfectivo] = useState('');
  const [notas, setNotas] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    // Prellena automáticamente con el total registrado en Caja Rápida (editable si hubo sobrante/faltante)
    setEfectivo(
      totalVentasPos !== null && totalVentasPos !== undefined && Number.isFinite(Number(totalVentasPos))
        ? String(Number(totalVentasPos))
        : '',
    );
    setNotas('');
    setFieldErrors({});
    setServerError(null);
  }, [open, feria?.id, totalVentasPos]);

  const mutation = useMutation({
    mutationFn: (payload) => createCierreCaja(feria.id, payload),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['cajera', 'feria-detalle'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'liquidacion'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      const diff = res?.diferencia;
      notify(
        diff !== undefined
          ? `Cierre de caja registrado. Diferencia frente a Caja Rápida: ${formatCurrency(diff)}.`
          : 'Cierre de caja declarado correctamente.',
        'success',
      );
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: ['efectivo_contado', 'notas'],
        fieldMap: { monto_declarado: 'efectivo_contado' },
      });
    },
  });

  function handleSubmit(event) {
    event.preventDefault();
    const num = Number(efectivo);
    if (efectivo === '' || !Number.isFinite(num) || num < 0) {
      setFieldErrors({ efectivo_contado: 'Ingresa el efectivo contado (≥ 0).' });
      return;
    }
    mutation.mutate({ efectivo_contado: num, notas });
  }

  return (
    <Modal
      open={open}
      title={feria ? `Declarar cierre de caja · ${feria.nombre}` : 'Declarar cierre de caja'}
      size="sm"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="cierre-caja-form" loading={mutation.isPending}>
            Registrar cierre de caja
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="cierre-caja-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <div className={styles.infoBanner}>
          {totalVentasPos !== null && totalVentasPos !== undefined ? (
            <>
              Total registrado en Caja Rápida: <strong>{formatCurrency(totalVentasPos)}</strong>.
              El campo viene prellenado con este monto, pero puedes ajustarlo al efectivo/QR real
              contado; este cierre se usará como base para la liquidación.
            </>
          ) : (
            <>
              Declara el monto real contado en caja/QR al cerrar la feria. Este monto se usará como
              base para liquidar y para la auditoría de caja (HU-12).
            </>
          )}
        </div>

        <FormField
          id="cc-efectivo"
          label="Efectivo / recaudación contada (Bs)"
          required
          error={fieldErrors.efectivo_contado}
        >
          {(props) => (
            <input
              {...props}
              type="number"
              min="0"
              step="0.5"
              value={efectivo}
              onChange={(e) => {
                setEfectivo(e.target.value);
                setFieldErrors({});
                if (serverError) setServerError(null);
              }}
              placeholder="Ej. 1850"
            />
          )}
        </FormField>

        <FormField id="cc-notas" label="Observaciones (opcional)" error={fieldErrors.notas}>
          {(props) => (
            <textarea
              {...props}
              rows={2}
              value={notas}
              onChange={(e) => setNotas(e.target.value)}
              placeholder="Ej. Incluye Bs 420 cobrados por QR Yape"
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}