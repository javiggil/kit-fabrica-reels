Analiza estos reels de Instagram y saca una FICHA de cada uno para que luego se escriba un guion que lo adapte. Es para la cuenta «{{MARCA}}» (@{{INSTAGRAM}}): {{NICHO}}, para {{PUBLICO}}, en {{IDIOMA_NOMBRE}}. Trabajas sin nadie delante: no preguntes, decide.

# Los reels
Están en {{LISTA}} (JSON): para cada uno, su postId, cuenta, URL, interacción, el pie (caption), la transcripción (archivo .txt) y las capturas de los primeros segundos (jpg).
- Lee la transcripción ENTERA de cada uno. Si está vacía, es casi nada o no tiene sentido (reels de música, texto en pantalla, otro idioma mal transcrito), mira sus capturas con Read y el pie.
- Si son más de 8, reparte el trabajo en subagentes (Agent, model "sonnet", de 6 a 8 reels cada uno, en paralelo) con estas mismas instrucciones, y junta lo que devuelvan.

# Los guiones que ya tiene la cuenta
Para no repetir: si un reel cuenta lo MISMO que uno de estos (mismo tema y mismo enfoque, no solo el mismo tema general), pon su número en `repetido_de`.
{{TITULOS}}

# La ficha (una por reel, todos los campos)
- `postId`
- `explica_tema` (true/false): true solo si EXPLICA un concepto, mecanismo o hecho del nicho. False si es trading de señales, venta de cursos, predicciones, motivación vacía, humor sin contenido, música, entrevista sin explicación o publicidad.
- `solo_noticia_de_fuera` (true/false): true si solo cuenta una noticia de otro país sin un mecanismo que se pueda explicar con el país del público como ejemplo.
- `angulo_local`: cómo se contaría con el país del público como ejemplo («general» si ya es universal).
- `encaje` (0-10): cuánto sirve para un guion de esta cuenta (explica algo útil, tiene datos comprobables, se puede animar sin voz).
- `idioma_original`: el idioma del reel.
- `tema_clave`: slug corto en {{IDIOMA_NOMBRE}} (p. ej. interes-compuesto, inflacion, split-de-acciones).
- `tema`: el tema en una frase, en {{IDIOMA_NOMBRE}}.
- `hook_original`: el hook TAL CUAL, en su idioma, copiado LITERAL de la transcripción (las 1-2 primeras frases, unos 3 s). Si el hook es texto en pantalla, cópialo de la captura. Nada de resumirlo ni traducirlo.
- `segundos_hook`: cuántos segundos dura más o menos.
- `analogias_original`: las analogías o metáforas que usa para explicar (lista; vacía si ninguna).
- `orden_ideas`: las ideas EN SU ORDEN, una línea cada una, en {{IDIOMA_NOMBRE}}, con tus palabras.
- `datos`: los hechos y cifras que usa, tal cual, para comprobarlos luego (lista).
- `por_que_funciona`: el porqué concreto (tipo de hook: pregunta, cifra, contraste, curiosidad, prueba social…; estructura; ritmo).
- `repetido_de`: el número del guion existente que ya lo cuenta, o "".
- `motivo`: una línea con por qué sirve o por qué no.

# La salida
Escribe con Write {{SALIDA}} con este JSON (y nada más): `{"fichas": [ {…}, {…} ]}`, una ficha por reel de la lista, sin dejarte ninguno.
