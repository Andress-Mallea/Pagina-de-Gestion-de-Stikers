import { useEffect, useId, useRef, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import styles from './AsyncCombobox.module.css';

export function AsyncCombobox({
  id,
  queryKey,
  fetchOptions,
  value = '',
  selectedLabel = '',
  onSelect,
  getOptionValue = (item) => String(item.id),
  getOptionLabel = (item) => item.titulo || item.nombre || `#${item.id}`,
  renderOption,
  placeholder = 'Buscar y seleccionar...',
  emptyMessage = 'No se encontraron coincidencias.',
  disabled = false,
  enabled = true,
  allowClear = true,
  className = '',
  'aria-invalid': ariaInvalid,
  'aria-describedby': ariaDescribedBy,
}) {
  const listboxId = useId();
  const containerRef = useRef(null);
  const inputRef = useRef(null);

  const [isOpen, setIsOpen] = useState(false);
  const [inputText, setInputText] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);

  const debouncedQuery = useDebouncedValue(inputText, 250);

  const query = useQuery({
    queryKey: [...queryKey, debouncedQuery],
    queryFn: ({ signal }) => fetchOptions({ q: debouncedQuery, signal }),
    enabled: enabled && isOpen && !disabled,
    placeholderData: keepPreviousData,
  });

  const items = Array.isArray(query.data) ? query.data : [];

  useEffect(() => {
    setActiveIndex(0);
  }, [debouncedQuery, isOpen]);

  // Cierre al hacer clic fuera del componente (con cleanup en unmount)
  useEffect(() => {
    if (!isOpen) return undefined;

    function handleOutsideClick(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false);
        setInputText('');
      }
    }

    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [isOpen]);

  // Intercepta Escape en el nodo del combobox ANTES de que llegue al listener del Modal
  useEffect(() => {
    const el = containerRef.current;
    if (!isOpen || !el) return undefined;

    function handleNativeEscape(event) {
      if (event.key === 'Escape') {
        event.stopPropagation();
        setIsOpen(false);
        setInputText('');
      }
    }

    el.addEventListener('keydown', handleNativeEscape);
    return () => el.removeEventListener('keydown', handleNativeEscape);
  }, [isOpen]);

  function handleSelectItem(item) {
    onSelect?.(item);
    setIsOpen(false);
    setInputText('');
  }

  function handleClear() {
    onSelect?.(null);
    setInputText('');
    setIsOpen(true);
    inputRef.current?.focus();
  }

  function handleKeyDown(event) {
    if (disabled) return;

    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        return;
      }
      if (items.length > 0) {
        setActiveIndex((prev) => (prev + 1) % items.length);
      }
      return;
    }

    if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        return;
      }
      if (items.length > 0) {
        setActiveIndex((prev) => (prev - 1 + items.length) % items.length);
      }
      return;
    }

    if (event.key === 'Enter' && isOpen) {
      if (items[activeIndex]) {
        event.preventDefault();
        handleSelectItem(items[activeIndex]);
      }
      return;
    }

    if (event.key === 'Tab' && isOpen) {
      setIsOpen(false);
      setInputText('');
    }
  }

  const hasSelection = value !== '' && value !== null && value !== undefined;
  const activeOptionId =
    isOpen && items[activeIndex]
      ? `${listboxId}-opt-${getOptionValue(items[activeIndex])}`
      : undefined;

  return (
    <div ref={containerRef} className={styles.container}>
      <div className={styles.inputWrapper}>
        <input
          ref={inputRef}
          id={id}
          type="text"
          role="combobox"
          autoComplete="off"
          disabled={disabled}
          aria-expanded={isOpen}
          aria-controls={listboxId}
          aria-autocomplete="list"
          aria-activedescendant={activeOptionId}
          aria-invalid={ariaInvalid}
          aria-describedby={ariaDescribedBy}
          className={`${styles.input} ${ariaInvalid ? styles.inputError : ''} ${className}`}
          value={isOpen ? inputText : selectedLabel}
          placeholder={isOpen && selectedLabel ? selectedLabel : placeholder}
          onFocus={() => {
            if (!disabled) setIsOpen(true);
          }}
          onClick={() => {
            if (!disabled && !isOpen) setIsOpen(true);
          }}
          onChange={(event) => {
            setInputText(event.target.value);
            if (!isOpen) setIsOpen(true);
          }}
          onKeyDown={handleKeyDown}
        />

        {allowClear && hasSelection && !disabled ? (
          <button
            type="button"
            className={styles.clearBtn}
            aria-label="Limpiar selección"
            onClick={handleClear}
          >
            ×
          </button>
        ) : (
          <span className={styles.chevron} aria-hidden="true">
            ▾
          </span>
        )}
      </div>

      {isOpen && (
        <div className={styles.dropdown}>
          {query.isFetching && !query.isLoading && (
            <div className={styles.fetchingHint} role="status">
              Actualizando resultados...
            </div>
          )}

          {query.isLoading ? (
            <div className={styles.statusRow} role="status">
              Buscando...
            </div>
          ) : query.error ? (
            <div className={`${styles.statusRow} ${styles.errorRow}`} role="alert">
              <span>{query.error?.mensaje || 'Error al buscar resultados.'}</span>
              <button type="button" className={styles.retryBtn} onClick={() => query.refetch()}>
                Reintentar
              </button>
            </div>
          ) : items.length === 0 ? (
            <div className={styles.statusRow} role="status">
              {emptyMessage}
            </div>
          ) : (
            <ul id={listboxId} role="listbox" className={styles.list}>
              {items.map((item, idx) => {
                const optVal = getOptionValue(item);
                const isSelected = String(value) === optVal;
                const isActive = idx === activeIndex;

                return (
                  <li
                    key={optVal}
                    id={`${listboxId}-opt-${optVal}`}
                    role="option"
                    aria-selected={isSelected}
                    className={`${styles.option} ${isActive ? styles.optionActive : ''} ${
                      isSelected ? styles.optionSelected : ''
                    }`}
                    onMouseEnter={() => setActiveIndex(idx)}
                    onMouseDown={(event) => {
                      event.preventDefault();
                      handleSelectItem(item);
                    }}
                  >
                    {renderOption ? renderOption(item) : getOptionLabel(item)}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}