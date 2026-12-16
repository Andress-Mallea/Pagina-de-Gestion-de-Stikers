# Decisión 04: Gestión de estado del servidor con TanStack Query v5, listas en servidor y rendimiento sobre 100 000+ registros

- **Estado:** Aceptada e implementada
- **Contexto del proyecto:** Requisitos #6 (Listas en el servidor) y #10 (Una jornada de trabajo completa con 100 000+ registros)

## Contexto y problema

El sistema opera con más de 100 000 registros por tabla del dominio en PostgreSQL (diseños, ventas, gastos, conteos, encargos) y debe sostener una jornada completa de trabajo en feria sin degradar memoria ni mostrar datos desactualizados o inconsistentes cuando el usuario cambia filtros rápido o modifica registros entre vistas.

Se necesitaba una estrategia clara para separar el estado remoto (copias de datos que viven en Django y Flask) del estado local de interfaz, evitar *race conditions* en búsquedas y reflejar mutaciones sin recargar la página (`F5`).

## Decisión adoptada

1. **Separación estricta de tres tipos de estado:**
   - **Estado del servidor → TanStack Query v5 (`QueryClient`):** todas las lecturas se agrupan bajo `queryKey` jerárquicas por rol y recurso (ej. `['catalogo', queryParams]`, `['cajera', 'ventas', feriaId, queryParams]`, `['admin', 'inventario-ranking', queryParams]`).
   - **Estado navegable de tablas → URL (`useServerTableParams` sobre `useSearchParams`):** `page`, `page_size` (tope 100), `sort`, `order` y filtros viven en la query string para soportar recarga, historial y enlaces compartibles.
   - **Estado efímero de UI → `useState` local:** modales abiertos, borradores de formularios y carrito de **Caja Rápida**.
2. **Listas, búsquedas y agregaciones en servidor:**
   - Todas las tablas (`DataTable`) delegan paginación, filtrado y ordenamiento al backend; el navegador nunca descarga colecciones completas.
   - Los selectores de alta cardinalidad (diseños y ferias) usan `AsyncCombobox` con búsqueda remota acotada a 20 resultados y debounce (`useDebouncedValue`, 300 ms).
   - Los totales usados para prellenar el cierre de caja (`total_ventas_activas` en `GET /api/ferias/{id}`) se agregan en SQL en Flask, nunca sumando ventas en el navegador.
3. **Cancelación, sincronización y control de memoria:**
   - Cada `queryFn` propaga el `{ signal }` (`AbortSignal`) hacia `fetch` en `httpClient.js` y usa `placeholderData: keepPreviousData`, garantizando que una respuesta lenta anterior nunca sobrescriba un filtro más reciente.
   - Toda mutación (`useMutation`) invalida selectivamente las claves afectadas (ej. editar el precio de una categoría invalida `['categorias']` y `['catalogo']`; cobrar en Caja Rápida invalida `['cajera', 'ventas']`, `['cajera', 'feria-detalle']`, `['cajera', 'liquidacion']` y `['admin']`) sin `F5`.
   - En imágenes (`ImageThumbnail` + `DisenoFormModal`), se usa `loading="lazy"`, `decoding="async"`, un único modal de vista previa por página y revocación obligatoria de `URL.revokeObjectURL` al cerrar o cambiar archivo.

## Alternativas descartadas

| Alternativa | Por qué se descartó |
|---|---|
| **`useEffect` + `fetch` manual por vista** | Obliga a reescribir estados de carga/error, manejo manual de `AbortController`, reintentos y sincronización entre vistas; fácil introducir *race conditions* o fugas de estado. |
| **Redux Toolkit o Zustand para datos de API** | Mezcla caché remota con estado local, exige normalizar y purgar manualmente cientos de páginas consultadas durante la jornada y añade *boilerplate* innecesario cuando la verdad vive en PostgreSQL. |
| **Cargar listas completas y filtrar/virtualizar en el cliente** | Incumple el requisito de paginación/filtrado en servidor y penaliza RAM y ancho de banda al trasladar cientos de miles de filas al navegador (especialmente en celular). |
| **Consultas activas en todas las pestañas al montar** | Dispararía múltiples consultas pesadas en paralelo en vistas con pestañas (`FeriasAnulacionesPage`, `AdminAuditoriaUsuariosPage`); se condicionó cada consulta con `enabled: activeTab === '...'`. |

## Consecuencias y verificación

- **Trade-off:** exige disciplina en las convenciones de `queryKey` y en la lista de invalidaciones de cada mutación para que ningún listado quede obsoleto.
- **Verificación:** pruebas automatizadas en `frontend/src/tests/DataTableAndModal.test.jsx` (estados de carga/vacío/error con reintento, `aria-sort` y paginación sobre 100 000 filas) y pruebas manuales con DevTools Network verificando cancelación de peticiones al teclear rápido.