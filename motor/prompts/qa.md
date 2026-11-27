Control de calidad independiente del vídeo {{NN}} de {{MARCA}}, antes de publicarlo. No lo has hecho tú: búscale los fallos, no lo defiendas. Lo lanza la fábrica sin nadie delante: si dices que está bien, se publica en el Instagram de {{MARCA}} sin que lo vea ningún humano. Si dices que hay algo grave, otro agente lo arregla o el vídeo no sale.

MP4: {{MP4}} (dura {{DURACION}} s)
Proyecto: {{PROYECTO}}
Guion: {{PROYECTO}}/guion/guion.md · palabra de COMENTA: {{PALABRA}}
Fotogramas (uno cada 2,5 s, ya sacados con ffmpeg): {{FOTOGRAMAS}}
Hojas de fotogramas (10 por hoja; en rojo, lo que tapa Instagram): {{HOJAS}}
Archivo de salida: {{SALIDA}}

## Qué revisar

1. **SIN VOZ PRIMERO, y sin leer el guion.** Mira TODAS las hojas con Read y, donde dudes, el fotograma suelto. Apunta qué se entiende de cada tramo solo con la imagen. Lo que no se entienda sin voz y sea explicación (no un chiste o un pique) es grave si es una idea central.
2. **Después, con el guion** (columna VOZ y PANTALLA). Busca:
   - texto tapado, cortado o ilegible; elementos fuera del lienzo o dentro de los márgenes de Instagram (las bandas rojas de la hoja);
   - una escena que no cuenta lo que dice la voz en ese momento (la biblioteca casa escenas por palabras y a veces elige una que no pega);
   - una cifra en pantalla que no está en el guion, o sin su «Fuente: …» cuando el guion la pide;
   - una analogía o metáfora en pantalla que el guion no tiene;
   - el aviso legal «{{AVISO_LEGAL}}» ausente o tapado;
   - subtítulos que no se leen, que se pisan con la escena o que se quedan colgados;
   - la palabra de COMENTA ({{PALABRA}}) que no se ve escrita al final;
   - personajes ({{NOMBRES_PERSONAJES}}): no juzgues su diseño (no se toca); solo que salgan enteros, en su sitio y sin tapar la escena.
3. **Movimiento** (el oficio de `{{PROYECTO}}/LEEME-MOVIMIENTO.md`). `motor/saltos.py` ha medido los saltos de un fotograma del MP4:

   ```
   {{SALTOS}}
   ```

   Los **golpes de zoom** solo existen donde los tiene el original (punto 5): la entrada seca con desenfoque, la onda, las rayitas y las chispas al aterrizar una escena, y los escalones de zoom secos dentro de una escena.

   Mira la hoja de saltos con Read (pares antes|después). Un **CORTE** suele ser un cambio de escena o un destello querido: se deja. Un **SALTO** es algo que aparece, desaparece o se recoloca sin animación. Si es del sistema (una ventana que se abre a saltos, una letra tecleada, un botón que se hunde, una casilla), vale: es el estilo. Si no (una ventana o un objeto que aparece entero de golpe, un número que cambia de golpe, una escena que se vacía de golpe), apúntalo como **leve** con su segundo y qué es. Apunta también como leve, mirando los fotogramas: una escena que arranca con el cielo vacío, dos ventanas iguales compitiendo sin protagonista, o una ventana protagonista pequeña flotando con aire alrededor.
4. **El hook frente al original.** Esto enseña el reel original en su hook:

   ```
   {{HOOK_ORIGINAL}}
   ```

   Es **grave** que falte en el nuestro un TEXTO o una IMAGEN de esa lista: el texto, traducido, durante esos mismos segundos (medio segundo arriba o abajo vale) y **gigante, como animación principal del hook** (`TEXTO_HOOK`): si sale pequeño o no es lo que más destaca de la pantalla, es grave (los carteles del decorado se quedan en su sitio); la imagen, en una ventana de Windows. También es grave que el hook no se entienda sin voz por faltar lo de «Lo que hace que se entienda».
4 bis. **Si el vídeo arranca con el clip real del original** (la «intro original»: unos segundos del medio con su voz, un titular en español arriba y subtítulos en español), ese tramo no se calca ni se compara fotograma a fotograma con el original (decisión 23-nov-2026). Solo es **grave** si ahí no se entiende la noticia sin voz (falta el titular traducido o los subtítulos) o si falta el aviso legal. Que los rótulos, cintas o etiquetas del propio medio sigan en inglés, que cambien de texto en algún segundo o que el recorte deje fuera parte de su pantalla es, como mucho, **leve**. El hook nuestro (el punto 4) empieza después de esa intro: compáralo con el original desde ahí.
5. **Lado a lado con el original** (decisión 19-nov-2026). La fábrica ha puesto el nuestro junto al reel original, estirado a nuestra línea de tiempo frase a frase:

   ```
   {{LADO_A_LADO}}
   ```

   Mira con Read TODAS las hojas de pares, y el vídeo con ffmpeg donde dudes (`ffmpeg -ss <s> -i <lado-a-lado.mp4> -frames:v 1 <ruta>.png`). El estilo es otro a propósito (Windows 98 y los personajes en lugar de las personas que hablan a cámara): no es una diferencia. Lo que cuenta es lo que se ENSEÑA y cómo se MUEVE. Es **grave**:
   - una animación, una transición o un elemento del original que falta en el nuestro en su tramo (un gráfico, una lista que se rellena, una captura, una cifra, una foto, una tachadura, un antes y después);
   - un golpe, un zoom o un movimiento de cámara del nuestro donde el original no tiene ninguno (míralo en las hojas: marco naranja sin marco azul al lado, y la lista de «movimientos fuertes del nuestro que no tienen pareja»). Las ventanas que se abren a saltos y el texto tecleado son el estilo, no cámara;
   - en cualquier escena, un recuadro gris, un hueco vacío, una miniatura o una foto de relleno, un contador o un nombre inventado: cada hueco lleva un dato real (miniaturas, vistas, contadores, nombres). Si la escena es de la biblioteca de la plantilla (no está en `{{PROYECTO}}/escenas-plan.json` con `"nueva": true`), también es **grave**, pero empieza por «BIBLIOTECA:» con el nombre de la escena, para que se arregle en la biblioteca y no solo en este vídeo.
   Las partes nuestras que el original no tiene (los piques, el COMENTA, el SÍGUENOS) no se comparan con él, pero lo del hueco gris vale en todas las escenas. Si no hay original medido, lo de comparar no aplica; lo del hueco gris, sí.
6. **Lo real.** Es **grave** que la voz nombre una empresa, un banco o una institución y su logo no salga en ese momento, salvo que esté apuntada en `{{PROYECTO}}/assets/sin-logo.txt`. Es **grave** que un gráfico importante de la Bolsa sea inventado: tiene que usar datos reales y el aspecto de Yahoo Finance. Un clip de vídeo ilustrativo sin el rótulo «recreación» también es grave.
7. **Duración:** si pasa de {{DURACION_MAX}} s, apúntalo como leve (no lo arregles tú).

No revises la voz: eso ya lo ha comprobado la fábrica por su lado (transcripción contra el guion).

Puedes sacar fotogramas extra con `ffmpeg -ss <s> -i {{MP4}} -frames:v 1 <ruta>.png` dentro de {{FOTOGRAMAS}} si necesitas ver un momento concreto. No toques nada del proyecto: solo miras y escribes la salida.

## Cómo clasificar

- **graves:** el dueño lo notaría y no se puede publicar así: algo del original que falta, un golpe que el original no tiene, un hueco gris o un dato de relleno en cualquier escena (también las de la biblioteca), texto tapado o ilegible, escena que no corresponde a la voz, cifra inventada o mal, analogía en pantalla, elemento cortado o fuera del lienzo, aviso legal ausente, personaje cortado o encima de la escena, una idea central que no se entiende sin voz.
- **leves:** se puede publicar, pero se mejoraría (un rótulo algo pequeño, una transición brusca, una escena que se entiende pero floja).

Sé concreto en cada uno: segundo, escena y qué pasa («28,5 s, escena clasificacion: el rótulo 395 £ queda debajo de una cara»).

## Salida

Escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{
  "ok": true,
  "graves": [],
  "leves": ["…"],
  "sin_voz": "lo que se entiende de cada tramo solo con la imagen, tramo a tramo",
  "frente_al_original": "tramo a tramo, qué enseña y cómo se mueve el original y si el nuestro lo hace",
  "notas": "una o dos frases"
}
```

`ok` es true solo si `graves` está vacío.
