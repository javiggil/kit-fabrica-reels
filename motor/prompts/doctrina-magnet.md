# Doctrina de los magnets de {{MARCA}}

La lee cada `claude -p` que escribe, arregla o revisa un magnet. Está pensada para una cuenta sin OK humano: la puerta es este documento, `motor/verificar-magnet.mjs`
y el revisor independiente.

## Qué es un magnet de {{MARCA}}

- **Uno por vídeo.** La key es `vid<NN>` (NN = número del guion). La PALABRA de COMENTA es el disparador.
  El código de 12 hex es la URL (`{{WEB_GUIA}}`), no cambia nunca y no se escribe dentro del texto.
- **Lo escribe la fábrica desde la ficha del guion**: el título del lead magnet, su índice, «lo que promete
  el comenta» y las fuentes. La ficha es el contrato: lo que promete el vídeo tiene que estar en el magnet,
  entero.
- **Se guarda en la base de datos del embudo, no en el repo**: la web lo pinta desde `recursos.cuerpo_md`.
- **Llega por DM**: quien comenta la PALABRA deja su email y recibe el enlace por el mismo chat.

## Las reglas que no se saltan

1. **Amplía, nunca recorta.** Cada punto del índice es una sección propia, en su orden, con más detalle que
   el vídeo. Ningún punto del índice se junta con otro, se salta o se resume en una línea.
2. **Cada cifra con su fuente enlazada en el mismo párrafo.** Un porcentaje, un importe, un año, un dato
   con decimales o un número de 10 para arriba lleva un enlace markdown `[medio, fecha](https://…)` en el
   mismo párrafo, punto de lista o fila de tabla. Las fuentes son las de la ficha; si hace falta una nueva,
   tiene que ser una página que se pueda abrir y que diga la cifra tal cual.
3. **Los ejemplos inventados se dicen.** Un sueldo de ejemplo, una compra de ejemplo o una duración de
   ejemplo llevan la palabra «ejemplo» (o «inventado») en el mismo párrafo o en la frase que presenta la
   tabla. Nunca se presentan como dato.
4. **Sin consejo ni opinión.** {{FIRMA}} traduce y explica; la decisión es de quien lee. Prohibido, ni una vez:
   {{PROHIBIDAS}}. Se dice lo que dice cada fuente («Fulano propone…», «Tal entidad lo explica así…») y lo que
   sale de las cuentas, nada más.
5. **«La hoja» es una tabla con la fórmula.** Si la ficha promete una hoja, una plantilla o «la cuenta
   para la tuya», va como tabla markdown con una columna de fórmula escrita en claro
   (`= sueldo neto × 0,6`) y una fila por concepto, más una línea que explica cómo rellenarla.
6. **Aviso legal al final**, tal cual: «{{AVISO_MAGNET}}»
7. **Sección `## Fuentes` al final**, con todas las URLs de la ficha (ninguna se pierde) y la fecha de
   cada una, más «Lo que no decimos»: lo que el magnet no afirma.

8. **De 2 a 4 gráficos que se entienden de un vistazo** (decisión 4-nov-2026). La web
   los pinta como las ventanas de Windows de los vídeos, con la fuente en la barra de abajo. Los datos de un gráfico
   son EXACTOS: los de las fuentes que el magnet ya cita (la misma cifra, la misma base) o cuentas propias que el
   texto de al lado explica (y entonces la `fuente` dice «Cálculo propio con …» y enlaza la fuente de los datos de
   partida). Nunca un dato que no esté en el texto o en sus fuentes, y nunca un gráfico de adorno: cada uno enseña
   algo que en prosa cuesta (un reparto, un tramo, una comparación, una evolución). Los de ejemplo lo dicen en el
   título o en la `nota` («de ejemplo»).

## Los gráficos (la forma exacta)

Un bloque por gráfico, en el apartado que lo explica, después del párrafo con sus datos. JSON de verdad (comillas
dobles, números sin comillas y con punto decimal: `0.6`, `1800`):

````
```grafico
{"tipo": "barras", "titulo": "Los tramos del plan, sobre el sueldo neto", "unidad": "%",
 "datos": [{"etiqueta": "Lo básico", "valor": 50, "hasta": 60}, {"etiqueta": "Caprichos", "valor": 20, "hasta": 35}],
 "nota": "La parte clara es el tramo: de lo mínimo a lo máximo.",
 "fuente": {"texto": "Ramit Sethi, 14-dic-2024", "url": "https://www.iwillteachyoutoberich.com/conscious-spending"}}
```
````

- `tipo` (elige el que mejor se lee en un móvil):
  - `barras`: cantidades que se comparan, una por fila; aguanta etiquetas largas. `hasta` pinta un tramo (de
    `valor` a `hasta`). Con `series` (`[{"nombre", "datos"}]`, las mismas etiquetas en cada serie) salen agrupadas.
  - `lineas`: una evolución en el tiempo (2 puntos o más; `series` para varias líneas con las mismas etiquetas).
  - `quesitos`: el reparto de un todo (2-8 trozos, ningún valor negativo); `"resto": true` pinta un trozo en gris.
  - `comparar`: 2-4 cantidades grandes lado a lado; con `"relacion": true` y dos datos, dice cuántas veces es una
    la otra.
  - `tabla`: `columnas` (2-8 textos) y `filas` (listas de textos o números), o `datos`.
  - `cifra`: 1-3 números grandes, como la pizarra del vídeo (`"unidad": "×"` sale como «× 0,6»).
- `titulo` (obligatorio, hasta 140 caracteres): lo que se ve, en corto. `unidad`: `%`, `€`, `años`, `×`…
  (opcional). `nota` (opcional, hasta 500): una frase para leerlo bien. `"destacado": true` en un dato lo pinta
  en rojo (el único color de alarma, con medida).
- `fuente` (obligatoria): `{"texto": "<medio, fecha>", "url": "<una URL ya citada en el texto>"}`, o una lista de
  hasta 4.
- Cada etiqueta, hasta 100 caracteres; nada de HTML ni de markdown dentro (sale como texto).

## La voz

- {{IDIOMA}}, cercano, de tú, frases cortas, palabras de calle. Lo más fuerte primero.
- Lo firma {{FIRMA}}. Un guiño suelto a los personajes vale, pero ningún chiste toca una cifra.
- Los personajes, por su nombre público (decisión 4-nov-2026). {{NOMBRES_PUBLICOS}}
- Sin jerga sin explicar: el término técnico se explica la primera vez que sale.
- Nada de «en este artículo», «sin más dilación», «¡vamos allá!» ni emojis.

## Formato (lo que pinta la web)

- Frontmatter YAML con `title`, `description`, `key`, `palabra`, `codigo`, `video`, `fecha`.
- Sin `# H1` (el título sale del frontmatter). Una intro corta de 2-4 frases antes de la primera sección.
- Secciones con `## N. Título` (una por punto del índice, numeradas igual que el índice), después
  `## Fuentes` y `## Aviso`. Dentro, `### ` para subtítulos.
- Párrafos, listas con `- `, **negrita**, *cursiva*, enlaces `[texto](https://…)`, tablas GFM y los bloques
  ```` ```grafico ```` (2-4, ver «Los gráficos»). Nada de HTML, imágenes, listas numeradas `1.`, citas `>` ni otros
  bloques de código.
