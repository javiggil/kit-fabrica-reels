Mira el HOOK del reel original del que sale un guion de {{MARCA}} y apunta todo lo que el original enseña en pantalla para que el hook se entienda. Lo lanza la fábrica sin nadie delante: nadie va a contestarte preguntas.

Guion: {{GUION}}
Hook del original (según la ficha del guion): {{HOOK_FICHA}}
Vídeo original: {{ORIGINAL}} (mide {{ANCHO}} × {{ALTO}} px)
Fotogramas del principio, dos por segundo (el nombre lleva el segundo): {{FOTOGRAMAS}}
Hoja con todos ellos: {{HOJA}}
Lo que se oye, con sus tiempos:

```
{{TRANSCRIPCION}}
```

Archivo de salida: {{SALIDA}}

## Qué hacer

1. Decide dónde acaba el hook: la primera frase o el primer intercambio que engancha, según la transcripción y la ficha. Apunta ese segundo en `hook_hasta_s`. Solo cuenta lo que pasa hasta ahí.
2. Mira la hoja y, donde dudes, el fotograma suelto con Read. Puedes sacar más con `ffmpeg -ss <s> -i {{ORIGINAL}} -frames:v 1 <ruta>.png` dentro de {{CARPETA}}.
3. Apunta cada elemento de pantalla:
   - **texto:** rótulos, titulares, frases escritas, carteles y letreros que se leen. Copia el texto tal cual, tradúcelo al {{IDIOMA}} y di de qué segundo a qué segundo se ve.
   - **imagen:** foto, captura, gráfico, portada, logo, mapa o documento que se enseña como tal. Di de qué segundo a qué segundo se ve y dónde está, en porcentajes del fotograma, para poder recortarla.

## Qué NO se apunta

- Los subtítulos que repiten lo que se está diciendo.
- La marca de agua, el usuario de la cuenta y los botones de la aplicación.
- Las personas y el decorado: eso va en `clave_visual`.

## La clave visual

En `clave_visual` escribe, en una o dos frases, qué se ve en el original que hace que el hook se entienda sin explicarlo: quién es quién, dónde están y qué acaba de pasar. Si el hook dice «¿adónde se ha ido?», di quién se va, cómo se le reconoce y en qué segundo se marcha.

No inventes nada: si no hay ningún texto ni imagen, `elementos` se queda vacío.

## Salida

Escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{
  "hook_hasta_s": 5.5,
  "elementos": [
    {
      "tipo": "texto",
      "original": "FACTORY",
      "traduccion": "FÁBRICA",
      "desde_s": 0.0,
      "hasta_s": 5.5,
      "donde": "cartel a la derecha del político"
    },
    {
      "tipo": "imagen",
      "descripcion": "captura de un titular de prensa",
      "desde_s": 1.0,
      "hasta_s": 3.5,
      "fotograma_s": 2.0,
      "recorte_pct": {"x": 10, "y": 20, "ancho": 80, "alto": 30}
    }
  ],
  "clave_visual": "…",
  "notas": "una frase"
}
```
