import { useEffect, useState } from 'react';
import styles from './ImageThumbnail.module.css';

export function ImageThumbnail({
  src,
  alt = 'Imagen de diseño',
  size = 'md',
  onPreview,
}) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  const sizeClass = styles[size] || styles.md;
  const hasValidImage = Boolean(src) && !failed;

  if (!hasValidImage) {
    return (
      <span className={`${styles.thumbBox} ${sizeClass}`} aria-label="Sin imagen">
        <span className={styles.placeholder}>Sin img</span>
      </span>
    );
  }

  if (onPreview) {
    return (
      <button
        type="button"
        className={`${styles.thumbBtn} ${sizeClass}`}
        onClick={() => onPreview(src, alt)}
        aria-label={`Ampliar imagen de ${alt}`}
        title="Clic para ampliar"
      >
        <img
          src={src}
          alt={alt}
          loading="lazy"
          decoding="async"
          className={styles.img}
          onError={() => setFailed(true)}
        />
      </button>
    );
  }

  return (
    <span className={`${styles.thumbBox} ${sizeClass}`}>
      <img
        src={src}
        alt={alt}
        loading="lazy"
        decoding="async"
        className={styles.img}
        onError={() => setFailed(true)}
      />
    </span>
  );
}