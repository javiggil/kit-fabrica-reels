# Lo real dentro de las animaciones

> Decisión 18-nov-2026: el estilo sigue siendo Windows 98, pero lo que existe de verdad se enseña de verdad. Así la gente se lo cree más y lo reconoce antes.

## Logos

Toda empresa, banco o institución que nombre la voz sale con su logo real en ese momento, dentro de una ventana, una ficha o la barra del título.

```bash
python3 motor/recursos.py logo "Repsol"
python3 motor/recursos.py logo "J.P. Morgan" --buscar "JPMorgan Chase logo"
```

Deja `assets/logos/<nombre>.png`. **Mira el PNG con Read antes de usarlo:** a veces trae una filial o un logo antiguo. Si es así, repite con `--buscar`. Si no aparece, apunta el nombre en `assets/sin-logo.txt` y escribe el nombre en grande. Nunca se dibuja un logo inventado. Va sobre fondo blanco o claro para que se lea.

## Gráficos de Bolsa

Los gráficos importantes de la Bolsa llevan datos reales y el aspecto de Yahoo Finance. Un gráfico es importante si sostiene lo que dice la voz: una caída, un récord, una subida a lo largo de los años.

```bash
python3 motor/recursos.py bolsa ^GSPC --desde 1995 --nombre "S&P 500"
python3 motor/recursos.py fred T10Y2Y --desde 1995 --nombre "Diferencial 10 años - 2 años"
```

Pega el JSON de `assets/datos/` en la escena y dibújalo dentro de una ventana:

```js
const g = GRAFICO_REAL(document.querySelector("#mi-grafico"), DATOS, {
  ancho: 860, alto: 640, marcas: [{ fecha: "2000-03", texto: "2000" }, { fecha: "2008-09", texto: "2008" }]
});
g.dibuja(tl, ESC("id").t("palabra"), 1.6);
```

Nunca se inventa ni se retoca un punto. La fuente real sale al pie del gráfico. Si la cifra del guion no casa con el dato real, no la cambies: apúntalo en `pendientes`.

## Vídeo real

Si la voz habla de una situación real (una entrevista, una videollamada, una oficina, una cola), sale un clip de vídeo real dentro de una ventana de Windows 98.

```bash
python3 motor/recursos.py video "video call"
python3 motor/recursos.py video "video call" --coge 10457 --desde 2 --dura 6
```

Saca un fotograma de cada clip con ffmpeg y elige el que enseña lo que dice la voz. Deja `assets/video/<nombre>.mp4`, sin sonido. Va con un `<video>` de HyperFrames dentro de la ventana y con el rótulo pequeño **«recreación»** a la vista: el clip ilustra la situación y esa persona no es quien dice el guion.

## Vídeo real del hecho: detrás, como fondo de escritorio (actualidad)

> Decisión 23-nov-2026; «por lo general la imagen va detrás y X habla encima de la imagen, reproduciéndose detrás, como si fuera el fondo de pantalla de Microsoft». Antes (22-nov) iba a pantalla completa y tapaba a los personajes.

Cuando la voz cuenta un hecho que existe en vídeo (una persona famosa, una rueda de prensa, el evento, el parqué), se enseña ese vídeo de verdad **como fondo**: ocupa toda la pantalla en la capa de la escena, por debajo de los personajes y de las ventanas, igual que el prado. **X sigue delante, en su sitio y hablando**, y si hay ventana con la cifra va encima del vídeo, más pequeña.

```bash
python3 motor/recursos.py fuente "https://www.youtube.com/watch?v=…" --desde 12 --dura 4 --cita "CNBC"
```

- **Solo a pantalla completa, sin personajes,** si el clip es megaviral y hay que verlo tal cual (el momento que todo el mundo ha visto). Es la excepción, y la ficha dice por qué.
- **De dónde:** de su fuente original (el canal de la empresa, el evento, el medio), limpio, sin subtítulos ni marcas de otro creador. Primero el clip famoso; si no, el más conocido. Siempre que venga a cuento con la frase, nunca de relleno. Si un plano no existe, va el oficial más parecido con «imagen ilustrativa». Nunca IA.
- **Cómo se ve:** el vídeo se reproduce detrás mientras X habla, sin zoom ni golpes encima. Arriba a la izquierda, bajo la cabecera de Reels (desde 230 px), va la cita pequeña «vídeo: CNBC», que sale de `assets/video/citas.json`.
- **Cuánto:** cada plano dura lo que dura la frase; se alarga el plano, nunca se corta la frase. Los clips ajenos, cortos (3-5 s).

## La pizarra fija de una noticia (actualidad)

> Decisión 22-nov-2026: el primero de Nvidia «no se entiende tan bien». Cada escena enseñaba una cosa suelta y la idea (los pasos que llevan de uno a otro) no se veía nunca entera.

Si la fila de PANTALLA dice `PIZARRA FIJA`, es una sola ventana grande que entra pronto, se queda hasta el COMENTA y va creciendo: huecos numerados que se rellenan con la cara, el logo y una frase corta de cada paso, unidos por flechas. Lo nuevo de cada frase entra dentro de la pizarra (o en una ventana pequeña que se apoya en ella y se va), nunca en una pantalla nueva. Al final se tiene que leer la cadena entera de un vistazo. Las fechas van en la fuente de abajo, no en una cronología en cada escena.

## Ni un hueco gris: los detalles mandan

> decisión 19-nov-2026: los detalles mandan. Cada hueco de una escena lleva un dato real que se pueda traer.

Ningún recuadro gris, rectángulo vacío, miniatura de relleno, barra sin texto ni contador inventado. Si la escena enseña un vídeo, una persona, una empresa, unas vistas o un número, son los de verdad:

```bash
python3 motor/recursos.py miniatura "https://www.youtube.com/watch?v=…"   # o una búsqueda: "Warren Buffett CNBC interview"
python3 motor/recursos.py wiki "Warren Buffett"                            # --idioma en para la Wikipedia en inglés
```

- `miniatura` deja `assets/miniaturas/<título>.jpg` y `assets/datos/miniatura-<título>.json` con el título, el canal, las vistas, los likes y la fecha reales del vídeo (yt-dlp).
- `wiki` deja `assets/datos/wiki-<nombre>.json` con el nombre, qué es y el resumen de Wikipedia y, si la foto es libre (de Wikimedia Commons), `assets/fotos/<nombre>.jpg`. Una foto que no es libre no se baja: se pone el nombre en grande.

Pega el JSON en la escena y pinta los números tal cual vienen (con `A.rueda` si suben). Si el dato no aparece, el recurso sale con error: la escena va sin ese elemento, nunca con uno inventado, y se apunta en `pendientes`. El QA marca como grave cualquier hueco gris o dato de relleno.

## Los textos que se leen: que se lean de un golpe

> Decisión 23-nov-2026.

Todo texto que el que mira tiene que leer (el rótulo del hook, los rótulos de arriba, titulares, cifras, etiquetas de un diagrama) va en **Montserrat 800-900**, en mayúsculas cuando es corto y con mucho contraste. «Pixel» (Silkscreen) y «Terminal» quedan solo para decorar lo que no hace falta leer: títulos de ventana, la barra de tareas, sellos pequeños. `TEXTO_HOOK`, `.rotulo` y `.pildora` ya van en Montserrat.

## El texto del hook

**Nunca una firma, un crédito o un nombre de periodista** (por ejemplo «Nombre Apellido / Agencia de noticias»: no es lo que hizo viral el vídeo): si el único texto del hook original es eso, el rótulo del hook es la idea del hook dicha en corto («EL S&P 500, EN CORRECCIÓN»). Si el reel original enseña un texto en el hook, ese texto es la animación principal: gigante, lo que más destaca, los mismos segundos que en el original. Se pone con `TEXTO_HOOK(tl, capa, { texto, clave: ["PALABRA"], desde: 0, hasta: 2.7 })`.
