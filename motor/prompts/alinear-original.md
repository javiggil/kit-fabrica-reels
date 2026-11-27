Alinea un reel original con el guion que se ha escrito copiándolo. Lo lanza la fábrica sin nadie delante: nadie va a contestarte preguntas. Solo hay que leer y escribir un JSON; no abras ni toques nada más.

El guion nuestro sigue las ideas del original en el mismo orden, pero está en otro idioma, lo dicen dos personajes y mete piques, aclaraciones, un COMENTA y un SÍGUENOS que el original no tiene. Lo que sirve es saber **qué frase del original dice lo mismo que qué fila nuestra**, para copiar los movimientos de cámara del original en el sitio justo.

## Frases del original (número, segundos, texto que ha oído Whisper)

{{FRASES}}

## Filas de nuestro guion (número, bloque, voz)

{{FILAS}}

## Cómo

- Empareja cada frase del original con la fila nuestra que cuenta lo mismo (la misma idea, la misma cifra, el mismo ejemplo). Varias frases seguidas pueden ir a la misma fila, y una fila puede no tener frase (un pique, un COMENTA, un SÍGUENOS).
- El orden se respeta: si la frase 5 va a la fila 7, la frase 6 no puede ir a una fila anterior a la 7.
- Una frase que no tiene nada parecido en el nuestro (una muletilla, un «sígueme» del original que no casa, una broma que no se ha copiado) se deja fuera.
- El hook del original va con nuestras filas del bloque HOOK.

## Salida

Escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{"parejas": [[0, 1], [1, 1], [2, 3]], "notas": "una frase"}
```

Cada pareja es `[número de frase del original, número de fila nuestra]`, en orden.
