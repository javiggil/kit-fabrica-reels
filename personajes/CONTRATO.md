# Contrato de personaje

Qué tiene que tener la carpeta de un personaje para que lo usen `plantillas/` (vídeos) y `miniaturas/` (portadas). Lo comprueba `python3 personajes/validar.py <carpeta>`; lo lee `personajes/fabrica_personajes.py`.

**Los personajes viven FUERA del repo** (`cuenta.yaml → personajes.dir`). En el repo no entra nunca un rig, un dibujo, una carta ni una voz. Al preparar un proyecto, `motor/proyecto.py` copia al proyecto solo los `.js` del rig (y `pix.js`).

## 1. La carpeta

```
<personajes.dir>/<carpeta>/
  CARTA.md               quién es, cómo habla, papel, rasgos (lo lee la receta del guion)
  rig/rig.json           el manifiesto del rig (abajo)
  rig/<nombre>.js        el rig: uno o varios .js (p. ej. cara-<nombre>.js y rig-<nombre>.js)
  rig/pix.js             opcional: su icono pixel, su cara pixel y su mini (escenas y barra de tareas)
  voz/config.json        su voz (abajo)
  voz/referencia/…       solo si la voz clona una grabación: el .wav y su .txt literal (con permiso; nunca en git)
  imagenes/              opcional: la carta en imagen, bocetos, hojas de modelo
```

En `cuenta.yaml` cada personaje es `{id, carpeta, papel}`: `id` corto en minúsculas (también es su marca en el guion: `ID: frase`), `papel` = `explica` (el que cuenta) o `contrapunto` (el que pregunta, pica o corrige). Con dos, el primero de la lista va a la izquierda (hueco X) y el segundo a la derecha (hueco B); con uno, va en el hueco B.

## 2. CARTA.md

Texto libre, pero con estas partes (la receta del guion las busca):
- **Quién es** y su **papel** en la cuenta (explica | contrapunto) y con el otro personaje.
- **Cómo habla:** registro, muletillas, lo que nunca dice, cómo pica o cómo corrige.
- **Rasgos** recurrentes (lore) que el guion puede usar.
- **Cómo es** (silueta, colores) y **cómo se mueve**, para quien retoque el rig.
- **Voz:** qué motor y de dónde sale la referencia (y que hay permiso).

## 3. rig/rig.json

```json
{
  "nombre": "Ana",
  "archivos": ["cara-ana.js", "rig-ana.js"],
  "global": "RigAna",
  "ancla": [260, 290],
  "mira": "izquierda",
  "tamano": 1.0,
  "cara": { "centro": [260, 262], "medio": [86, 92] },
  "alias": ["ana", "la vecina"],
  "pix": "pix.js"
}
```

| Clave | Qué es | Por defecto |
|---|---|---|
| `nombre` | cómo se llama en pantalla (botón `<Nombre>.exe`, textos de las escenas) | el `id` con mayúscula |
| `archivos` | los `.js` del rig **en orden de carga** (la cara antes que el cuerpo) | cada `rig-<s>.js` que tenga su `cara-<s>.js` |
| `global` | el objeto de `window` con `montar()` | el que aparece nuevo al cargar |
| `ancla` | punto del dibujo (viewBox 520 × 640) que cae en el sitio del hueco en los vídeos; normalmente la boca | `[260, 290]` |
| `mira` | hacia dónde señala el gesto `lado` sin espejo (`izquierda` del espectador o `derecha`); el motor le da la vuelta para que mire al centro | `izquierda` |
| `tamano` | multiplica la escala del hueco (1,1 = un 10 % más grande) | `1.0` |
| `cara.centro`, `cara.medio` | centro de la cara y medio ancho/alto (unidades del dibujo): lo usan las portadas para colocarlo y comprobar que se ve | `[260, 262]`, `[88, 96]` |
| `alias` | otras palabras con las que el guion lo nombra en `PLANO:` | `[]` |
| `pix` | archivo con sus dibujos pixel | `pix.js` si existe |

## 4. La API del rig

El rig es JavaScript sin dependencias (ni red, ni módulos) que se carga con `<script>` en la página del vídeo y en la de la portada.

- **Deja en `window` un objeto con `montar(caja, R, OP) → { render(t) }`**, con un nombre propio (`RigAna`, `CaraAna`): si los dos personajes de una dupla usan el mismo global, chocan (`proyecto.py` lo comprueba y para). No pisa `Dupla`, `PIX`, `PIXART`, `gsap` ni nada que empiece por `FABRICA`/`__fabrica`.
- **`render(t)` es una función pura del tiempo:** el mismo `t` pinta lo mismo, en cualquier orden (el render salta de un fotograma a otro). Nada de `Math.random`, `Date.now`, `requestAnimationFrame` ni estado que dependa del fotograma anterior (los muelles se calculan por tiempo).
- **Dibujo:** un `<svg viewBox="0 0 520 640">` dentro de `caja` (598 × 736 px, es decir × 1,15), con **los pies en y = 625** y el origen de transformación de la caja en los pies: `caja.style.transformOrigin = '299px 719px'`. Puede salirse de la caja (`overflow: visible`).
- **R** (el plan del vídeo, lo saca `preparar.py` de la voz): `duracion`, `dupla` (bool), `escenas [{s, e, id}]`, `turnos [[ini, fin, hueco]]`, `palabras [{t, s, e}]`, `parpadeos [[t, dur]]`, `boca [[t, forma]]`, `gestos [[ini, fin, gesto, hueco]]`, `planos [[ini, fin, 'X'|'B'|'XB', quien habla, [caras], cara al escuchar]]`.
- **OP** (opciones del hueco): `quien` (`'X'` | `'B'`), `espejo`, `plano {ancla, pantalla, escala, salida}`, `energia`, y en modo sin dupla `posiciones`, `grande`, `dxIzq`.
- **Con `R.dupla`** el rig usa `window.Dupla.para(R, OP)` (lo da el motor, `plantillas/dupla/motor/dupla.js`): le devuelve su plan propio (su boca solo en sus turnos, sus gestos y palabras), `estado(t)` (transform, visible, filter de la caja: entrar y salir por su esquina, barridos, encogerse al escuchar) y `caras` (lista `[t, nombre]` de las caras por fila), que se mezclan con `Dupla.mezclaCara(caras, TABLA, BASE, t)`. Sin `R.dupla`, se coloca solo con `posiciones`.
- **Caras con nombre (obligatorias, las 17):** `neutro, sonrisa, risa, listo, borde, esceptico, duda, asombro, susto, grito, aburrido, cansado, triste, asco, mirada, enfadado, orgullo`. Cada una tiene que cambiar el dibujo (la sonda la compara con una cara inventada). Puede tener más (`firma`, `escucha`…): el guion las pide igual con `CARA:`.
- **Gestos (los 6):** `reposo, lado` (señala a un lado, hacia la escena), `arriba` (señala arriba), `saluda, explica` (manos que acompañan) y `encoge` (encoge los hombros, en las preguntas). Llegan en `R.gestos`; los encadena el motor.
- **Boca (las 5 formas):** `cerrada, entreabierta, abierta, redonda, sonrisa`. Llegan en `R.boca` con su tiempo; el rig solo las dibuja (los visemas los saca `preparar.py` de las sílabas y la onda).
- **Parpadeos:** `R.parpadeos`. Respiración, cabeceo con cada palabra y botes de risa, por su cuenta y por tiempo.

## 5. rig/pix.js (opcional)

Sus dibujos pixel para las escenas (`data-pix="pjB"`, `data-art="pjBCara"`, `data-art="pjBMini"`) y para su botón de la barra de tareas. Sin él sale un muñeco genérico.

```js
window.PIX_PERSONAJE = {
  icono: ["....kkkk....", "...kssssk...", ...],              // filas de letras (k tinta, s piel, b acento, r alarma, w papel, g gris…; «.» vacío)
  cara: [36, 40, (H) => { H.e(18, 17, 11, 12, "s"); ... }],  // [ancho, alto, dibujo con H.r/H.e/H.o/H.p/H.l]
  mini: [16, 26, (H) => { ... }],                            // de cuerpo entero, pequeño
};
```

Los colores son las letras de `PIX`/`PIXART` del motor (`plantillas/dupla/motor/index.plantilla.html`), así cambian con la paleta de la cuenta.

## 6. voz/config.json

```json
{ "motor": "chatterbox", "referencia": "referencia/ana.wav", "velocidad": 1.0, "semilla": 7,
  "chatterbox": { "exaggeration": 0.5, "cfg_weight": 0.5 }, "tempo": 1.0, "tono": 1.0, "filtro": null,
  "pronunciacion": { "iPhone": "áifon" } }
```

| Motor | Qué es | Claves |
|---|---|---|
| `chatterbox` (**por defecto**) | clona `referencia` (Chatterbox Multilingual es-ES, MIT: vale para uso comercial) | `referencia` (+ `.txt`), `chatterbox.exaggeration`, `chatterbox.cfg_weight`, `semilla` |
| `f5` | clona `referencia` (F5-Spanish, **CC-BY-NC 4.0: solo uso NO comercial**; para una cuenta que factura o vende, usa `chatterbox` o `kokoro`) | `referencia`, `texto_referencia` (o el `.txt` al lado), `velocidad`, `semilla`, `trocea_comas`, `sin_pausas` |
| `kokoro` | voz de catálogo, no clona a nadie (Apache 2.0) | `voz` (p. ej. `em_alex`), `velocidad`, `tono`, `idioma` |
| `say` | la voz del Mac, para pruebas | `voz` (p. ej. `Mónica`), `velocidad` |

Comunes: `tempo` (velocidad al juntar, sin cambiar el tono), `tono`, `filtro` (cadena de filtros de ffmpeg), `pronunciacion` (cómo se le escribe a la voz lo que no se lee en castellano; se suma al de la cuenta). `referencia` es relativa a `voz/`; se queda ahí (el proyecto apunta a ella, no la copia). **Una voz clonada es siempre de alguien que ha dado su permiso**, con su grabación de 6-10 s, oración completa, transcripción literal y 1 s de silencio al final.

## 7. Personajes de antes del contrato

Si una carpeta aún no tiene `rig/rig.json` o `voz/config.json`, la fábrica:
- deduce `archivos` (cada `rig-<s>.js` con su `cara-<s>.js`; `dupla.js` nunca: es del motor) y usa las anclas por defecto;
- sin `voz/config.json`, usa `say` (solo vale para pruebas; `validar.py` lo da como error);
- acepta lo que falte **en línea en la cuenta**, con el mismo formato: `- {id: ana, carpeta: ana, papel: explica, rig: {ancla: [250, 140]}, voz: {motor: say}}`.

Lo bueno es escribir `rig/rig.json` y `voz/config.json` en la carpeta (con permiso de su dueño: son archivos nuevos, no tocan el dibujo) y quitar lo de la cuenta.

## 8. Reglas

- **Nunca se toca un personaje existente** (dibujo, rig, cara, voz) sin que su dueño lo pida. Añadir `rig.json`, `pix.js` o `voz/config.json` también se pregunta.
- **Personajes originales:** nada de personajes con dueño (de series, marcas, juegos) ni de personas reales, ni «parecidos». La voz clonada, solo con permiso de quien habla.
- Todo `.js` del rig es del personaje y vive en su carpeta; el motor no lleva nada de ningún personaje.

## 9. Validar

```
python3 personajes/validar.py <carpeta> [--id ana] [--json]
```

Comprueba la carpeta, `CARTA.md`, `rig.json`, `voz/config.json` y, cargando el rig en Node con un DOM de mentira (`personajes/sonda.js`), que deja un objeto con `montar()`, que pinta en modo solo y en los dos huecos de la dupla, que es determinista y que las 17 caras, los 6 gestos y las 5 bocas cambian el dibujo. Sale con 0 si cumple (puede haber avisos) y con 1 si no.
