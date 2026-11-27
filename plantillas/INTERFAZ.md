# plantillas/ · interfaz con el motor de la fábrica

Lo que espera recibir una plantilla de vídeo y lo que devuelve. Lo usa `motor/video` (y quien monte un vídeo a mano). En una línea: **se copia `plantillas/<p>/` al proyecto y se ejecuta su `motor/` igual que `plantilla-dupla` hoy**, con un paso previo, `motor/proyecto.py`, que mete los personajes y la config de la cuenta.

## Qué hay

```
plantillas/
  INTERFAZ.md          esto
  nuevo-proyecto.py    copia plantillas/<p>/ al destino y ejecuta su motor/proyecto.py (lo normal)
  igualar_motor.py     copia dupla/motor a solo/motor (son el mismo motor)
  dupla/               2 personajes (X a la izquierda, B a la derecha): LEEME.md, CLAUDE.md, config.base.json, ejemplo/, motor/
  solo/                1 personaje (en el hueco B): lo mismo, con su config.base.json
  fondos/<nombre>/     fondo.js (dibuja y mueve el fondo) + fondo.json (paleta recomendada y parámetros): prado-win98, liso
  kit/                 cola_gpu.py (cola de la GPU), con_render.py (2 renders a la vez), exportar.py (música + -9 LUFS), remezcla.py (rehace el audio de un reel ya renderizado), guias.sh, …
```

Ninguna plantilla lleva personajes, dibujos, voces ni música: todo eso vive fuera del repo y lo pone la cuenta.

## Entrada

1. **La cuenta** (`cuentas/<nombre>/cuenta.yaml` o la ruta de un yaml; también `FABRICA_CUENTA`). Se usa:
   - `personajes.dir` + `personajes.lista` (1 → `solo`, 2 → `dupla`). Por cada personaje: `id`, `carpeta`, `papel` y, opcional, `rig: {…}` y `voz: {…}` en línea, con el mismo formato que `rig/rig.json` y `voz/config.json` (solo para personajes que aún no los tienen; ver `personajes/CONTRATO.md`).
   - `idioma` (transcripción, `lang`, voz), `aviso_legal` (abajo en todo el vídeo), `marca`, `instagram`, `nicho`.
   - `estilo.plantilla` (si no, por el número de personajes), `estilo.fondo` (por defecto `prado-win98`), `estilo.musica` (ruta FUERA del repo).
   - Opcionales que esta plantilla entiende (no están en el ejemplo de ESPEC): `estilo.musica_db` (volumen de la música, -12), `estilo.colores` (paleta, manda sobre la del fondo), `estilo.fondo_ajustes` (parámetros del fondo), `estilo.sistema` (el indicador de arriba; por defecto `<NOMBRE DEL HUECO B>.EXE`), `estilo.bio` (la línea del perfil en las escenas de síguenos; por defecto `nicho`), `estilo.palabra_defecto`, `voz.pronunciacion` (diccionario común de la cuenta) y el resto de `voz:` de la cuenta (lo común del motor de voz: `pausa_frases`, `silencios`, `nivel_lufs`…; va sobre `config.base.json` y lo de cada personaje manda).
2. **El guion** (`--guion`, se copia a `guion/guion.md`): tablas VOZ | PANTALLA con `ESCENA: … TEXTO: "…" PERSONAJE: …` y, en PERSONAJE, `PLANO:`, `CARA:`, `ESCUCHA:`; marcas `QUESITO:` al final de PANTALLA. Quién habla: `X:` / `B:` (o el id del personaje en mayúsculas); sin marca, B. La «Palabra de COMENTA» de la ficha es la `--keyword`.
3. **La voz:** la genera la propia plantilla (`motor/voz.py`, con el motor de cada personaje) o llega hecha (`voz/voz.wav`, wav de 16 bits; p. ej. una de prueba con `say`).

## Pasos (lo que ejecuta motor/video)

```
# 1. proyecto (copia + personajes + fondo + kit + config.json + fabrica.json)
python3 <repo>/plantillas/nuevo-proyecto.py --cuenta <nombre> --destino <rutas.proyectos>/NNN-slug --guion <guion.md> [--plantilla solo|dupla] [--dry-run]
#    a mano es lo mismo:  cp -R <repo>/plantillas/<p>/ <destino>/  &&  cd <destino>  &&  python3 motor/proyecto.py --cuenta <nombre> --repo <repo> --guion <guion.md>

cd <destino>
# 2. voz (cola de GPU; una voz entera ~30 min con F5/Chatterbox; los retoques --solo van delante)
python kit/cola_gpu.py --log voz.log -- ~/venvs/voz/bin/python motor/voz.py guion/guion.md   # (en segundo plano: nohup … & en Mac, start /b en Windows)
~/venvs/voz/bin/python motor/revisa_voz.py guion/guion.md            # → «Regenerar: 3,7» y «Reescribir: …»
python kit/cola_gpu.py -- ~/venvs/voz/bin/python motor/voz.py guion/guion.md --solo 3,7 --intentos 6
# 3. montaje
python3 motor/hacer-reel.py guion/guion.md voz/voz.wav --keyword PALABRA [--retranscribir]   # «HAY QUE DIBUJAR» → dibujar y repetir
npx hyperframes@0.8.142 check                                         # tiene que dar «Check passed»
npx hyperframes@0.8.142 snapshot --at 1,8,16,27 && python3 motor/hoja.py snapshots hoja.png 5
# 4. render y entrega
python kit/con_render.py -- npx hyperframes@0.8.142 render --quality looks --fps 30 --no-browser-gpu --output reel.mp4
python3 motor/verificar.py reel.mp4 voz/voz.wav
python kit/exportar.py reel.mp4 "<config.json → ritmo.musica.archivo>" <ritmo.musica.volumen_db>   # → reel-final.mp4
```

`motor/proyecto.py` se puede repetir (por ejemplo, si cambia la cuenta): vuelve a copiar los rigs y a escribir `config.json`; no toca `voz/`, `guion/` ni las escenas dibujadas. Todos los scripts nuevos tienen `--dry-run`.

## Salida (en la carpeta del proyecto)

| Archivo | Qué es |
|---|---|
| `config.json` | generado (base + cuenta). No se edita: se cambia `cuenta.yaml` o `config.base.json` |
| `fabrica.json` | de qué cuenta, repo y plantilla salió, y cuándo |
| `personajes/<id>/*.js` | copia de los `.js` del rig (y `pix.js`) de cada personaje: nada más de su carpeta |
| `fondo/`, `kit/` | el fondo de la cuenta y los scripts del kit |
| `voz/voz.wav`, `voz/lineas/NN.{wav,txt}` | la voz entera y cada frase (caché por texto) |
| `datos-reel.js`, `escenas-plan.json`, `index.html`, `compositions/` | el montaje (se regeneran con `hacer-reel.py`) |
| `reel.mp4` → `reel-final.mp4` | el render y el final con música |

Para la fábrica, el resultado útil es `reel-final.mp4` (y la duración en `datos-reel.js → duracion`). `hacer-reel.py` sale con código ≠ 0 si algo falla; «HAY QUE DIBUJAR» no es un fallo, pero el vídeo no se renderiza hasta dibujarlas (el esqueleto se ve con el rótulo «ESCENA POR DIBUJAR»).

## Contrato con los personajes

Lo detalla `personajes/CONTRATO.md` y lo comprueba `personajes/validar.py <carpeta>`. Lo que usa la plantilla:
- `rig/rig.json` → `archivos` (orden de carga), `global` (el objeto con `montar`), `nombre`, `ancla`, `mira`, `tamano`, `alias`, `pix`;
- el rig: `montar(caja, R, OP) → { render(t) }`, las 17 caras con nombre, los 6 gestos y las 5 bocas;
- `voz/config.json` → motor y ajustes de la voz; la referencia se queda en su carpeta.

`proyecto.py` comprueba con Node que los dos personajes no dejan los mismos globales (chocarían en la misma página).

## Fondos

`fondos/<nombre>/fondo.js` define `window.FONDO_MONTA(elemento, parámetros) → mueve(cx, t)` (función pura del tiempo); `fondo.json` lleva `colores` (paleta recomendada para ese fondo) y `parametros`. Uno nuevo se hace copiando `liso/` y cambiando el dibujo. Lo usan también las portadas (`miniaturas/`).

## Lo que no hace

- No escribe guiones (eso es `guiones/`) ni elige la PALABRA (la da el guion).
- No publica ni sube nada: deja el MP4 en el proyecto; copiarlo a `rutas.finales` es cosa de `motor/video`.
