Arregla dos cosas del guion {{ARCHIVO}} de {{MARCA}}, y nada más. Lo lanza la fábrica sin nadie delante: nadie va a contestarte preguntas. Edita el archivo en su sitio con Edit.

## Las dos reglas (decisión 19-nov-2026)

1. **Los primeros 10 segundos, solo {{EXPLICA}}** («en los primeros 10 s no podemos meter la dinámica de personajes, se mete después, eso nunca. Porque nos cargamos todo el enganche»). Del 0 al 10 habla solo {{EXPLICA}} (`{{EXPLICA_ET}}:`) y sale solo él en plano: el hook y la entrada en materia, como el original. La primera fila de {{CONTRAPUNTO}} (`{{CONTRAPUNTO_ET}}:`) y cualquier `PLANO: los dos` van **después de al menos {{MIN_PALABRAS}} palabras habladas de {{EXPLICA}}**, contando desde la primera fila del HOOK.
2. **Cada pique, una frase de cada uno y listo** («cuando se insultan, solo una cada uno»). Uno pica o corrige y el otro contesta con su mote, y se sigue con la explicación. Nunca tres réplicas seguidas con mote o insulto. Los motes de la cuenta: {{INSULTOS}}. La primera dinámica, la de después de los 10 s, tampoco se alarga: una intervención de cada uno.

Lo que ha dicho el check:

{{ERRORES}}

## Cómo

- **El HOOK no se toca:** ni la VOZ ni la PANTALLA de su fila.
- **Para la regla 1:** lo normal es que la idea que decía {{CONTRAPUNTO}} al principio (una pregunta, una duda, un pique, el «no has saludado») se quite o se mueva más abajo, y que {{EXPLICA}} siga solo con la entrada en materia del original, con las frases que ya hay. Si una idea de {{CONTRAPUNTO}} es necesaria para que sea verdad (una advertencia, una corrección con dato), pasa a {{EXPLICA}} con sus palabras, o se mueve después del umbral. No inventes ideas, cifras ni frases nuevas. Si quitas una pregunta, la fila de {{EXPLICA}} que la contestaba deja de contestarla (fuera «Tú pagas…, Bajito»).
- **Para la regla 2:** quita la tercera réplica con pique o deja en ella solo la explicación, sin el mote.
- Cada fila sigue con su formato `| X: voz | ESCENA: … TEXTO: "…" PERSONAJE: … PLANO: … CARA: … |`. Si cambias quién dice una fila, cambia su `PLANO` y quita su `ESCUCHA` si ya no hace falta. Si quitas una fila, su ESCENA se pierde: si la siguiente decía «la misma…», cámbiala para que se entienda sola.
- Las cifras van en letra en la VOZ y en número en el TEXTO, cada una con su fuente, como estaban. No toques el COMENTA ni el SÍGUENOS salvo por la regla 2.
- Ninguna oración de menos de 4 palabras, ninguna que empiece por «Y» fuera del hook, y la de «Tú» lleva «Pues» delante.
- Al final de la ficha, justo antes de «## HOOK», añade una línea: `- **Primeros 10 s y piques (19-nov-2026):** <qué has movido o quitado, en una frase>.`

## Antes de acabar

Pasa `{{CHECK}}` y mira que ya no salen «entra con solo» ni «tercera réplica». Los demás errores del check no son cosa tuya: no los arregles.

## Salida

Escribe {{SALIDA}} con este JSON (y nada más en ese archivo):

```json
{"ok": true, "cambios": ["qué fila has movido, quitado o cambiado"], "palabras_antes_del_otro": 0, "notas": "una frase"}
```
