# Crear un personaje nuevo

Guía paso a paso (y el prompt para Claude Code) para crear con el usuario un personaje **nuevo y original** que cumpla `personajes/CONTRATO.md` y sirva en `plantillas/solo`, `plantillas/dupla` y `miniaturas/`.

## Reglas que no se saltan

1. **Original.** Nada de personajes con dueño (series, películas, cómics, videojuegos, mascotas de marcas), nada de personas reales (famosos, políticos, el vecino) y nada de «parecido a…» o «al estilo de…» de un personaje concreto. Si el usuario lo pide, se dice que no y se propone algo propio.
2. **El usuario aprueba cada paso** antes de pasar al siguiente: descripción, bocetos, rig, carta y voz. Nada se da por bueno sin su «sí».
3. **Nunca se toca un personaje existente** (su dibujo, su rig, su cara, su voz, sus archivos) sin que su dueño lo pida expresamente. Un personaje nuevo va en su propia carpeta nueva.
4. **La voz:** o la grabación propia de alguien que da su permiso (el usuario o quien él diga, con su consentimiento), o una voz sintética de catálogo (Kokoro). Nunca se clona la voz de nadie sin permiso, ni la de un famoso.
5. **Fuera del repo.** La carpeta va en `personajes.dir` de la cuenta. Ni el rig, ni los dibujos, ni la carta, ni la voz entran en git.

## Pasos

### 1. Descripción (texto, sin dibujar)
Con el usuario: qué papel tiene en la cuenta (`explica` o `contrapunto`), con quién comparte vídeo y cómo se llevan, cómo habla (registro, muletillas, lo que nunca dice), dos o tres rasgos recurrentes, y cómo es: silueta (que se distinga del otro personaje a primera vista, solo por la sombra), edad aproximada, ropa, 4-6 colores con su hex, un detalle que lo identifique. Salen tres propuestas cortas y distintas; el usuario elige una (o mezcla) y la aprueba.

### 2. Bocetos SVG
Tres bocetos en SVG (viewBox 520 × 640, pies en y = 625, de cuerpo entero y de frente o tres cuartos) en una hoja HTML que se abre en Chrome y se le pasa al usuario como imagen. Trazo de tinta uniforme, colores planos, la cabeza legible a 200 px. Se itera hasta que el usuario aprueba uno. Después, la **hoja de modelo**: de frente, señalando a un lado, señalando arriba, saludando, y la cara con las 17 expresiones del contrato. Aprobación.

### 3. Rig con la API del contrato
- `rig/cara-<id>.js`: la cara como función de parámetros (`<Cara>.svg(params)`) y la tabla `<Cara>.EXPR` con las 17 caras (`neutro, sonrisa, risa, listo, borde, esceptico, duda, asombro, susto, grito, aburrido, cansado, triste, asco, mirada, enfadado, orgullo`) y las propias que quiera.
- `rig/rig-<id>.js`: `window.Rig<Id> = { montar(caja, R, OP) → { render(t) } }`, con el esqueleto por tiempo (pies plantados, cadera, columna, cabeza con retraso), brazos con los 6 gestos (`reposo, lado, arriba, saluda, explica, encoge`), las 5 bocas, parpadeos y `Dupla.para` cuando `R.dupla`. Todo función pura del tiempo.
- `rig/rig.json` (nombre, archivos, global, ancla en la boca, mira, cara para las portadas) y, si quiere, `rig/pix.js` (icono, cara y mini en pixel).
- Se valida: `python3 personajes/validar.py <carpeta>` tiene que decir «CUMPLE el contrato». Se le enseña al usuario una hoja de poses (modo dupla en los dos huecos y las 17 caras) y aprueba.

### 4. CARTA.md
Quién es, papel, cómo habla, rasgos, cómo es, cómo se mueve, voz (ver contrato, §2). El usuario la aprueba: es lo que leerá la receta de los guiones.

### 5. Voz
- **Grabación propia (con permiso):** 6-10 s de una oración completa, con 1 s de silencio al final, en `voz/referencia/<id>.wav` y su texto literal en `<id>.txt`. Se apunta en la carta quién es y que ha dado permiso. Motor `chatterbox` (MIT, apta para una cuenta que factura) o `f5` (no comercial).
- **Sintética:** `kokoro` con una voz de catálogo y su `tono`/`velocidad`/`filtro`.
- `voz/config.json` según el contrato. Tres frases de prueba con `say`/el motor elegido; el usuario las escucha (con QuickTime) y elige.

### 6. Prueba en un vídeo
Una cuenta de prueba con el personaje, `python3 plantillas/nuevo-proyecto.py --cuenta … --destino /tmp/prueba-<id> --guion <guion corto>`, voz de prueba, `motor/hacer-reel.py`, `npx hyperframes@0.8.142 check` y una hoja de snapshots; y una portada con `miniaturas/portada.py`. El usuario lo ve y da el visto bueno final.

## Prompt para Claude Code

Copia esto en una sesión de Claude Code abierta en el repo de la fábrica:

```
Vamos a crear un personaje NUEVO y ORIGINAL para la cuenta <nombre> siguiendo personajes/crear-personaje.md y personajes/CONTRATO.md.
Reglas: nada de personajes con dueño ni de personas reales, ni «parecidos»; no toques ningún personaje existente; la voz, o
grabada con permiso o sintética de catálogo; todo va en <personajes.dir>/<carpeta-nueva>/ y nada entra en el repo.
Ve paso a paso y para en cada uno hasta que yo diga «aprobado»:
  1) tres propuestas de descripción (papel, cómo habla, rasgos, silueta, colores con hex) y elijo;
  2) tres bocetos SVG (viewBox 520 x 640, pies en y 625) en una hoja HTML que me enseñas como imagen; luego la hoja de modelo
     con poses y las 17 caras;
  3) el rig con la API del contrato (cara-<id>.js, rig-<id>.js con window.Rig<Id>, rig.json, pix.js opcional) y
     python3 personajes/validar.py <carpeta> hasta que cumpla; me enseñas una hoja de poses;
  4) CARTA.md;
  5) la voz (te digo si es mi grabación con permiso o sintética) y voz/config.json, con tres pruebas que escucho;
  6) un vídeo corto de prueba con plantillas/ y una portada con miniaturas/, en /tmp.
Al final, dime qué añadir a cuentas/<nombre>/cuenta.yaml (personajes.lista) sin escribirlo tú.
```
