# Motor de miniaturas (portadas de Reel 1080 × 1920)

Saca la portada de cada vídeo de una cuenta con el estilo de sus vídeos: el escritorio de los 90 con el fondo de la cuenta, Plex Mono, VT323 y los rigs de sus personajes **tal cual** (copiados de su carpeta, nunca tocados). Funciona con 1 o 2 personajes.

## Uso

```
python3 miniaturas/portada.py --cuenta <nombre | cuenta.yaml> <guion.md | carpeta del proyecto> --salida portada.jpg \
    [--estilo A|B|C] [--texto "..."] [--palabra PALABRA] [--cara borde] [--dry-run] [--conservar]
```

- **De la cuenta salen** los personajes (`personajes.lista`, por su papel: `explica` | `contrapunto`), el fondo (`estilo.fondo`), la paleta (la del fondo y `estilo.colores`), el aviso legal, el idioma y el estilo (`portada.estilo`). Sin `--estilo` ni `portada.estilo`, el `elegido` de `estilo.json`.
- **El texto lo pasa el motor con `--texto`** (3-6 palabras que den ganas de tocar: preguntas, cifras, frases cortas). Sin `--texto`, el `TEXTO: "…"` de la primera fila del `## HOOK` del guion, acortado con `acortar()` (determinista). Siempre en mayúsculas; si no cabe, se acorta igual.
- **La palabra resaltada** (caja azul, estilos A y B): la cifra (con su ×, %, €…); si no hay, la palabra clave (la de COMENTA: `--palabra`, la del reel montado en `datos-reel.js`, la de la ficha del guion o la de `config.json`) si sale en el texto; y si tampoco, la última palabra con contenido (no cuentan artículos, preposiciones, pronombres átonos ni nexos).
- **El corte de líneas** busca la letra más grande con líneas equilibradas, castiga una línea con una palabra suelta de 1-2 letras y una línea que acaba en una palabra pegada a la siguiente («NADIE TE / CUENTA» → «NADIE / TE CUENTA / ESTO»).
- **`--dry-run`** maqueta y dice qué líneas, qué clave y qué personajes saldrían, sin renderizar.
- **La última línea de la salida es un JSON** para la fábrica: `ok`, `cuenta`, `texto`, `palabra`, `bytes`, `contraste` y `fallos`. El script sale con 1 si algo falla.

## Qué comprueba

- Que el JPG mide 1080 × 1920 y pesa 10 MB o menos (si pesa más, baja la calidad sola).
- Que el texto y la cara de cada personaje caen dentro de lo que se ve en la cuadrícula del perfil: el recorte 4:5 centrado, `y` de 285 a 1635, con 15 px de aire (`zona_segura`).
- Que ninguna cara pisa el texto, y el contraste real de cada caja de texto, medido en la imagen (3 o más).

## Cómo funciona

1. **Maqueta** en `portada.py`: Plex Mono avanza 0,6 em y VT323 0,4 em, así que el ancho es letras × em.
2. **Obra** en `.obra/` (temporal, se borra sola salvo con `--conservar`): `plantilla/portada.html`, `datos-portada.js`, el `fondo.js` de la cuenta (`plantillas/fondos/<nombre>/`), los `.js` del rig de cada personaje y su `pix.js` (icono de la barra), `gsap` y `dupla.js` de `plantillas/dupla/motor/` y las fuentes.
3. **Pose:** cada personaje se pinta en t = 1,5 s con un plan de una fila: sale él solo, nadie habla (la boca es la de la cara) y lleva su gesto. Dónde va su cara lo dice el estilo (`cara_en`); qué punto de su dibujo es la cara lo dice su `rig.json` (`cara.centro` y `cara.medio`, ver `personajes/CONTRATO.md`).
4. **Fotograma** con `npx hyperframes@0.8.142 snapshot --at 1` (unos 3 s por portada) y a JPG con Pillow.

## Los tres estilos (`estilo.json`)

Los personajes se nombran por su **papel** y su **lado** (el lado decide si se le da la vuelta para que mire al centro), nunca por su nombre.

- **A · Titular + el que explica.** El rótulo de los vídeos a lo grande arriba, con la clave invertida en azul, y el que explica grande abajo, señalándolo con cara de borde.
- **B · Los dos y la pizarra.** Una ventana de Windows 98, «Pizarra.txt», con el texto, y debajo el que explica (de borde, a la izquierda) y el contrapunto (escéptico, a la derecha). **Con un personaje** (`personajes_solo`): el personaje, más grande y a la derecha, señalando la pizarra.
- **C · Cifra gigante + el contrapunto pequeño.** La cifra de héroe en VT323 amarillo con contorno de tinta («× 300» → «×300», «90 %» → «90%»); el resto del texto en una píldora, delante o detrás según el orden de la frase; el contrapunto pequeño y asombrado. Sin cifra, o si el texto es una pregunta, el héroe es el texto entero.

Con un solo personaje, ese hace todos los papeles. Posiciones, escalas, gestos, caras y tamaños de letra se cambian en `estilo.json`, no en el código.

## Prueba de estilos

```
python3 miniaturas/prueba.py --cuenta <nombre> [--finales 01-sueldo,08-libre | --n 4] [--estilos A,B,C] \
    [--textos "¿TU SUELDO DA PARA ESTO?|EL ERROR DEL 90 %"] [--salida DIR] [--dry-run]
```

Pinta los estilos sobre N finales de la cuenta (`rutas.finales`; cada uno se casa con su proyecto de `rutas.proyectos` por el tamaño exacto del mp4) y, con `--textos`, cada texto sobre el primero. Deja `<estilo>-<final>.jpg` y la hoja `comparativa.jpg` (cada portada entera y su recorte 4:5) en `<rutas.datos>/portadas-prueba/`. La cuenta elige un estilo y lo pone en `cuenta.yaml → portada.estilo`.

## En Zernio

La portada va en `platformSpecificData.instagramThumbnail` y, si falla, `thumbOffset` hace de respaldo (lo hace `motor/zernio`).
