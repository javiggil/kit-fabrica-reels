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

## El texto del hook

Si el reel original enseña un texto en el hook, ese texto es la animación principal: gigante, lo que más destaca, los mismos segundos que en el original. Se pone con `TEXTO_HOOK(tl, capa, { texto, clave: ["PALABRA"], desde: 0, hasta: 2.7 })`.
