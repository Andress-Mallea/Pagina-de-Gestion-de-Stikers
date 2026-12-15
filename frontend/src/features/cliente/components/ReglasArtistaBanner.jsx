import styles from '../styles/Cliente.module.css';

export function ReglasArtistaBanner() {
  return (
    <section className={styles.rulesCard} aria-labelledby="reglas-artista-heading">
      <h2 id="reglas-artista-heading" className={styles.rulesTitle}>
        Reglas del artista, encargos y cambios en feria
      </h2>
      <ul className={styles.rulesList}>
        <li>
          <strong>Promoción en stand:</strong> 5 stickers sueltos por Bs 15 (excluye paquetes
          temáticos; calculado automáticamente en caja).
        </li>
        <li>
          <strong>Encargos (RN-12):</strong> puedes encargar una pieza del catálogo existente o
          solicitar un diseño nuevo personalizado. No se aceptan solicitudes con contenido NSFW,
          impúdico o violento.
        </li>
        <li>
          <strong>Cambios y devoluciones (RN-04):</strong> solo se procesan presentando tu
          comprobante mientras la feria sigue en curso.
        </li>
      </ul>
    </section>
  );
}