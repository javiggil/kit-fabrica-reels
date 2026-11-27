Arregla los fallos graves del vídeo {{NN}} de {{MARCA}}. Lo lanza la fábrica sin nadie delante: nadie va a contestarte preguntas, así que decide tú con las reglas de aquí. Tienes UNA oportunidad: después la fábrica vuelve a renderizar y pasa otro control de calidad independiente; si los graves siguen, el vídeo no se publica.

Proyecto (tu carpeta de trabajo): {{PROYECTO}}
Guion (copia del proyecto): {{PROYECTO}}/guion/guion.md · palabra de COMENTA: {{PALABRA}}
MP4 con los fallos: {{MP4}}
Archivo de salida: {{SALIDA}}

## Los fallos

Qué ha pasado: {{MOTIVO}}

Graves (hay que arreglarlos todos):
{{GRAVES}}

Leves (arréglalos solo si es barato y no arriesga nada):
{{LEVES}}

## Cómo

1. Lee los LEEME*.md del proyecto. Busca la escena de cada fallo en `escenas-plan.json` y en `motor/escenas/` del proyecto.
2. Si tocas el movimiento de una escena (un salto, una entrada, una cascada), hazlo con el oficio de `LEEME-MOVIMIENTO.md` del proyecto y sus ayudas (`A.entra`, `A.cascada`, `A.salida`, `A.rueda`, `CURVA.viaje`), sin tocar lo del sistema Windows 98 que va a saltos a propósito.
3. Si falta un logo, un dato real de Bolsa o un clip de vídeo, consíguelo con `python3 motor/recursos.py` y úsalo como dice `LEEME-REAL.md` del proyecto.
4. **Frente al original** (si el QA dice que falta algo del original o que sobra un golpe). Lo que hace el original en cada fila:

   ```
   {{ORIGINAL_TRAMOS}}
   ```

   Lo que falta del original se dibuja en la escena de esa fila, con su misma animación y en el estilo de la plantilla. Los golpes de zoom no se ponen ni se quitan a mano: los saca la plantilla del original (`original/mapa.json`); si sobra un movimiento, es de la escena (un `scale`, un `x` o una sacudida de toda la escena que el original no tiene) y se quita de la escena. Un hueco gris o un dato de relleno se cambia por el dato real con `python3 motor/recursos.py` (miniatura, wiki, logo, bolsa, fred, video); si no aparece, se quita ese elemento, nunca se inventa.
5. Arregla en el proyecto: la escena (en el estilo de la plantilla, colores con `var(--…)`, tiempos con `ESC("id").t()`), su entrada en `motor/escenas/catalogo.json` si la biblioteca casó una escena que no pega (cambia las frases o dibuja una nueva), o la celda PANTALLA de la copia del guion. Nada dentro de los márgenes de Instagram ni encima de los subtítulos.
6. Vuelve a montar con la voz buena: `python3 motor/hacer-reel.py guion/guion.md voz/voz.wav` (SIN `--retranscribir`: la transcripción ya está bien y es la que ha comprobado la fábrica).
7. `npx {{HF}} check` tiene que dar «passed». Saca snapshots de los momentos arreglados (`npx {{HF}} snapshot --at …`) y míralos con Read con ojo crítico hasta que estén bien.

## Reglas que no se saltan

- Nunca cambies el dibujo de los personajes ({{NOMBRES_PERSONAJES}}): {{ARCHIVOS_PERSONAJES}} se usan, no se tocan.
- NO toques la columna VOZ del guion, ni `voz/`, ni las referencias de voz, ni `config.json` → `voz`: la voz ya está hecha y comprobada. Si un fallo solo se arregla cambiando lo que se dice, no lo arregles: apúntalo en `sin_arreglar`.
- No toques {{PLANTILLA}} ni otros proyectos. Todo lo tuyo va dentro de {{PROYECTO}}.
- No renderices (`hyperframes render`) ni exportes: lo hace la fábrica con su cola en cuanto acabes.
- No abras archivos con `open`, no hagas commits, no instales nada.

## Salida

Al acabar, escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{
  "ok": true,
  "arreglados": ["cada grave arreglado: qué era y qué has cambiado"],
  "sin_arreglar": ["cada grave que no has podido arreglar y por qué"],
  "check_passed": true,
  "notas": "una o dos frases"
}
```

`ok` es true solo si `sin_arreglar` está vacío y el check da «passed».
