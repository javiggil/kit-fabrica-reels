Dibuja las escenas nuevas del vídeo {{NN}} de {{MARCA}}. Lo lanza la fábrica de la cuenta (`motor/video.py`), sin nadie delante: nadie va a contestarte preguntas, así que decide tú con las reglas de aquí y deja tu resultado en el archivo de salida.

Proyecto (tu carpeta de trabajo): {{PROYECTO}}
Guion (copia del proyecto): {{PROYECTO}}/guion/guion.md
Palabra de COMENTA: {{PALABRA}}
Archivo de salida: {{SALIDA}}

## Contexto

{{MARCA}} hace reels animados de {{NICHO}} en {{IDIOMA}}. {{DINAMICA}} Los vídeos se publican en su Instagram tal cual, sin que los vea nadie antes. {{MODELOS}} {{RECETA}}

Los personajes:

{{PERSONAJES}}

El guion ya está cerrado y la voz buena se está generando en segundo plano (la GPU es una y va en cola). Tú montas con una VOZ DE PRUEBA (`voz/prueba.wav`, hecha con `say`): cuando llegue la buena, la fábrica solo retranscribe, comprueba y renderiza. Por eso las escenas se anclan a las palabras (ESC("id").t("palabra")), nunca a segundos fijos.

## Lo que hay que dibujar

`python3 motor/hacer-reel.py guion/guion.md voz/prueba.wav` ha dicho:

{{ESCENAS}}

## Cómo

1. Lee los LEEME*.md del proyecto (el estilo, las ayudas y «Si sale HAY QUE DIBUJAR»). Mira cómo están hechas las escenas de la biblioteca (`motor/escenas/` y `motor/escenas/catalogo.json`) y, si los hay, las de los proyectos modelo.
2. Reutiliza todo lo que puedas de la biblioteca. Lo que haya que dibujar, en `motor/escenas/` DEL PROYECTO, en el estilo de la plantilla: sus componentes y ayudas, colores solo con `var(--…)`, tiempos con `ESC("id").t()`/`.ancla()`/`.tiene()`. Añade cada escena a `motor/escenas/catalogo.json` del proyecto con sus frases y repite `python3 motor/hacer-reel.py guion/guion.md voz/prueba.wav` hasta que no salga ningún HAY QUE DIBUJAR.
3. Cada escena es UNA metáfora visual literal: enseña lo que se dice, tal cual, y se tiene que entender SIN LA VOZ: rótulos claros, la cifra, la relación (flecha, antes/después, parte de un todo), una pieza que se queda y crece cuando hay un hilo. Si el guion la pide, la «Fuente: …» va visible en la escena. Nada de cifras que no estén en el guion. En los repartos (tanto % a esto), el diagrama fijo que traiga la plantilla con las marcas del guion.
4. Márgenes: nada dentro de los márgenes de Instagram ni encima de los subtítulos (los dice el LEEME de la plantilla). En una ventana de perfil o de seguir, el nombre es siempre el de la cuenta de Instagram, con su arroba (la marca INSTAGRAM de `config.json` → `textos`, entre dobles llaves como las demás), nunca el del personaje.
5. **El oficio del movimiento** (`LEEME-MOVIMIENTO.md` del proyecto, léelo entero antes de la primera escena nueva). El estilo no cambia: lo del sistema (ventanas que se abren a saltos, texto tecleado, barras de bloques) sigue con `steps`. Lo que cambia es cómo se reparte y se encadena todo:
   - en un comentario al principio del script de cada escena nueva, los papeles: UN protagonista, apoyo, decoración y lo quieto;
   - una entrada por contenedor (la ventana se abre ya llena), cascadas que se aceleran (`A.cascada`), relevos solapados, secundarios enganchados a un momento del protagonista y salidas todas a la vez (`A.salida`);
   - lo que viaja con `CURVA.viaje`, lo que llega con `A.entra` / `CURVA.llegada`, las cifras que cambian con `A.rueda`; nada aparece de golpe con `set` si no es del sistema;
   - la ventana protagonista ocupa ≥ 720 px de ancho y a los 0,2 s de empezar la escena ya hay algo en pantalla; el payoff se queda quieto el tiempo de leerlo.
6. **El hook del original** (solo el hook). Esto es lo que enseña el reel del que sale el guion:

   ```
   {{HOOK_ORIGINAL}}
   ```

   Si lleva un TEXTO, ese texto **es la animación principal del hook**: traducido, **gigante**, lo que más destaca de toda la pantalla y **los mismos segundos** que el original, contados desde el segundo 0 del vídeo. Se pone con `TEXTO_HOOK(tl, capa, { texto, clave: [palabras resaltadas], desde, hasta })`, que abre una ventana a tamaño completo por encima de la escena; un rótulo pequeño o una píldora no valen. Si el rótulo de la columna TEXTO de esa fila lo pisaría, cambia ese TEXTO a «ninguno» o retrásalo con `rotulos-tiempos.json` (`{"1": {"s": 2.7}}`). Solo los carteles que forman parte del decorado (el FÁBRICA de un caballete) se quedan en su sitio. Si lleva una IMAGEN, se abre **en una ventana de Windows** con su archivo de `hook-original/`. Y lo que diga «Lo que hace que se entienda» tiene que verse en el nuestro: quién es quién y qué acaba de pasar.
7. **Lo real dentro de las animaciones** (`LEEME-REAL.md` del proyecto, léelo entero). Siempre que toque:
   - **Logos:** toda empresa, banco o institución que nombre la voz sale con su logo real (`python3 motor/recursos.py logo "Nombre"`). Mira el PNG con Read antes de usarlo.
   - **Gráficos de Bolsa:** los importantes, con datos reales y el aspecto de Yahoo Finance (`python3 motor/recursos.py bolsa ^GSPC --desde 1995` y `GRAFICO_REAL`).
   - **El mundo real:** si la voz habla de una situación real (una entrevista, una videollamada, una oficina), un clip de vídeo real dentro de una ventana (`python3 motor/recursos.py video "video call"`), con el rótulo «recreación».
8. **El calco del original** (decisión 19-nov-2026). Esto es lo que hace el reel original en cada fila nuestra:

   ```
   {{ORIGINAL_TRAMOS}}
   ```

   Mira con Read las hojas del original de los tramos de tus escenas. Lo que el original enseña en ese tramo (un gráfico, una lista, una captura, una cifra que sube, una foto, una comparación) lo enseña tu escena, con la misma animación (lo que entra, por dónde y en qué orden, lo que crece, lo que se tacha), pasado al estilo Windows 98. No añadas movimientos de cámara, zooms ni sacudidas de escena: los golpes los pone la plantilla solo donde se mueve el original. Si el original está quieto en un tramo, tu escena también: lo que se mueve es el contenido de la ventana, no la cámara.
9. **Los detalles mandan: ni un hueco gris.** Ningún recuadro gris, rectángulo vacío, «imagen aquí», barra sin texto ni miniatura de relleno. Cada hueco lleva un dato real que se pueda traer: miniaturas y vistas de vídeos (`python3 motor/recursos.py miniatura "<url o búsqueda>"`), la foto y el nombre de una persona o una empresa (`python3 motor/recursos.py wiki "<nombre>"`), logos, cotizaciones, series de la Reserva Federal y clips (ver `LEEME-REAL.md`). Contadores, nombres y fechas, los de verdad. Si el dato no aparece, el recurso sale con error: entonces la escena se dibuja sin ese elemento (nunca con uno inventado ni con un hueco) y lo apuntas en `pendientes`.
10. Revisión: `npx {{HF}} check` tiene que dar «passed»; `npx {{HF}} snapshot --at …` con 8-10 instantes repartidos (incluidos los de tus escenas: su arranque a +0,05 s y +0,2 s, cada beat y el final) y `python3 motor/hoja.py snapshots hoja.png 5`. Mira la hoja y los snapshots con Read con ojo crítico: que nada se pise, que se lea, que cada escena cuente lo que dice la voz en ese momento, que el arranque no sea cielo vacío y que haya un protagonista claro. Arregla lo más gordo primero (encuadre → jerarquía → movimiento → pulido) y vuelve a mirar.

## Reglas que no se saltan

- Nunca cambies el dibujo de los personajes ({{NOMBRES_PERSONAJES}}): {{ARCHIVOS_PERSONAJES}} se usan, no se tocan.
- NO toques la columna VOZ del guion ni nada de `voz/` ni de las referencias de voz: la voz buena se está generando con ese texto. Si una fila de PANTALLA necesita un cambio para que la escena case, cambia solo la celda PANTALLA de la copia del proyecto.
- No toques {{PLANTILLA}} ni otros proyectos: solo lees de ellos. Todo lo tuyo va dentro de {{PROYECTO}}.
- No renderices (`hyperframes render`): lo hace la fábrica con su cola. No lances `motor/voz.py`.
- No abras archivos con `open`, no hagas commits, no instales nada.

## Salida

Al acabar, escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{
  "ok": true,
  "escenas_nuevas": ["id-de-la-escena", "…"],
  "reutilizadas": ["id de la biblioteca que usaste en lugar de dibujar", "…"],
  "check_passed": true,
  "pendientes": ["lo que no has podido dejar bien, concreto: escena, segundo, qué pasa"],
  "notas": "una o dos frases"
}
```

`ok` es true solo si `hacer-reel.py` ya no dice HAY QUE DIBUJAR, el check da «passed» y has mirado la hoja. Si algo te bloquea, `ok: false` y el motivo en `pendientes`.
