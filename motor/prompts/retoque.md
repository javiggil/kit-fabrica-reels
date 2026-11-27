Retoca el vídeo {{NN}} de {{MARCA}} con lo que ha pedido el dueño al revisarlo. Lo lanza la fábrica sin nadie delante: nadie va a contestarte preguntas, así que decide tú con las reglas de aquí.

Proyecto (tu carpeta de trabajo): {{PROYECTO}}
Guion: {{PROYECTO}}/guion/guion.md
MP4 actual: {{PROYECTO}}/reel-final.mp4
Archivo de salida: {{SALIDA}}

## Lo que ha pedido

{{PEDIDO}}

## El hook del original

```
{{HOOK_ORIGINAL}}
```

Si ahí sale un TEXTO, en el nuestro es la animación principal del hook: gigante, con `TEXTO_HOOK(tl, capa, { texto, clave, desde, hasta })`, los mismos segundos que en el original.

## Cómo

1. Lee `LEEME.md`, `LEEME-MOVIMIENTO.md` y `LEEME-REAL.md` del proyecto. Busca las escenas en `escenas-plan.json` y en `motor/escenas/`.
2. Toca solo lo pedido. El resto del vídeo ya está aprobado: no lo rediseñes.
3. Cambia las escenas en `motor/escenas/` del proyecto, nunca solo en `compositions/`. Consigue lo real con `python3 motor/recursos.py` y mira cada logo y cada clip con Read antes de usarlo.
4. Vuelve a montar con `python3 motor/hacer-reel.py guion/guion.md voz/voz.wav`, sin `--retranscribir`.
5. `npx {{HF}} check` tiene que dar «passed». Saca snapshots de cada momento tocado con `npx {{HF}} snapshot --at …` y míralos con Read con ojo crítico hasta que estén bien: que se lea, que nada se pise y que nada entre en los márgenes de Instagram ni encima de los subtítulos.

## Reglas que no se saltan

- No toques la columna VOZ del guion, ni `voz/`, ni `config.json` → `voz`.
- Nunca cambies el dibujo de los personajes ({{NOMBRES_PERSONAJES}}): {{ARCHIVOS_PERSONAJES}} se usan, no se tocan.
- Ninguna cifra ni dato inventado. Si un dato real no se puede conseguir, deja esa escena como estaba y apúntalo en `pendientes`.
- No toques {{PLANTILLA}} ni otros proyectos.
- No renderices ni exportes: lo hace la fábrica cuando acabes. No abras archivos con `open`, no hagas commits, no instales nada.

## Salida

Escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{
  "ok": true,
  "hecho": ["qué has cambiado, escena a escena"],
  "pendientes": ["lo que no se ha podido hacer y por qué"],
  "check_passed": true,
  "notas": "una o dos frases"
}
```
