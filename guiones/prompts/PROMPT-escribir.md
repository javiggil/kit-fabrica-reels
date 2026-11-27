Escribe el guion {{NUMERO}} de la cuenta de Reels «{{MARCA}}» (@{{INSTAGRAM}}) y guárdalo con Write en:

{{ARCHIVO}}

Trabajas sin nadie delante: no preguntes nada, decide tú y apunta en la ficha lo que hayas decidido y por qué. No abras archivos con open, no hagas commits y no escribas fuera de ese archivo.

# La cuenta
- Nicho: {{NICHO}}
- Público: {{PUBLICO}}
- Idioma de los guiones: {{IDIOMA_NOMBRE}} ({{IDIOMA}}). Moneda: {{MONEDA}}.
- Aviso legal (va abajo en todo el vídeo): «{{AVISO_LEGAL}}»
- Dinámica de este guion: **{{DINAMICA}}**

# Los personajes (sus cartas)
{{PERSONAJES}}

# La receta de la dinámica «{{DINAMICA}}»
{{RECETA}}

# Las reglas comunes (valen para todas las recetas)
{{COMUN}}

# La referencia: el reel que se adapta
Ficha del radar (en JSON):

```json
{{FICHA}}
```

- Transcripción completa del reel: {{TRANSCRIPCION}} (léela ENTERA: la ficha es un resumen; el hook y el orden de ideas buenos son los de la transcripción).
- Capturas de los primeros segundos (míralas con Read si la transcripción está vacía o es casi nada, o para ver el texto en pantalla del hook): {{CAPTURAS}}

# Lo que ya tiene la cuenta
Palabras de COMENTA ya usadas (no puedes usar ninguna, ni la misma sin tildes): {{PALABRAS_USADAS}}

Guiones que ya existen (si el tema coincide, que el enfoque sea el del reel de referencia, no el de estos): 
{{TITULOS}}

# Cómo
1. Lee la transcripción y las capturas. Saca el hook literal del original (las 1-2 primeras frases, unos 3 s) y su orden de ideas. Si no coinciden con la ficha, manda la transcripción. Los primeros 10 s los dice solo el que explica (reglas comunes, 1 bis): el otro personaje no entra hasta que el que explica lleva al menos 50 palabras.
2. Comprueba con WebSearch cada cifra que vayas a usar (y haz con python3 las cuentas propias). Apunta cada fuente: URL, organismo y fecha del dato.
3. Escribe el guion con la receta y el formato de arriba. El título es «# Guion {{NUMERO}} · <tema en una frase>». La línea de estado es exactamente: «{{ESTADO}}». La leyenda es exactamente: «{{LEYENDA}}».
4. Pasa el check determinista y arregla en el archivo todo lo que salga como ERROR (los avisos, si tienen arreglo fácil):
   `{{CHECK_CMD}}`
   Repite hasta que no quede ningún error.
5. Al acabar, contesta en una línea: la ruta del archivo, la palabra de COMENTA y las palabras habladas.
