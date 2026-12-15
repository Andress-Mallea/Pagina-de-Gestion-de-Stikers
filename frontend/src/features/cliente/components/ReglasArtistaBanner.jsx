import styles from '../styles/Cliente.module.css';

export function ReglasArtistaBanner() {
  return (
    <section className={styles.rulesCard} aria-labelledby="reglas-artista-heading">
      <h2 id="reglas-artista-heading" className={styles.rulesTitle}>
        Reglas del artista, reservas y cambios en feria
      </h2>
      <ul className={styles.rulesList}>
        <li>
          <strong>Promoción en stand:</strong> 5 stickers sueltos por Bs 15 (excluye paquetes
          temáticos; calculado automáticamente en caja).
        </li>
        <li>
          <strong>Reservas (RN-10):</strong> las reservas pagadas apartan tu pieza hasta la entrega;
          las reservas sin pagar se sostienen por 90 minutos (nunca más allá del Día 1 de la feria)
          y luego se liberan automáticamente.
        </li>
        <li>
          <strong>Encargos personalizados (RN-12):</strong> no se aceptan solicitudes con contenido
          NSFW, impúdico o violento.
        </li>
        <li>
          <strong>Cambios y devoluciones (RN-04):</strong> solo se procesan presentando tu
          comprobante mientras la feria sigue en curso.
        </li>
      </ul>
    </section>
  );
}