import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, FormAlert, FormField, Modal, useToast } from '../../../shared/ui';
import { applyApiFormError } from '../../../shared/utils/formErrors';
import { useAuth } from '../../auth/context/AuthContext';
import { extractRoleCode, extractUserActive, updateAdminUsuario } from '../api/adminApi';
import styles from '../styles/Admin.module.css';

const FALLBACK_ROLES = [
  { codigo: 'ADMIN', nombre: 'Administrador' },
  { codigo: 'PRODUCTOR', nombre: 'Productor' },
  { codigo: 'CAJERA', nombre: 'Cajera' },
  { codigo: 'GESTOR_INVENTARIO', nombre: 'Gestor de Inventario' },
  { codigo: 'CLIENTE', nombre: 'Cliente' },
];

export function UsuarioAdminModal({ usuario, roles = [], onClose }) {
  const open = Boolean(usuario?.id);
  const { user: currentAdmin } = useAuth();
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const availableRoles = roles.length > 0 ? roles : FALLBACK_ROLES;
  const isSelf = Boolean(currentAdmin?.id && usuario?.id && Number(currentAdmin.id) === Number(usuario.id));

  const [selectedRoleCode, setSelectedRoleCode] = useState('');
  const [activo, setActivo] = useState(true);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);

  useEffect(() => {
    if (!open || !usuario) return;
    setSelectedRoleCode(extractRoleCode(usuario) || 'CLIENTE');
    setActivo(extractUserActive(usuario));
    setFieldErrors({});
    setServerError(null);
  }, [open, usuario]);

  const mutation = useMutation({
    mutationFn: () => {
      const matched = availableRoles.find(
        (r) => String(r.codigo || r.nombre).toUpperCase() === selectedRoleCode,
      );
      return updateAdminUsuario(usuario.id, {
        rol: selectedRoleCode,
        rol_id: matched?.id,
        activo,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'usuarios'] });
      notify(
        `Usuario ${usuario.email || `#${usuario.id}`} actualizado (${selectedRoleCode}).`,
        'success',
      );
      onClose();
    },
    onError: (err) => {
      applyApiFormError(err, {
        setFieldErrors,
        setServerError,
        knownFields: ['rol', 'activo'],
        fieldMap: { rol_id: 'rol', is_active: 'activo' },
      });
    },
  });

  function handleSubmit(event) {
    event.preventDefault();
    if (!selectedRoleCode) {
      setFieldErrors({ rol: 'Selecciona un rol válido.' });
      return;
    }
    mutation.mutate();
  }

  return (
    <Modal
      open={open}
      title={usuario ? `Gestionar cuenta · ${usuario.nombre || usuario.email}` : 'Gestionar cuenta'}
      size="sm"
      preventClose={mutation.isPending}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancelar
          </Button>
          <Button type="submit" form="admin-user-form" loading={mutation.isPending}>
            Guardar cambios
          </Button>
        </>
      }
    >
      <FormAlert message={serverError} />

      <form id="admin-user-form" className={styles.formStack} onSubmit={handleSubmit} noValidate>
        {usuario && (
          <div style={{ fontSize: '0.88rem', color: 'var(--color-text-muted)' }}>
            Correo: <strong style={{ color: 'var(--color-text)' }}>{usuario.email}</strong> ·{' '}
            <span className={styles.mono}>#{usuario.id}</span>
          </div>
        )}

        {isSelf && (
          <div role="status" className={styles.warningBanner}>
            Estás editando tu propia cuenta de administración. Evita desactivarla o quitarte el rol{' '}
            <strong>ADMIN</strong> para no perder acceso al panel.
          </div>
        )}

        <FormField
          id="adm-user-rol"
          label="Rol asignado (sincronizado entre Django y Flask vía JWT RS256)"
          required
          error={fieldErrors.rol}
        >
          {(props) => (
            <select
              {...props}
              value={selectedRoleCode}
              onChange={(e) => {
                setSelectedRoleCode(e.target.value);
                setFieldErrors((prev) => ({ ...prev, rol: undefined }));
                if (serverError) setServerError(null);
              }}
            >
              {availableRoles.map((r) => {
                const code = String(r.codigo || r.nombre).toUpperCase();
                return (
                  <option key={r.id ?? code} value={code}>
                    {code}
                    {r.descripcion ? ` — ${r.descripcion}` : ''}
                  </option>
                );
              })}
            </select>
          )}
        </FormField>

        <label className={styles.checkboxRow} htmlFor="adm-user-activo">
          <input
            id="adm-user-activo"
            type="checkbox"
            checked={activo}
            onChange={(e) => {
              setActivo(e.target.checked);
              if (serverError) setServerError(null);
            }}
          />
          <span>
            <strong>Cuenta activa</strong>
            <br />
            <span style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>
              Si desactivas una cuenta, se bloquea el acceso y la renovación de sesiones RS256.
            </span>
          </span>
        </label>
        {fieldErrors.activo && (
          <p role="alert" style={{ margin: 0, color: 'var(--color-danger)', fontSize: '0.83rem' }}>
            {fieldErrors.activo}
          </p>
        )}
      </form>
    </Modal>
  );
}