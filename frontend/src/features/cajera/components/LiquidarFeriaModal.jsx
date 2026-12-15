import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { formatCurrency } from '../../../shared/utils/formatters';
import { liquidarFeria } from '../api/cajeraApi';
import styles from '../styles/Cajera.module.css';

export function LiquidarFeriaModal({ open, onClose, feria, cierreCajaMonto = null }) {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [bonoComida, setBonoComida] = useState('');
  const [notas, setNotas] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setBonoComida('');
    setNotas('');
    setFieldErrors({});
    setServerError(null);
  }, [open, feria?.id]);

  const mutation = useMutation({
    mutationFn: (payload) => liquidarFeria(feria.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cajera', 'liquidacion'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'feria-detalle'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ferias'] });
      queryClient.invalidateQueries({ queryKey: ['cajera', 'ferias-lookup'] });
      queryClient.invalidateQueries({ queryKey: ['admin'] });
      notify('Feria liquidada correctamente (RN-08 y RN-09 calculados en servidor).', 'success');
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: ['bono_comida_por_hermano', 'notas'],
        fieldMap: { comida_especial: 'bono_comida_por_hermano' },
      });
    },
  });

  function handleSubmit(event) {
    event.preventDefault();
    if (bonoComida !== '') {
      const val = Number(bonoComida);
      if (!Number.isFinite(val) || val < 30 || val > 80) {
        setFieldErrors({
          bono_comida_por_hermano:
            'Si aplicas comida especial en tramo 1500–1800, el monto por hermano debe estar entre Bs 30 y Bs 80.',
        });
        return;
      }
    }
    mutation.mutate({ bono_comida_por_hermano: bonoComida, notas });
  }

  return (
    <Modal
      open={open}
      title={feria ? `Liquidar feria · ${feria.nombre}` : 'Liquidar feria'}
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="liquidar-feria-form" loading={mutation.isPending}>
            Confirmar liquidación
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="liquidar-feria-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        <div className={styles.infoBanner}>
          {cierreCajaMonto !== null && cierreCajaMonto !== undefined && (
            <>
              Base tomada del cierre de caja declarado:{' '}
              <strong>{formatCurrency(cierreCajaMonto)}</strong>.
              <br />
            </>
          )}
          <strong>Reglas RN-08 y RN-09:</strong> al liquidar, la feria pasa a estado{' '}
          <strong>LIQUIDADA</strong> y se bloquean nuevas ventas y gastos. El servidor calculará la
          ganancia neta, el reparto por tramos (<code>&gt;1800</code> Bs 200 ·{' '}
          <code>1500–1800</code> Bs 150 + comida especial · <code>≤1500</code> Bs 150), el fondo
          común y el umbral de rentabilidad del <code>+20%</code>.
        </div>

        <FormField
          id="liq-bono"
          label="Bono comida especial por hermano en Bs (opcional)"
          hint="Aplica en el tramo de ventas 1500–1800 Bs (rango Bs 30 a Bs 80). Déjalo vacío si no corresponde."
          error={fieldErrors.bono_comida_por_hermano}
        >
          {(props) => (
            <input
              {...props}
              type="number"
              min="30"
              max="80"
              step="1"
              value={bonoComida}
              onChange={(e) => {
                setBonoComida(e.target.value);
                setFieldErrors({});
                if (serverError) setServerError(null);
              }}
              placeholder="Ej. 50"
            />
          )}
        </FormField>

        <FormField id="liq-notas" label="Observaciones de cierre (opcional)" error={fieldErrors.notas}>
          {(props) => (
            <textarea
              {...props}
              rows={2}
              value={notas}
              onChange={(e) => setNotas(e.target.value)}
            />
          )}
        </FormField>
      </form>
    </Modal>
  );
}