import { useEffect, useId, useRef } from 'react';
import { createPortal } from 'react-dom';
import styles from './Modal.module.css';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

let openModalsCount = 0;

export function Modal({
  open,
  title,
  onClose,
  preventClose = false,
  size = 'md',
  footer = null,
  children,
}) {
  const titleId = useId();
  const dialogRef = useRef(null);
  const previousFocusRef = useRef(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return undefined;

    previousFocusRef.current = document.activeElement;

    // Bloquea scroll del fondo usando contador para soportar múltiples modales seguros
    openModalsCount += 1;
    const prevOverflow = document.body.style.overflow;
    if (openModalsCount === 1) {
      document.body.style.overflow = 'hidden';
    }

    const dialogEl = dialogRef.current;
    const focusables = dialogEl ? Array.from(dialogEl.querySelectorAll(FOCUSABLE_SELECTOR)) : [];
    const firstTarget = focusables[0] || dialogEl;
    firstTarget?.focus();

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        if (!preventClose) {
          event.stopPropagation();
          onCloseRef.current?.();
        }
        return;
      }

      if (event.key !== 'Tab' || !dialogEl) return;

      const currentFocusables = Array.from(dialogEl.querySelectorAll(FOCUSABLE_SELECTOR));
      if (currentFocusables.length === 0) {
        event.preventDefault();
        dialogEl.focus();
        return;
      }

      const first = currentFocusables[0];
      const last = currentFocusables[currentFocusables.length - 1];

      if (event.shiftKey) {
        if (document.activeElement === first || !dialogEl.contains(document.activeElement)) {
          event.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last || !dialogEl.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      openModalsCount = Math.max(0, openModalsCount - 1);
      if (openModalsCount === 0) {
        document.body.style.overflow = prevOverflow;
      }
      if (previousFocusRef.current instanceof HTMLElement) {
        previousFocusRef.current.focus();
      }
    };
  }, [open, preventClose]);

  if (!open) return null;

  return createPortal(
    <div
      className={styles.backdrop}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !preventClose) {
          onClose?.();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={`${styles.dialog} ${styles[size] || styles.md}`}
      >
        <div className={styles.header}>
          <h2 id={titleId} className={styles.title}>
            {title}
          </h2>
          <button
            type="button"
            className={styles.closeBtn}
            aria-label="Cerrar ventana"
            disabled={preventClose}
            onClick={onClose}
          >
            ×
          </button>
        </div>

        <div className={styles.body}>{children}</div>

        {footer && <div className={styles.footer}>{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}