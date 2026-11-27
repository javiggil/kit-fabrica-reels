# fabrica-reels · especificación común

Es un sistema general para llevar una cuenta de Reels de Instagram en automático:

- radar de reels de otros y guiones que conservan el hook;
- vídeo animado con personajes propios, portada y caption con su PALABRA (siempre);
- lead magnet y programación en Zernio;
- bot de DMs que capta el email;
- correos al dueño de la cuenta con lo programado y lo publicado;
- el aviso del día con veto: cada mañana, un correo por Reel con todo lo que va a salir; si no contesta, sale tal
  cual, y si contesta, se aplica antes de la hora.

Cada cuenta pone sus variables en `cuentas/<nombre>/cuenta.yaml` y sus secretos en `~/.config/fabrica/<nombre>.env`.
Todo lo demás es común. Cómo instalarlo y arrancarlo, en `README.md`.

**Qué entra en el repo y qué no:**

- **Entra:** todo el código, las plantillas, los estilos, los prompts, los `cuenta.yaml` (sin secretos) y la
  documentación.
- **No entra (nunca):** personajes (rigs, dibujos, cartas), voces o grabaciones de referencia, secretos, emails,
  vídeos o medios, ni los datos de cada cuenta (proyectos, finales, estado). Todo eso vive en las rutas que marca
  `cuenta.yaml`.
- Lo garantiza `.gitignore`, junto con el check de `nueva_cuenta.py` y de `motor/preflight.py --repo`.

## Estructura

```
motor/          rutina semanal y diaria, cuenta.py (carga la config), elegir, video, cifras_voz, contenido,
                portadas (llama a miniaturas/), zernio, web (embudo), ritmo, correo, claude_headless, preflight
radar/          radar.py: busca cuentas y reels del nicho y los baja con ig-research (siempre con Chrome) → fichas
guiones/        escribir.py: fichas → guiones con la receta de la cuenta; revisar.py; recetas/{solo,dupla-mal,dupla-bien}.md
plantillas/     solo/ (1 personaje) y dupla/ (2), sin ningún personaje dentro: cargan los de cuenta.personajes
miniaturas/     motor de portadas (estilos A, B y C), parametrizado por cuenta
embudo/         módulo del embudo: app/ (Next desplegable), instalar_en.py <app-next> (lo mete en una web existente)
personajes/     CONTRATO.md (qué tiene que tener la carpeta de un personaje) y crear-personaje.md (guía + prompt)
cuentas/        ejemplo/cuenta.yaml (documentado) y una carpeta por cuenta (solo el yaml y textos)
nueva_cuenta.py  crea la cuenta, el env (solo nombres), la programación y la lista de pasos
motor/plataforma.py  lo que cambia entre macOS, Windows y Linux (Python, PATH, Chrome, fuentes, reposo, voz de prueba)
.claude/skills/fabrica/SKILL.md   la skill para manejarlo con Claude Code
```

## cuenta.yaml (el contrato)

Lo resumido; cada campo está documentado en `cuentas/ejemplo/cuenta.yaml`.

```yaml
nombre: mimarca                   # id corto, [a-z0-9-], igual que la carpeta
marca: "Mi Marca"                 # nombre que se dice
instagram: mimarca
idioma: es-ES                     # castellano de España por defecto
moneda: EUR
nicho: "economía y finanzas personales explicadas"
publico: "España, 20-45 años"
aviso_legal: "Personajes inventados. No es asesoramiento financiero."   # va en el vídeo, la portada, el caption y el magnet
prohibidas: [compra, vende, "invierte en", deberías, "te recomiendo", "es momento"]
radar:
  semillas: []                    # handles de referencia (opcional; si no, los busca el radar)
  hashtags: []
  reels_por_tanda: 20
personajes:
  dir: ~/personajes-de-mi-cuenta  # FUERA del repo
  lista:                          # 1 o 2
    - {id: leo, carpeta: leo, papel: explica, nombre_publico: "el vecino"}    # explica | contrapunto
    - {id: ana, carpeta: ana, papel: contrapunto}
dinamica: dupla-mal               # solo (por defecto) | dupla-mal (se llevan mal, con piques) | dupla-bien (se llevan bien)
lore: []                          # frases o rasgos recurrentes opcionales que la receta puede usar
estilo:
  plantilla: dupla                # solo | dupla (sale de len(personajes.lista) si no se pone)
  fondo: prado-win98              # fondos disponibles en plantillas/fondos/
  musica: ~/ruta/pista.mp3        # FUERA del repo (licencia de la cuenta)
  duracion_max_s: 45
portada:
  estilo: A                       # A | B | C (la elige la cuenta tras la prueba de estilos)
publicacion:
  zona: Europe/Madrid
  tanda: {dia: miercoles, hora: "00:30"}
  aviso_manana: "10:00"           # el aviso del día con veto por correo (null: sin aviso ni respuestas)
  respuestas_cada_min: 15         # cada cuánto se miran las respuestas a esos avisos
  aviso_diario: "21:30"           # correo de lo publicado ese día
  por_dia: 1
  franjas: {"1": ["20:00"], "2": ["13:00", "20:00"]}
  ritmo_auto: true                # sube a 2 y baja a 1 según las métricas por Reel
  etiqueta_ia: manual             # Zernio no la expone para Instagram: se avisa en el correo
zernio: {account_id: "<24 hex>", profile_id: "<24 hex>"}
embudo:
  web_base: https://mi-embudo.vercel.app
  ruta_guia: /guia
  privacidad: /privacidad
  firma: "Leo"                    # cómo firma el bot y la guía
rutas:                            # datos de la cuenta, FUERA del repo
  datos: ~/fabrica-datos/mimarca  # estado, manifiestos, portadas y prueba por defecto
  guiones: <datos>/guiones
  proyectos: <datos>/proyectos
  finales: <datos>/finales
```

Si `rutas.datos` vive en un disco externo, el preflight comprueba que está montado y que tiene sitio.

**El env** (`~/.config/fabrica/<nombre>.env`, permisos 600) lleva:

- `ZERNIO_API_KEY`, `ZERNIO_WEBHOOK_SECRET`, `RECURSOS_SECRET` y `FABRICA_SECRET`;
- `CORREO_A` (si los correos van a otra dirección que la del buzón);
- `CORREO_SMTP_HOST`, `CORREO_SMTP_USER`, `CORREO_SMTP_PASS` (y `CORREO_SMTP_PORT` si no es 465) y
  `CORREO_IMAP_HOST` para leer las respuestas; o bien `CORREO_PUENTE` (ruta a un `enviar.py` compatible, con un
  `leer.py` al lado; ver `motor/correo.py`).

## API en Python común (motor/cuenta.py)

`cargar(nombre) -> Cuenta` lee el yaml y el env, expande `~` y `<datos>`, valida los campos y falla con un mensaje
claro. Expone:

- `c.ruta(...)`, `c.env[...]`, `c.personajes` (rutas absolutas), `c.dinamica`, `c.franjas(por_dia)`;
- `c.normalizar_palabra(p)`: mayúsculas, sin tildes ni puntuación (MILLÓN = MILLON). Es la misma regla que en el
  embudo.

Todo script recibe `--cuenta <nombre>`, o la variable `FABRICA_CUENTA`.

## Contrato fábrica ↔ embudo

- `POST {web_base}/api/recursos` (Bearer `RECURSOS_SECRET`) con
  `{key, palabra, codigo(12 hex), titulo, cuerpo_md, video, activo, textos?}` → `{ok, key, codigo, url[, aviso]}`.
  `textos` son las respuestas del bot de ese vídeo (`publica[]`, `pedir_email[]`, `entrega[]`, `entrega_conocido[]`;
  README, «La voz del bot»): sin la clave se quedan las que hubiera, con `null` se borran;
- `POST {web_base}/api/publicaciones` (Bearer `FABRICA_SECRET`);
- `GET {web_base}/api/leads/recuento?desde&hasta` (Bearer `FABRICA_SECRET`): los leads nuevos por recurso, sin emails;
- `GET {web_base}{ruta_guia}/<codigo>`;
- webhook de Zernio en `POST /api/zernio/webhook`.

## Los gráficos de las guías y el tema win98

- **En el markdown del magnet**, bloques ```` ```grafico ```` con un JSON:
  `{tipo: barras|lineas|quesitos|comparar|tabla|cifra, titulo, unidad, datos: [{etiqueta, valor, hasta?, destacado?, resto?}] o series, nota, fuente: {texto, url}}`.
  La regla está una sola vez, en `embudo/modulo/graficos.ts`: la usa la web para pintarlos y
  `motor/verificar-magnet.mjs` para la puerta. La forma exacta, en `motor/prompts/doctrina-magnet.md` («Los gráficos»).
- **La web** (`Grafico.tsx`) los pinta en el servidor, sin JavaScript: HTML para el texto y SVG solo para las formas,
  con una tabla para lectores de pantalla. Un bloque roto sale como un aviso discreto y la página sigue.
- **La puerta**: cada magnet nuevo lleva de 2 a 4 (`FABRICA_MIN_GRAFICOS`, 2 por defecto), con datos exactos de las
  fuentes que ya cita (o cuentas propias explicadas) y la url de su fuente citada en el texto; el revisor comprueba
  sus cifras.
- **Magnets ya escritos**: `python3 -m motor.rutina --cuenta <c> --graficos --solo NN,MM` (`motor/graficos.py`).
  Inserta los gráficos sin tocar el texto (si el texto cambia, se descarta), pasa la puerta y el revisor de los
  gráficos (`prompts/revisor-graficos.md`) y republica el recurso (upsert por key: el código no cambia). Si no pasa,
  el magnet se queda como estaba. Con `--web-dry-run` no manda el POST.
- **El tema** de `/guia` y `/privacidad` sale de `EMBUDO_TEMA` en la web: `neutro` (por defecto) o `win98` (el
  escritorio de los vídeos con el prado de `plantillas/fondos/prado-win98` en SVG, la guía en ventanas de Windows 98,
  índice, barra de tareas con «Inicio · <marca>.exe» y la hora de `EMBUDO_ZONA`).

## Los nombres que el público no lee (nombre_publico)

Un personaje puede tener un nombre interno (el de los guiones) y otro público. Por ejemplo, el guion dice «X:» y el
público siempre lee «el vecino».

- **En `cuenta.yaml`**, cada personaje puede llevar `nombre_publico`: cómo se le llama en TODO lo que lee el público
  (la guía y sus gráficos, el caption, la portada, los DMs, las respuestas públicas y los votos). Su `nombre` pasa a
  `c.nombres_prohibidos` ({nombre: nombre_publico}); la cuenta puede añadir más con `nombres_prohibidos` (lista o
  mapa).
- **Lo técnico no cambia:** «X:» como hablante, PLANO: X, ESCUCHA: X, `rig-x.js`, el nombre de la carpeta.
- **Los prompts** (magnet, caption, gráficos, textos del bot, revisores, doctrina, respuesta al aviso y la receta de
  los guiones) reciben `{{NOMBRES_PUBLICOS}}` con la regla y la gramática (`Cuenta.nombres_publicos_texto`).
- **La puerta:** `verificar-magnet.mjs --nombres-prohibidos` (título, descripción, texto y cada cadena de los gráficos
  del magnet, el caption y, con `--portada`, su texto) y `embudo_textos.comprobar` / `comprobar_video` (textos de la
  cuenta, votos y textos de cada vídeo) FALLAN si sale el nombre como palabra suelta. La regla está dos veces, igual:
  `motor/cuenta.py → nombres_prohibidos_en` y `nombresProhibidosEn` del verificador. Con sus mayúsculas, fuera de
  URLs y de donde esa palabra es otra cosa (siglo X, Generación X, rayos X, la red social X o un enlace a x.com,
  Alfonso X, «IX-X»). «×» no es X, ni «Windows XP». El aviso del día marca un caption nuevo que lo lleve.

## Contrato de personaje (personajes/CONTRATO.md lo detalla)

```
<dir>/<carpeta>/CARTA.md        quién es, cómo habla, papel, rasgos (lo lee la receta del guion)
<dir>/<carpeta>/rig/*.js        rig con la API que usan plantillas/ (caras con nombre, gestos, boca)
<dir>/<carpeta>/voz/config.json {motor: chatterbox|kokoro|f5|say, ajustes} y voz/referencia/* (nunca en git)
```

El motor de voz por defecto es `chatterbox` (MIT). `kokoro` (Apache 2.0) también vale para uso comercial. `f5` usa
el modelo F5-Spanish, CC-BY-NC 4.0: **solo uso no comercial**. `say` es solo para pruebas.

## Reglas para todos

- No se toca el dibujo de ningún personaje existente.
- No se escriben secretos ni emails en el repo.
- Se escribe en castellano y con comentarios en español.
- Todo script tiene `--dry-run`.
- Nada se publica ni se despliega desde un constructor.

## El aviso del día con veto (motor/avisos.py)

Cada día llega un correo con lo que se va a publicar; si no se contesta, sale tal cual, y si se contesta, se cambia.

- **`--aviso-dia`** (`publicacion.aviso_manana`, 10:00 por defecto). Manda un correo por cada Reel programado ese día
  en Zernio. Lleva:
  - la hora y el enlace al vídeo (el medio del post en Zernio);
  - la PALABRA y la guía que reciben al comentarla (URL y título);
  - el caption completo, tal cual sale;
  - la portada: adjunta si el canal lo admite (SMTP); si no, el enlace público de la portada del post.

  El asunto es «<marca> · hoy a las HH:MM: <título corto>». El Message-ID se guarda en el manifiesto (`aviso`) y en
  `<rutas.datos>/avisos.json` (`hilos`). Si ese día no hay nada, llega un correo corto que lo dice.
- **`--respuestas`** (cada `publicacion.respuestas_cada_min`, del aviso a la última franja + 2 h). Lee las respuestas
  del dueño en esos hilos con `correo.leer_respuestas` (IMAP, o el `leer.py` del puente): solo cuenta lo que manda el
  propio buzón y descarta lo que lleva `cartas-` en el Message-ID, que es del sistema. Las aplica antes de la hora:
  - «fuera»: `DELETE /posts/{id}` y el vídeo vuelve a la cola;
  - «cambia el caption: …»: `PUT /posts/{id}` (`content`) y el `caption.txt`;
  - «cambia la portada: <texto>»: `miniaturas/portada.py --texto`, la sube y hace `PUT` con `instagramThumbnail`;
  - «cámbialo a las 21:00»: `PUT` con `scheduledFor` + `timezone`, y `POST /api/publicaciones`;
  - lo demás: un `claude -p` que solo puede leer (Read, Glob y Grep) y devuelve un JSON con acciones de esa misma
    lista (`motor/prompts/respuesta-aviso.md`). Las aplica Python.

  Siempre contesta en el mismo hilo. Si la respuesta llega tarde (el post ya ha salido o sale en menos de 3 minutos),
  lo dice y no toca nada. Es idempotente: las respuestas aplicadas quedan en `avisos.json` (`vistos`).
- **Pruebas:** `--respuestas --dry-run --fixtures motor/pruebas/respuestas-aviso.json`. Simula las respuestas sin
  leer el buzón.
- **Los captions van sin hashtags.** El prompt y `verificar-magnet.mjs` los rechazan. `zernio.validar_caption` y el
  aviso lo señalan.

## Programación (motor/plist.py)

`python -m motor.plist --cuenta <c> [--salida <carpeta>] [--sistema darwin|win32|linux]` genera (sin instalarlos)
cuatro trabajos por cuenta con el mismo horario: `semana` (la tanda), `diario` (lo publicado), `aviso` (el aviso del
día) y `respuestas`.

- **Mac:** plist de launchd `com.fabrica.reels.<nombre>.<trabajo>.plist`; logs en `~/Library/Logs/fabrica/`.
- **Windows:** un `.xml` del Programador de tareas por trabajo (UTF-16, `schtasks /Create /XML`), más
  `instalar-tareas.cmd` y `quitar-tareas.cmd`; tareas `fabrica-reels\<nombre>-<trabajo>`, logs en
  `%LOCALAPPDATA%\fabrica\logs\`. Python va con `-X utf8`.
- **Linux:** `crontab.txt`.

La programación usa la hora local del equipo: si `publicacion.zona` no es la del equipo, se avisa.

## Multiplataforma (motor/plataforma.py y plantillas/kit/)

Nada del motor pregunta por el sistema: usa `motor/plataforma.py` (Python, PATH con `os.pathsep`, ejecutables
resueltos con `shutil.which` para que Windows encuentre `npx.cmd`, Chrome, fuentes, impedir el reposo, estado de la
batería, procesos vivos, carpeta temporal, voz de prueba del sistema, entornos `~/venvs`). Los scripts del kit son
Python sin dependencias: `cola_gpu.py` (cola con turno de la GPU), `con_render.py` (huecos de render), `exportar.py`
(música y -9 LUFS) y `guias.py`. Los candados van en la carpeta temporal del sistema. Las voces eligen `mps`, `cuda`
o `cpu`, por ese orden.
