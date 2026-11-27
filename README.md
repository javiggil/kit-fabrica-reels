# fabrica-reels

Una fábrica de Reels de Instagram que funciona sola en un Mac o en un PC con Windows 10/11. Para cada cuenta:

- un **radar** busca los reels que funcionan en tu nicho (los que van muy por encima de la media de su cuenta);
- los **guiones** salen de esos reels y conservan su hook; un revisor independiente (otro `claude -p`) los aprueba;
- el **vídeo** es animado y lo cuentan tus personajes (uno solo, o una dupla que se lleva bien o mal);
- cada vídeo lleva **portada**, **caption** y una **PALABRA** («comenta SUELDO y te lo mando»);
- hay un **lead magnet** por vídeo (una guía en tu web) y todo se **programa en Zernio**;
- un **bot de DMs** contesta a quien comenta la palabra, le pide el email y le entrega la guía;
- te llegan **correos**: lo programado cada semana, lo publicado cada día y, cada mañana, el **aviso del día con
  veto** (un correo por Reel; si no contestas, sale tal cual; si contestas «fuera», «cambia el caption: …» o
  «cámbialo a las 21:00», se aplica antes de la hora).

Cada cuenta pone sus variables en `cuentas/<nombre>/cuenta.yaml` y sus secretos en `~/.config/fabrica/<nombre>.env`.
Todo lo demás es común. El contrato técnico completo está en `ESPEC.md`; las licencias, en `LICENCIAS.md`.

**En el repo no entran nunca** personajes ni voces, secretos ni emails, vídeos ni medios, ni los datos de las
cuentas. Todo eso vive en las rutas que marca cada `cuenta.yaml`. Lo vigilan `.gitignore` y
`python3 -m motor.preflight --cuenta <nombre> --repo`.

## Requisitos

Esta es la lista honesta. Sin cualquiera de las piezas obligatorias, la fábrica no completa una tanda.

**Sistema: Mac (Apple Silicon) o Windows 10/11 con GPU NVIDIA recomendada**

- **Mac con Apple Silicon** (M1 o superior): las voces van por la GPU con MPS. Es donde se ha usado en producción.
- **Windows 10/11 de 64 bits**: las voces van por CUDA si hay una **NVIDIA** (recomendado, con 8 GB de VRAM o más y
  el driver al día); sin ella van en CPU, funcionan pero muy despacio (una voz entera puede pasar de una hora).
  **Aviso honesto: el soporte de Windows está escrito y probado solo simulando Windows desde un Mac** (rutas,
  programación de tareas, cola de GPU, voz de prueba, instalador del embudo; ver «Pruebas» abajo). No se ha
  ejecutado una tanda entera en un Windows real. Lo más probable que dé guerra: HyperFrames (render con Chrome
  sin cabeza), Chatterbox con CUDA y el Programador de tareas.
- Mejor 32 GB de RAM; con 16 GB, baja `produccion.videos_a_la_vez` a 1. Unos 50 GB libres para los datos.
- (Linux con NVIDIA debería funcionar igual que Windows y la programación sale como crontab, pero no se ha probado.)

**Herramientas (obligatorio)**

| Qué | Mac | Windows (PowerShell) |
|---|---|---|
| Python 3.11 | instalador de python.org (o `brew install python@3.11`) | `winget install Python.Python.3.11` |
| Node 22.6+ (LTS) | `brew install node` | `winget install OpenJS.NodeJS.LTS` |
| ffmpeg y ffprobe | `brew install ffmpeg` | `winget install Gyan.FFmpeg` |
| yt-dlp | `brew install yt-dlp` | `winget install yt-dlp.yt-dlp` |
| Git | viene con las Xcode CLT | `winget install Git.Git` |
| Google Chrome | chrome.com | `winget install Google.Chrome` |
| whisper.cpp (`whisper-cli`) | `brew install whisper-cpp` | baja el zip `whisper-bin-x64` (o `whisper-cublas-…` con NVIDIA) de las releases de github.com/ggml-org/whisper.cpp y pon su carpeta en el PATH |
| Claude Code | `npm install -g @anthropic-ai/claude-code` | igual (o el instalador nativo de Windows) |

- Paquetes de Python del motor: `python -m pip install -r requirements.txt` (en Mac, `python3.11 -m pip …`). Si
  tienes varios Python, pon el bueno en `FABRICA_PYTHON`.
- **Windows: activa el modo UTF-8 de Python** una vez (`setx PYTHONUTF8 1` y abre otra terminal). Los guiones y los
  prompts llevan tildes y Windows abre los archivos en cp1252 si no. Las tareas programadas ya lanzan Python con
  `-X utf8`.
- El modelo de whisper `ggml-medium.bin` va en `~/.cache/hyperframes/whisper/models/` (en Windows,
  `%USERPROFILE%\.cache\hyperframes\whisper\models\`). HyperFrames lo descarga la primera vez que transcribe; si
  no, bájalo de la página de whisper.cpp.
- El vídeo se monta y renderiza con **HyperFrames**, fijado en `npx hyperframes@0.8.142` (no cambies la versión sin
  probar: las plantillas dependen de ella).
- **Las voces**, cada una en su entorno virtual en `~/venvs/<nombre>` (ver `requirements.txt`). En Windows el Python
  de un entorno es `~\venvs\<nombre>\Scripts\python.exe`; la fábrica ya lo busca ahí.
  - `voz` con numpy y soundfile: corre `motor/voz.py` (otra ruta: `FABRICA_PYTHON_VOZ`);
  - `chatterbox` con Chatterbox Multilingual (**MIT, el motor por defecto y el recomendado para uso comercial**; otra
    ruta: `FABRICA_CHATTERBOX_PY`). En Windows con NVIDIA, instala antes el torch con CUDA
    (`pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124`) y después `chatterbox-tts`;
  - `kokoro` con Kokoro (Apache 2.0), si prefieres una voz de catálogo;
  - F5-TTS con el modelo F5-Spanish **solo para uso no comercial** (CC-BY-NC 4.0). Una cuenta que vende algo, y una
    fábrica de leads vende, usa Chatterbox o Kokoro.
  - La voz de prueba (motor `say`, solo para montar mientras llega la buena, nunca se publica) es la del sistema:
    `say` en Mac y System.Speech por PowerShell en Windows (usa la voz instalada del idioma; en Windows en español
    viene «Helena» o «Laura»).
- **demucs** (opcional, MIT): separa la música del reel original para usarla a la misma distancia de la voz. En su
  propio venv, con `FABRICA_DEMUCS=<venv>/bin/demucs` (en Windows, `…\Scripts\demucs.exe`). Sin él, se usa
  `estilo.musica` de la cuenta.

**Servicios (obligatorio)**

- **Claude Code** con una suscripción que aguante trabajo sin nadie delante: la fábrica llama a `claude -p` para
  escribir y revisar guiones, dibujar escenas, el QA del vídeo, los magnets y los captions. Usa el `claude` del PATH;
  si quieres otro binario (por ejemplo, un envoltorio con un token de larga duración), ponlo en `FABRICA_CLAUDE`.
  Una tanda semanal gasta bastante: cuenta con un plan Max.
- **La skill ig-research** (repositorio público aparte) instalada en `~/.claude/skills/ig-research` (otra ruta:
  `IG_RESEARCH_DIR`), con sus dependencias de Node. El radar la usa con **Google Chrome abierto en el puerto 9222 y
  una sesión de Instagram iniciada** (perfil `~/.claude/skills/ig-research/chrome-profile`). Esa sesión la inicias
  tú a mano; cuando caduca, el radar avisa y para.
- **Zernio** (zernio.com): una cuenta, la API key, tu Instagram **profesional** conectado con el acceso a los
  mensajes activado, y el webhook apuntando a tu web (paso 5 de abajo).
- **El embudo** en **Vercel** (plan Pro si quieres el cron del vigilante cada 10 minutos) con una base **Neon**
  Postgres. Todo el paso a paso, en `embudo/DESPLEGAR.md`. Para el despliegue automático (`motor/desplegar_web.py`)
  hace falta además el repo de la web en GitHub conectado a Vercel y `gh` con sesión iniciada.
- **Correo por SMTP e IMAP** de un buzón tuyo (`CORREO_SMTP_HOST`, `CORREO_SMTP_USER`, `CORREO_SMTP_PASS` y
  `CORREO_IMAP_HOST` para leer lo que contestas a los avisos). Con Gmail, una contraseña de aplicación.

**Lo que tienes que crear tú**

- **Tu personaje** (o los dos de una dupla): dibujo, rig animado, carta de carácter y voz. Viven fuera del repo. La
  guía, con un prompt para hacerlo con Claude, está en `personajes/crear-personaje.md`; el contrato, en
  `personajes/CONTRATO.md`. Una voz clonada siempre tiene que ser de alguien que ha dado su permiso.
- **Un sonido `pop.wav` CC0** si quieres el «pop» de los subtítulos (`plantillas/*/motor/sonidos/LEEME.md`).
- **La música** de la cuenta, con licencia para redes.

## Primer arranque

En este orden, desde la raíz del repo (en Windows, en PowerShell; donde pone `python3`, usa `python` o `py -3.11`).
Todo tiene `--dry-run`: úsalo antes de cada paso que escribe fuera.

```bash
python3 nueva_cuenta.py mimarca                   # copia cuentas/ejemplo/, crea el env (solo nombres) y la programación sin instalar
$EDITOR cuentas/mimarca/cuenta.yaml               # rellénalo: marca, nicho, personajes, Zernio, embudo, rutas…
$EDITOR ~/.config/fabrica/mimarca.env             # los secretos (en Windows: %USERPROFILE%\.config\fabrica\mimarca.env)
python3 -m motor.cuenta --cuenta mimarca          # valida el yaml y dice qué variables del env tienen valor
python3 -m motor.preflight --cuenta mimarca       # comprueba herramientas, personajes, voces, discos, Zernio y correo
python3 -m motor.rutina --cuenta mimarca --semana --dry-run   # lo que haría la tanda, sin gastar ni escribir nada
python3 -m motor.rutina --cuenta mimarca --videos --n 2       # dos vídeos de verdad: míralos uno a uno
```

`cuentas/ejemplo/` es la plantilla documentada: no la uses como cuenta (`nueva_cuenta.py` no deja llamarla así).
Los `.sh` que quedan (`nueva-cuenta.sh`, `plantillas/kit/*.sh`, `embudo/instalar-en.sh`) son envoltorios finos de
los `.py` para quien los tenga en la memoria de los dedos; en Windows usa los `.py`.

### Programar las tareas (encender la fábrica)

Cuando esos dos vídeos salgan bien, instala la programación que dejó `nueva_cuenta.py` en
`<rutas.datos>/programacion/` (si cambias horarios en `cuenta.yaml`, vuelve a generarla con
`python3 -m motor.plist --cuenta mimarca --salida <rutas.datos>/programacion`). Son cuatro trabajos con el mismo
horario en los dos sistemas: la tanda semanal, el correo de lo publicado, el aviso del día y sus respuestas.

- **Mac (launchd):**
  ```bash
  mkdir -p ~/Library/Logs/fabrica
  cp <rutas.datos>/programacion/*.plist ~/Library/LaunchAgents/
  launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.fabrica.reels.mimarca.semana.plist   # y los otros tres
  ```
- **Windows (Programador de tareas):** ejecuta `<rutas.datos>\programacion\instalar-tareas.cmd` (crea las tareas
  `fabrica-reels\mimarca-…` con `schtasks /Create /XML`, una por cada `.xml`). Corren con tu usuario cuando has
  iniciado sesión, despiertan el equipo para la tanda y aunque vaya con batería; los logs, en
  `%LOCALAPPDATA%\fabrica\logs\`. `quitar-tareas.cmd` las borra. Se ven en «Programador de tareas →
  Biblioteca → fabrica-reels». Mientras corre, la fábrica impide que Windows se duerma (SetThreadExecutionState).
- **Linux:** añade las líneas de `crontab.txt` con `crontab -e`.

## Qué hay

| Carpeta | Qué hace | Documentación |
|---|---|---|
| `motor/` | La rutina semanal y diaria: elegir, vídeo, contenido, portadas, Zernio, web y correo. También `cuenta.py` (carga y valida la cuenta), `preflight.py` y `plist.py` | docstring de cada módulo |
| `radar/` | Cuentas del nicho, reels top y fichas. Va siempre con Chrome y la skill ig-research | `radar/radar.py` |
| `guiones/` | Escritor y revisor de guiones con la receta de la dinámica (`recetas/`) | `guiones/escribir.py`, `revisar.py` |
| `plantillas/` | El motor de vídeo: `solo/` y `dupla/` (sin personajes dentro), `fondos/` y `kit/` | `plantillas/INTERFAZ.md` |
| `miniaturas/` | Portadas en tres estilos (A, B y C) y la prueba de estilos | `miniaturas/LEEME.md` |
| `embudo/` | El embudo: la app Next desplegable (`app/`) o `instalar_en.py` para meterlo en una web Next que ya tengas | `embudo/DESPLEGAR.md` |
| `personajes/` | Solo el contrato y la guía para crear uno. Ningún personaje | `CONTRATO.md`, `crear-personaje.md` |
| `cuentas/` | `ejemplo/` (todos los campos documentados) y una carpeta por cuenta, que solo lleva el yaml | `cuentas/ejemplo/cuenta.yaml` |
| `nueva_cuenta.py` | Crea una cuenta nueva | cabecera del script |
| `.claude/skills/fabrica/` | La skill para manejarlo todo con Claude Code | `SKILL.md` |

## Montar una cuenta nueva en 10 pasos

1. **Crear la cuenta:** `python3 nueva_cuenta.py <nombre>`. Copia `cuentas/ejemplo/`, crea `~/.config/fabrica/<nombre>.env`
   (solo los nombres de las variables, con permisos 600) y genera la programación (plist o tareas) sin instalarla.
2. **Rellenar `cuentas/<nombre>/cuenta.yaml`:** marca, nicho, público, aviso legal y palabras prohibidas; dinámica
   (`solo`, `dupla-mal` o `dupla-bien`); estilo, publicación y rutas (siempre fuera del repo). Para validarlo:
   `python3 -m motor.cuenta --cuenta <nombre>`.
3. **Zernio:** conecta la cuenta de Instagram (profesional y con acceso a los mensajes). Pon `zernio.account_id` y
   `zernio.profile_id` en el yaml, y `ZERNIO_API_KEY` en el env.
4. **El embudo**, de una de estas dos formas: app propia en Vercel con Neon (`embudo/DESPLEGAR.md`), o dentro de una
   web Next que ya tengas (`python embudo/instalar_en.py <ruta-de-la-web>`). Luego pon `embudo.web_base` en el yaml y
   `RECURSOS_SECRET` y `FABRICA_SECRET` en el env (los mismos que en Vercel).
5. **El webhook de Zernio:** apúntalo a `<web_base>/api/zernio/webhook`, con `ZERNIO_WEBHOOK_SECRET`.
6. **El correo:** `CORREO_SMTP_*` y `CORREO_IMAP_HOST` en el env (y `CORREO_A` si los correos van a otra dirección).
   Alternativa: `CORREO_PUENTE`, la ruta a un `enviar.py` compatible (ver la docstring de `motor/correo.py`).
7. **Los personajes**, fuera del repo, con `personajes/crear-personaje.md`. Se comprueban con
   `python3 personajes/validar.py <carpeta>`. Si un personaje no tiene `rig/rig.json` ni `voz/config.json`, pon
   `rig:` y `voz:` en línea en el yaml.
8. **La prueba de portadas:** `python3 miniaturas/prueba.py --cuenta <nombre>`. Elige un estilo y ponlo en
   `portada.estilo`.
9. **Preflight y primera tanda supervisada:** `python3 -m motor.preflight --cuenta <nombre>` tiene que dar OK; después
   `--semana --dry-run` y unos pocos vídeos de verdad, mirándolos (`--videos --n 2`).
10. **Encenderla:** instala la programación (arriba, «Programar las tareas»). Desde ese momento corre sola: la tanda en `publicacion.tanda`, el aviso
    del día en `publicacion.aviso_manana` y sus respuestas cada `publicacion.respuestas_cada_min`, y el correo de lo
    publicado en `publicacion.aviso_diario`.

## La voz del bot

Todo lo que dice el bot del embudo (los DMs y las respuestas públicas a los comentarios) lo dice **el personaje que
lleva la cuenta, con su carácter**, nunca con frases de plantilla.

- **Dónde van los textos:** en `cuenta.yaml`, en `embudo.textos`. Las claves son las de `Textos` en
  `embudo/modulo/reglas.ts`. El aviso de privacidad y la BAJA van siempre enteros, con `{aviso}` y `{guardado}`.
- **Los votos:** en `embudo.votos` (`PALABRA: [respuestas]`). Quien comenta solo esa palabra recibe una respuesta
  pública al azar y ningún DM.
- **Cómo se suben:** `python3 -m motor.embudo_textos --cuenta <nombre> --vercel <web>`. Antes comprueba los avisos,
  las palabras prohibidas, que ningún voto choque con un magnet y el largo de las respuestas. Después, despliega la web.
- **Textos por vídeo** (`embudo.textos_por_video: true`): al hacer el magnet, el personaje escribe las respuestas de
  ESE vídeo (`motor/textos_video.py`). Pasan el mismo verificador; si no, el vídeo usa los de la cuenta. Sobre
  magnets ya hechos: `python3 -m motor.rutina --cuenta <nombre> --textos --solo NN,MM`.

## Desplegar la web sin tocar nada

Si la web está conectada a Vercel por GitHub, `python3 -m motor.desplegar_web --cuenta <nombre> -m "mensaje"` hace
todo el camino: pasa los tipos y las pruebas del bot, hace commit **solo** de las rutas del embudo
(`embudo.web_rutas`), push a `embudo.web_rama`, espera el estado «Vercel» del commit y comprueba que la web responde.
Con `--redeploy` vuelve a desplegar producción sin subir código (por ejemplo, tras cambiar `EMBUDO_TEXTOS`).

## Cómo se maneja

Todo lleva `--cuenta <nombre>` (o la variable `FABRICA_CUENTA`) y tiene `--dry-run`, que no llama a nada ni escribe
nada.

```bash
python3 -m motor.rutina --cuenta <c> --estado                  # cómo está todo (solo lee)
python3 -m motor.preflight --cuenta <c>                        # qué falta para la tanda
python3 -m motor.rutina --cuenta <c> --semana [--dry-run]      # la tanda entera (lo que hace la tarea programada)
python3 -m motor.rutina --cuenta <c> --diario [--dry-run]      # el correo de lo publicado hoy
python3 -m motor.rutina --cuenta <c> --aviso-dia [--dia AAAA-MM-DD] [--dry-run]   # el aviso del día con veto
python3 -m motor.rutina --cuenta <c> --respuestas [--dry-run]  # aplica lo que contestas a los avisos
python3 -m motor.rutina --cuenta <c> --respuestas --dry-run --fixtures motor/pruebas/respuestas-aviso.json
python3 -m motor.rutina --cuenta <c> --videos --solo 09,10     # producir esos guiones
python3 -m motor.rutina --cuenta <c> --retomar 09              # seguir una producción a medias
python3 -m motor.rutina --cuenta <c> --magnets | --portadas | --programar [--solo NN,MM]
python3 -m motor.rutina --cuenta <c> --guiones [--forzar]      # radar → escribir → revisar si falta stock
python3 -m motor.elegir --cuenta <c>                           # el stock de guiones
python3 -m motor.video --cuenta <c> <guion.md> --hasta reel_prueba --sin-gpu --estado /tmp/e --proyectos /tmp/p
                                                               # prueba barata de un vídeo, sin GPU ni render
```

**Cómo es una semana:** la tanda produce la semana siguiente, programa en Zernio lo que ya está listo, pide guiones
nuevos si el stock baja de `guiones.stock_minimo_semanas` (solo entran los que aprueba el revisor) y manda el correo
«Fábrica · <marca>». Si un vídeo sale mal, va a cuarentena y no se publica; el motivo queda en
`<rutas.datos>/<fecha>/<NN>/CUARENTENA.md`.

**Cuando cambies el motor de vídeo**, edita `plantillas/dupla/motor/` y cópialo a `solo/` con
`python3 plantillas/igualar_motor.py` (ojo: hoy `solo/` tiene pequeñas diferencias propias en `index.plantilla.html` y
`recursos.py`; mira `--dry-run` antes). **Cuando cambies el embudo**, edita `embudo/modulo/` y en cada web
`npm run sincronizar` y redespliega.

## Variables de entorno opcionales

| Variable | Para qué | Por defecto |
|---|---|---|
| `FABRICA_CUENTA` | la cuenta, si no pasas `--cuenta` | — |
| `FABRICA_CLAUDE` | el binario de Claude Code | `claude` del PATH |
| `FABRICA_PYTHON` | el Python del motor y de las tareas programadas | el 3.11 de python.org en Mac, o el que lo ejecuta |
| `FABRICA_PYTHON_VOZ` | el Python que corre `motor/voz.py` | `~/venvs/voz/bin/python` (Windows: `Scripts\\python.exe`) |
| `FABRICA_CHATTERBOX_PY` | el Python de Chatterbox | `~/venvs/chatterbox/bin/python` |
| `FABRICA_DEMUCS` | el binario de demucs | `demucs` del PATH |
| `IG_RESEARCH_DIR` | dónde está la skill ig-research | `~/.claude/skills/ig-research` |
| `FABRICA_CHROME` | el ejecutable de Chrome | el sitio habitual de cada sistema (Program Files o LocalAppData en Windows) |
| `FABRICA_GPU_LOCK`, `FABRICA_RENDER_LOCK` | los candados de la cola de GPU y de render | en la carpeta temporal del sistema |

## Lo que cuesta al principio

- **El personaje** es lo más largo: dibujo, rig con sus caras y gestos, y una voz que suene bien. Calcula días, no
  horas. Hasta tenerlo, puedes probar con la voz `say` del Mac (nunca para publicar).
- **La sesión de Instagram del radar** caduca y hay que volver a iniciarla a mano en el Chrome del puerto 9222.
- **El gasto de Claude**: la tanda hace muchas llamadas largas. Si choca con el límite del plan, espera al reinicio y
  sigue (`motor/claude_headless.py`), pero la tanda puede tardar más de un día.
- **Las recetas, los prompts y las escenas de ejemplo** (`guiones/recetas/`, `motor/prompts/`,
  `plantillas/*/motor/escenas/`) nacieron para un nicho de economía personal en castellano. Funcionan para otros
  nichos, pero revisa los ejemplos y ajusta `nicho`, `publico`, `aviso_legal` y `prohibidas` a tu caso.

## Pruebas

```bash
python3 motor/pruebas/test_plataforma.py                                  # lo que cambia entre sistemas (simula Windows)
node --experimental-strip-types --no-warnings embudo/modulo/pruebas/probar.mjs   # las reglas del bot del embudo
python3 -m motor.cuenta --cuenta ejemplo && python3 -m motor.preflight --cuenta ejemplo --repo
```

`test_plataforma.py` genera las tareas de Windows y comprueba que el XML es válido, el horario y los comandos
`schtasks`; la voz de prueba de PowerShell, la cola de la GPU y los huecos de render de verdad, y las rutas de cada
sistema. Lo que solo se sabrá en un Windows real: que `schtasks` importe esos XML, que HyperFrames renderice, que
Chatterbox use CUDA y que System.Speech tenga una voz en español instalada.

