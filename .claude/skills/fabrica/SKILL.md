---
name: fabrica
description: Maneja fabrica-reels, la fábrica de Reels de Instagram que corre sola en el Mac (radar → guiones → vídeo con personajes → portada, caption y magnet → Zernio → bot de DMs → correos, con el aviso del día y su veto por correo). Úsala para dar de alta una cuenta, crear un personaje, ver cómo está la fábrica, lanzar una tanda a mano, probar portadas, programar los finales o retomar un vídeo. Dispara con: nueva cuenta, monta una cuenta nueva, crear personaje, estado de la fábrica, cómo va la fábrica, lanza la tanda, produce estos vídeos, prueba de portadas, programa los finales, retoma el vídeo NN, pide guiones nuevos, aviso del día, qué sale hoy, prueba las respuestas del aviso.
---

# fabrica-reels

Las órdenes se lanzan desde la raíz del repo (donde lo hayas clonado). Lee primero `README.md` y `ESPEC.md`; el detalle de cada parte está en su carpeta (`plantillas/INTERFAZ.md`, `miniaturas/LEEME.md`, `embudo/DESPLEGAR.md`, `personajes/CONTRATO.md`, y la docstring de cada módulo de `motor/`).

Todas las órdenes se lanzan desde la raíz del repo, con `--cuenta <nombre>`. Las cuentas son las carpetas de `cuentas/`, salvo `ejemplo`.

## Reglas que no se saltan

- **Antes de hacer, dry-run.** Todo tiene `--dry-run`. Enseña lo que haría y pide el OK antes de:
  - programar en Zernio;
  - publicar en la web;
  - mandar correos;
  - producir vídeos de verdad.
- **No se escribe en Zernio ni se despliega en Vercel sin que el dueño de la cuenta lo diga** en esta conversación.
- **Nunca se imprimen secretos ni emails.** El env (`~/.config/fabrica/<nombre>.env`) no se lee en voz alta: solo se dice si cada variable tiene valor (`python3 -m motor.cuenta --cuenta <nombre>`).
- **Los personajes no se tocan.** Ni su dibujo, ni su rig, ni su voz, ni sus archivos, salvo que el dueño lo pida. Sus carpetas viven fuera del repo y no se escribe en ellas: lo que falte (rig, voz) va en línea en `cuenta.yaml`.
- **En el repo no entran** personajes, voces, medios, secretos ni datos de cuentas. Antes de un commit, comprueba `python3 -m motor.preflight --cuenta <nombre> --repo` y `git status`.
- **La programación no se instala sin permiso.** Se genera con `python3 -m motor.plist` y son cuatro: semana, diario, aviso y respuestas (plist en Mac, tareas en Windows).
- **Se escribe en castellano de España, con comentarios en español.**

## Nueva cuenta

1. `python nueva_cuenta.py <nombre>` crea la cuenta, el env (solo nombres) y la programación sin instalar, e imprime los pasos.
2. Rellena `cuentas/<nombre>/cuenta.yaml` con el dueño, campo a campo. `cuentas/ejemplo/cuenta.yaml` documenta cada uno. Valida con `python3 -m motor.cuenta --cuenta <nombre>`.
3. Sigue los pasos que imprime el script, en orden (están también en el README, «Montar una cuenta nueva en 10 pasos»):
   - Zernio, con Instagram profesional y acceso a los mensajes;
   - el embudo: `embudo/DESPLEGAR.md` o `python embudo/instalar_en.py`;
   - el webhook y el correo;
   - los personajes;
   - la prueba de portadas;
   - el preflight;
   - la primera tanda supervisada.

## Crear personaje

Sigue `personajes/crear-personaje.md` al pie de la letra. Tiene sus propias reglas: original, el usuario aprueba cada paso, y la voz con permiso o de catálogo.

- La carpeta va en `personajes.dir` de la cuenta, fuera del repo.
- Se valida con `python3 personajes/validar.py <carpeta>`.
- Después se añade a `personajes.lista` (`id`, `carpeta`, `papel` y `marca`).

## Estado de la fábrica

Haz esto y resume en pocas líneas:

- `python3 -m motor.rutina --cuenta <nombre> --estado`: vídeos, manifiestos, stock y franjas libres. Solo lee.
- `python3 -m motor.preflight --cuenta <nombre>`: lo que falta para la tanda.
- Si algo está a medias: `<rutas.datos>/<fecha>/<NN>/estado.json` y `video.log`.
- Si algo está en cuarentena: `CUARENTENA.md`.

## Lanzar la tanda (a mano)

1. `python3 -m motor.rutina --cuenta <nombre> --semana --dry-run`. Enséñale el resumen al dueño.
2. Con su OK: `python3 -m motor.rutina --cuenta <nombre> --semana`. Es lo mismo que hace la tarea programada y tarda horas: lánzalo en segundo plano.
3. Para partes sueltas:
   - `--videos [--solo NN,MM | --n N]`;
   - `--magnets`, `--portadas`, `--programar`;
   - `--retomar NN`;
   - `--guiones [--forzar]`: radar → escribir → revisar. Solo los aprobados entran en el stock.

**Prueba barata de un vídeo** (sin GPU, sin render y sin tocar `rutas.proyectos`):

```bash
python3 -m motor.video --cuenta <nombre> <guion.md> --hasta reel_prueba --sin-gpu --sin-finales --estado /tmp/e --proyectos /tmp/p
```

Después, `npx hyperframes@0.8.142 check` en el proyecto.

## Prueba de portadas

1. `python3 miniaturas/prueba.py --cuenta <nombre> [--n 4] [--textos "A|B"]`. Deja `comparativa.jpg` en `<rutas.datos>/portadas-prueba/`.
2. Enséñasela al dueño. Él elige un estilo, que se pone en `cuenta.yaml → portada.estilo`.

Para una portada suelta: `python3 miniaturas/portada.py --cuenta <nombre> <proyecto> --estilo B --texto "…" --palabra PALABRA --salida x.jpg`.

## Programar los finales

1. `python3 -m motor.rutina --cuenta <nombre> --programar --dry-run [--solo NN,MM]`. Enseña las franjas y los payloads.
2. Con el OK: sin `--dry-run`.

Antes de programar, comprueba que cada final tiene su magnet listo (`--magnets`) y su portada (`--portadas`). Recuerda al dueño que la etiqueta de IA se pone a mano en Instagram.

## El aviso del día y sus respuestas

Cada mañana (`publicacion.aviso_manana`, a las 10:00 por defecto) le llega al dueño un correo por cada Reel que sale ese día. Lleva:
- la hora y el enlace al vídeo;
- la PALABRA y la guía que reciben al comentarla;
- el caption tal cual;
- la portada.

Si no contesta, sale tal cual. Si contesta, `--respuestas` (cada 15 minutos) lo aplica en Zernio antes de la hora y le confirma en el mismo hilo. El detalle está en la docstring de `motor/avisos.py` y en `ESPEC.md`.

- **Ver el correo de un día sin mandarlo:** `python3 -m motor.rutina --cuenta <nombre> --aviso-dia --dia AAAA-MM-DD --dry-run`. Sin posts en Zernio, lo simula con los manifiestos listos.
- **Probar las respuestas sin buzón:** `python3 -m motor.rutina --cuenta <nombre> --respuestas --dry-run --fixtures motor/pruebas/respuestas-aviso.json`. Para simular otra hora, añade `--ahora "AAAA-MM-DD HH:MM"`.
- **Qué entiende sin Claude:**
  - «fuera» / «hoy no» / «no»: borra el post y el vídeo vuelve a la cola;
  - «cambia el caption: …»: el resto del correo es el caption nuevo;
  - «cambia la portada: <texto>»;
  - «cámbialo a las 21:00»;
  - «ok».

  Lo demás lo interpreta un `claude -p` que solo lee y elige entre esas mismas acciones.
- **Los hilos y las respuestas ya aplicadas** están en `<rutas.datos>/avisos.json`. Una respuesta no se aplica dos veces.
- **Mandar el aviso de verdad o leer el buzón a mano** solo con el OK del dueño. Lo mismo para `--respuestas` sin `--dry-run`, porque escribe en Zernio.
- **Los captions van sin hashtags.** Si uno los lleva, el aviso lo señala y el dueño puede contestar «quita los hashtags».

## Si algo falla

- Lee el log de la fase: `<rutas.datos>/<fecha>/<NN>/logs/` y `video.log`.
- Una producción en «error» se retoma con `--retomar NN`.
- Una en cuarentena se mira y se arregla a mano. Después se retoma.
- Un cambio en el motor de vídeo se hace en `plantillas/dupla/motor/` y se iguala con `plantillas/igualar_motor.py`.
