# Plantilla dupla · reel con dos personajes (v2)

Convierte un guion VOZ | PANTALLA y su voz en un reel animado de 1080 × 1920: la animación (una escena de Windows 98 por idea) es el centro y lo explica todo; los dos personajes la cuentan desde las esquinas de abajo, con boca, parpadeos, gestos, caras por fila, barridos de cámara al cambiar quién habla, subtítulos palabra a palabra, rótulos, whoosh y pop, y el cierre con la PALABRA.

**No lleva ningún personaje dentro.** Los personajes son los de la cuenta (`cuenta.yaml` → `personajes`), con la API de `personajes/CONTRATO.md`; `motor/proyecto.py` copia al proyecto solo los `.js` de su rig. Interfaz para el motor de la fábrica: `../INTERFAZ.md`.

Hace falta Python 3 (numpy, Pillow, PyYAML), Node (npx) y ffmpeg. La voz de verdad necesita un entorno con numpy y soundfile para `motor/voz.py` (`~/venvs/voz`) y el del motor de voz: Chatterbox (`~/venvs/chatterbox`, MIT, el recomendado), Kokoro (`~/venvs/kokoro`, Apache 2.0) o F5 (solo uso no comercial); la de prueba, solo `say`.

## Para cada vídeo

1. **Proyecto:** `python3 <repo>/plantillas/nuevo-proyecto.py --cuenta <nombre> --destino <proyectos>/NNN-tema --guion <guion.md>`. Copia esta carpeta y ejecuta `motor/proyecto.py`, que deja en el proyecto `personajes/<id>/` (los rigs), `fondo/` (el de la cuenta), `kit/` y `config.json` (generado: no se edita a mano).
2. **La voz, lo primero y con `nohup`** (es el cuello de botella): `python kit/cola_gpu.py --log voz.log -- ~/venvs/voz/bin/python motor/voz.py guion/guion.md   # (en segundo plano: nohup … & en Mac, start /b en Windows)`. Mientras, se puede montar con una voz de prueba (`say`) y dibujar las escenas.
3. **Revisar la voz:** `~/venvs/voz/bin/python motor/revisa_voz.py guion/guion.md` (cortes, palabras de más, tartamudeos, parecido bajo, frases F5 que empiezan por «Y»). Lo que haya que repetir, todo de una vez: `motor/voz.py guion/guion.md --solo 1,8 --intentos 6`.
4. **El reel:** `python3 motor/hacer-reel.py guion/guion.md voz/voz.wav --keyword PALABRA [--retranscribir]`. Si sale **HAY QUE DIBUJAR**, se dibujan esas escenas en `motor/escenas/` (HTML + GSAP; mira una de la biblioteca y `motor/ayudas.js`), se añaden a `motor/escenas/catalogo.json` y se repite.
5. **Antes de renderizar:** `npx hyperframes@0.8.142 check` tiene que dar «passed». Snapshots (`npx hyperframes@0.8.142 snapshot --at 1,8,16,27`) y `python3 motor/hoja.py snapshots hoja.png 5` para revisarlos con la zona de Instagram marcada.
6. **Render (de dos en dos):** `python kit/con_render.py -- npx hyperframes@0.8.142 render --quality looks --fps 30 --no-browser-gpu --output reel.mp4`; `python3 motor/verificar.py reel.mp4 voz/voz.wav` (movimiento y audio).
7. **Música y nivel:** `python kit/exportar.py reel.mp4 <config.json → ritmo.musica.archivo> <volumen_db>` → `reel-final.mp4` (música bajo la voz con sidechain y todo a -9 LUFS: decisión 8-nov, «el vídeo entero tiene un volumen demasiado bajo»). Para subir el audio de un reel ya renderizado sin volver a renderizar: `kit/remezcla.py <proyecto> --realce-db 5` y después `exportar.sh` sobre `reel-remezcla.mp4`.

## El guion

Tabla VOZ | PANTALLA, una fila por frase corta (un corte cada 2 s más o menos), en bloques `## HOOK`, `## CUERPO`, `## COMENTA`, `## SÍGUENOS`.

- **VOZ:** `X: frase` o `B: frase` (o el id del personaje en mayúsculas, p. ej. `ANA: frase`). X es el primero de `personajes.lista` (izquierda) y B el segundo (derecha). Sin marca, habla B.
- **PANTALLA:** `ESCENA: … TEXTO: "…" PERSONAJE: …` y, dentro de PERSONAJE, la puesta en escena:
  - `PLANO: X`, `PLANO: B` o `PLANO: los dos` (vale también el nombre o el id del personaje). Sin PLANO, solo el que habla, que es lo normal. Al pasar de X a B (o al revés) hay barrido de cámara;
  - `CARA: borde > risa`: la cara del que habla; con `>` cambia a mitad de frase;
  - `ESCUCHA: aburrido`: la cara del otro, si sale;
  - caras (las 17 del contrato): neutro, sonrisa, risa, listo, borde, esceptico, duda, asombro, susto, grito, aburrido, cansado, triste, asco, mirada, enfadado, orgullo (cada personaje puede tener más, como `firma`);
  - gestos: `saluda`, `señala a un lado`, `señala arriba`, `sonríe` (el resto los pone el motor solo: explica, encoge).
- `ESCENA` se casa con la biblioteca por sus frases (`motor/escenas/catalogo.json`); una que empieza por «la misma» sigue en la anterior.
- Las cifras van en letra en la VOZ (para la síntesis) y en número en el TEXTO. Toda cifra lleva su `.fuente95` en pantalla. La pantalla se tiene que entender sin la voz.

## La puesta en escena (v2, 1-nov-2026)

- **Lo normal: sale uno solo y la cámara barre al otro cada vez que cambia quién habla.** Los dos juntos solo cuando el guion lo pide (`PLANO: los dos`), para una reacción o el cierre.
- Medio cuerpo, cortados por abajo: X abajo a la izquierda, B abajo a la derecha (`config.base.json` → `huecos`; el punto del personaje que cae ahí es su `ancla`, en su `rig.json`). El que entra lo hace desde su esquina con un muelle.
- Gesticulan mucho: el que habla encadena gestos y mueve las manos al ritmo de las palabras; el que escucha se encoge un poco.
- La cámara no se mueve por su cuenta (`ritmo.deriva` a 1). Los golpes de zoom calcan el original (19-nov-2026, `motor/calco.py`): solo donde el reel original tiene un movimiento o un zoom, alineado por frase; si el original apenas se mueve, el nuestro tampoco. Cada cosa que pasa suena en su segundo (la ventana que se abre, el corte a vídeo real, las cifras, el cierre) y pop en cada palabra clave.

## El estilo: escritorio de los 90

- **El fondo es el de la cuenta** (`estilo.fondo` → `plantillas/fondos/<nombre>/`): `prado-win98` (prado verde bajo cielo azul, dibujado aquí en SVG, con paralaje en los barridos) o `liso`. Sus parámetros, en su `fondo.json`; la cuenta puede tocarlos con `estilo.fondo_ajustes`.
- **Barra de tareas de Windows 98** abajo: Inicio, un botón por personaje (`<Nombre>.exe`, se hunde cuando sale), la ventana de la escena y el reloj. Arriba a la derecha, el indicador del sistema (`<NOMBRE>.EXE`, o `estilo.sistema`), que se completa a lo largo del vídeo.
- **Cada escena es UNA metáfora visual grande** dentro de ventanas Windows 98: se abren desde su icono, se minimizan, se arrastran; errores que llueven; cursor que hace clic; barras de progreso; sellos.
- **Ayudas para escenas** (en `motor/index.plantilla.html`): `PIX("carpeta", 6)` iconos pixel, `PIXART("hucha", 12)` ilustraciones pixel grandes, `ANIM95(tl)` (abrir, minimizar, arrastrar, teclear, clic, casillas), `ICONO('hucha')`, `TIRA()`, `TIPOS95()` y las clases `.w95`, `.estado95`, `.fuente95`. Los dibujos pixel de cada personaje (`pjB`, `pjBCara`, `pjBMini`, `pjX`…) llegan con su `rig/pix.js`; sin él, sale un muñeco genérico.
- **Textos de la cuenta en las escenas:** `{{PJ_B}}`, `{{pj_b}}`, `{{PJ_B_MAY}}`, `{{PJ_X}}`, `{{SISTEMA}}`, `{{BIO}}`, `{{MARCA}}`, `{{INSTAGRAM}}`, `{{AVISO_LEGAL}}`: `construir.py` los cambia por los de `config.json → textos`. Una escena nueva que nombre a un personaje usa estas marcas, nunca el nombre escrito.
- **Aviso legal** fijo abajo (`cuenta.yaml → aviso_legal`). **Subtítulos** en IBM Plex Mono, en cajita clara, la palabra que suena invertida. **Fuentes** OFL en `motor/fuentes/`.
- **Sin cifras inventadas**: flechas, barras y símbolos; los números, solo reales y con fuente.
- La biblioteca de escenas (`motor/escenas/`, 95+) nació con la primera cuenta (economía): úsala si casa y dibuja las tuyas si no.

## El diagrama de quesitos (vídeos de repartos)

En los vídeos de «tanto % a esto y tanto a esto otro», una ventana `Reparto.xls` con una tarta 3D se queda en pantalla desde que sale hasta el final, por encima de las escenas y por debajo de personajes, rótulos y subtítulos. La piden marcas **al final de la celda PANTALLA** (después de PERSONAJE, PLANO y CARA); el tiempo lo marca la voz de esa fila. Lo hacen `motor/quesito.py` (lee el guion) y `motor/quesito.js` (lo dibuja).

- `QUESITO: grande · Tu sueldo neto`: sale grande y todo gris; lo de detrás del «·» es el todo.
- `QUESITO: 50 % lo básico (casa, carro=súper, coche=transporte) · Fuente: …`: rellena su porción con su color y su cifra; los dibujos van a la leyenda cuando se dice su rótulo; la fuente, en la barra de abajo. `50-60 %` es un tramo (franja rayada hasta el 60); `~10 %` es «alrededor de».
- `QUESITO: mira 1 ?` resalta el tramo 1 (con «?», un interrogante). `QUESITO: añade 1 (recibo=cuota) = nuevo nombre`. `QUESITO: parte 1 30 % alquiler` raya una parte del tramo. `QUESITO: sello REFERENCIAS, NO REGLAS FIJAS`. `@palabra` hace esperar a esa palabra.
- `QUESITO: esquina` lo manda a la esquina (casi nunca hace falta: si la fila siguiente no lleva marca, se va solo). En la esquina tapa ese rincón de la escena: las escenas de un vídeo con quesito lo dejan libre.

## La voz

- **Cada personaje tiene su motor** (`voz/config.json` de su carpeta): `f5` (clona una referencia; **no comercial**), `chatterbox` (clona; MIT), `kokoro` (voz de catálogo) o `say` (pruebas). `proyecto.py` pone la del hueco B en la raíz de `config.json → voz` y la del X en `voz.x`, y suma sus diccionarios de pronunciación.
- `motor/voz.py` saca cada frase de la columna VOZ, aplica la pronunciación, genera, transcribe para comprobar y repite las que no casan (hasta `voz.intentos`). **Caché por texto:** una frase ya hecha con el mismo texto se reutiliza aunque cambie de fila; `--todo` lo regenera todo y `--juntar` solo vuelve a juntar.
- **F5:** cada oración aparte y, con `trocea_comas`, cada trozo entre comas, unidos con `pausa_coma` (0,15 s) y `pausa_punto` (0,22 s): F5 no para en las comas y pega las palabras. Red de seguridad por letras (`seg_por_letra_min`). No dice bien un «Qué» al principio de oración ni las oraciones de 2-3 palabras: el guion lo evita.
- **Chatterbox:** la frase entera (ya hace sus pausas); se le corta la cola al final de su última palabra y la sílaba suelta que arranca después (`cola_suelta`).
- Al juntar: cada frase a `nivel_lufs` (más el `realce_db` de su personaje, p. ej. +5), su `tempo` (atempo, sin cambiar el tono), su `filtro` y su `tono`; se aprieta (`aprieta`) y entre frases quedan `pausa_frases` s. `pausa_antes` (`{"fila": s}`) deja más hueco antes de una fila si el whoosh se come la primera sílaba.
- Una referencia buena: 6 a 10 s, oración completa, transcripción literal (`.txt` al lado) y 1 s de silencio al final. Siempre con permiso de quien habla.

## Muchos vídeos a la vez

- **La GPU es una y la voz es el cuello de botella:** toda voz pasa por `kit/cola_gpu.py` (cola con turno; los retoques `--solo` van delante de las voces enteras).
- Escenas con voz de prueba mientras espera; cuando llega la buena, solo quedan `--retranscribir`, el check y el render.
- Render con `kit/con_render.py` (2 a la vez, `RENDER_HUECOS`).

## Si algo falla

- `Falta personajes/<id>/…`: no se ha ejecutado `motor/proyecto.py` (o la cuenta cambió).
- `El personaje del hueco X no deja ningún objeto con montar()`: su rig no cumple el contrato (`python3 <repo>/personajes/validar.py <carpeta>`).
- Sin rig, el motor vuelve al SVG por piezas (`personaje.svg` con los 13 ids del Prompt 11) del kit original.

Licencias de GSAP, fuentes y sonidos: `LICENCIAS.md`.
