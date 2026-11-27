#!/usr/bin/env python3
"""LA PARTE DE VÍDEO DE LA FÁBRICA (común a todas las cuentas; 4-nov-2026): de un guion al MP4
final, sin nadie delante.

    python3 -m motor.video --cuenta ejemplo <guion NN-slug.md>                      (todo)
    python3 -m motor.video --cuenta ejemplo <guion> --dry-run                       (solo imprime las órdenes)
    python3 -m motor.video --cuenta ejemplo <guion> --retomar                       (sigue desde la última fase OK)
    python3 -m motor.video --cuenta ejemplo <guion> --hasta reel_prueba --sin-gpu --estado <dir> --proyectos <dir>
                                                       (prueba barata: plantilla, voz de prueba y montaje con ella)
    Desde otro script: from motor.video import producir; estado = producir(guion, '09', 'barato', dir_estado)

Los pasos que ya eran scripts de la plantilla se ejecutan tal cual, y `claude -p` (motor/claude_headless.py) solo hace
lo que pide juicio: dibujar escenas, mirar los fotogramas y arreglar. Las fases, en orden (estado en
<dir_estado>/estado.json; --retomar sigue desde la primera no OK):

  plantilla    python3 plantillas/nuevo-proyecto.py --cuenta <nombre> --destino <rutas.proyectos>/NNN-slug
               --guion <el guion SIN las líneas de guiones.quitar_lineas> --plantilla <estilo.plantilla> (copia la
               plantilla y ejecuta su motor/proyecto.py: personajes, fondo, kit y config.json de la cuenta; contrato en
               plantillas/INTERFAZ.md). Se monta en <destino>.tmp-<pid> y se renombra: un corte no deja un proyecto a
               medias. Después, config.json "keyword" = la palabra de COMENTA.
               Solo con estilo.plantilla_dir FUERA del repo (una plantilla vieja, para pruebas): cp -R, el guion,
               fabrica-cuenta.json y su gancho si lo trae (proyecto.py, motor/proyecto.py, motor/preparar-cuenta.py o
               plantilla.json «preparar») con FABRICA_CUENTA, FABRICA_RAIZ, FABRICA_CUENTA_JSON y FABRICA_PROYECTO
  voz_lanzada  la voz buena en segundo plano, con nohup y por la cola de la GPU:
               <kit>/con-gpu.sh env PYTORCH_ENABLE_MPS_FALLBACK=1 <python_voz> motor/voz.py guion/guion.md
  prueba       mientras espera: voz de prueba con `say`, una frase por fila → voz/prueba.wav
  reel_prueba  python3 motor/hacer-reel.py guion/guion.md voz/prueba.wav → lista de HAY QUE DIBUJAR
  hook_original  motor/hook_original.py: baja el reel de la «Referencia» y apunta qué texto e imagen enseña en el hook
               (decisión 18-nov-2026); se lo pasa a escenas y al QA con {{HOOK_ORIGINAL}}. Y motor/movimiento.py mide el
               original entero y lo alinea por frase (19-nov-2026): <proyecto>/original/movimiento.json, del que la
               plantilla saca los golpes (solo donde se mueve el original); a escenas va con {{ORIGINAL_TRAMOS}}
  escenas      si hay algo que dibujar: claude -p prompts/escenas.md (permisos auto; como mucho 2 a la vez en el Mac
               entero, con candados /tmp/fabrica-reels-claude-N.lock)
  voz          espera a voz-hecha (si la voz murió sin acabar, se relanza una vez: la caché por texto aprovecha lo hecho)
  revisa_voz   <python_voz> motor/revisa_voz.py y UNA ronda de retoques: --solo N,M --intentos 6
  reel         python3 motor/hacer-reel.py guion/guion.md voz/voz.wav --retranscribir; en una dupla, si el otro personaje
               habla o sale en plano antes del segundo 10 (Decisión 19-nov-2026: los 10 primeros, solo el que explica), CUARENTENA
  cifras       motor/cifras_voz.py: cifras, «no» y nombres de la columna VOZ contra voz/transcript.json. Si falla,
               esa fila se regenera una vez (con otra semilla) y, si sigue mal, CUARENTENA
  check        npx <hf> check («passed») y una hoja de snapshots (motor/hoja.py)
  render       <kit>/con-render.sh npx <hf> render --quality looks --fps <estilo.fps> --no-browser-gpu --output reel.mp4
               (estilo.fps de la cuenta, 30 por defecto; 60 da un movimiento más fluido)
  verificar    python3 motor/verificar.py reel.mp4 voz/voz.wav
  exportar     <kit>/exportar.sh reel.mp4 <estilo.musica> <estilo.musica_db> → reel-final.mp4; si dura más de
               estilo.duracion_max_s, aviso (no bloquea)
  qa           fotogramas cada 2,5 s con ffmpeg, el lado a lado con el original (motor/movimiento.py: lado-a-lado.mp4 y
               hojas de pares cada 0,5 s) y claude -p prompts/qa.md (independiente, sin voz) → resultado.json
               {ok, graves[], leves[]}. Si hay graves: claude -p prompts/arreglo.md y otra vez check → render → verificar
               → exportar → qa, UNA vez; si siguen, CUARENTENA
  final        reel-final.mp4 a <rutas.finales>/<NN>-<slug>.mp4 (y a <rutas.copias>/<proyecto>/ si la cuenta lo pone)

LO QUE ESPERA DE LA PLANTILLA (plantillas/<p>/ con plantillas/nuevo-proyecto.py, o estilo.plantilla_dir):
  motor/hacer-reel.py guion/guion.md <wav> [--retranscribir]   imprime «HAY QUE DIBUJAR N escena(s)» y
                                                                «  - id | filas [n] | a a b s | descripción»
  motor/voz.py guion/guion.md [--solo N,M --intentos 6]        deja voz/voz.wav (y hacer-reel --retranscribir,
                                                                voz/transcript.json [{text}])
  motor/revisa_voz.py guion/guion.md                           imprime «Regenerar: N,M» si hay frases flojas
  motor/hoja.py <dir> <png> 5 · motor/verificar.py reel.mp4 voz/voz.wav («correlacion X», «racha mas larga …»)
  config.json con "keyword" y "voz" {semilla, parecido_minimo, pronunciacion, y subclaves con su propia semilla}
  config.json (o config.base.json, que se copia a config.json si el gancho no lo escribe)
  el gancho (opcional): `python3 <gancho>` con cwd = el proyecto y FABRICA_CUENTA, FABRICA_RAIZ, FABRICA_CUENTA_JSON y
                        FABRICA_PROYECTO en el entorno; idempotente; código distinto de 0 = la fase falla (se retoma)
  plantilla.json (opcional): {"python_voz": "~/venvs/voz/bin/python", "hf": "hyperframes@0.8.142", "kit": "kit",
                              "personajes_glob": ["motor/rig-*.js", …], "preparar": "proyecto.py"}
  el kit (con-gpu.sh, con-render.sh, exportar.sh): estilo.kit, <plantilla>/kit, plantillas/kit o <raíz>/kit
  con las plantillas del repo, la cuenta le llega por --cuenta a nuevo-proyecto.py → motor/proyecto.py (copia los .js
  del rig a personajes/<id>/, el fondo y el kit, y escribe config.json y fabrica.json); las órdenes del proyecto
  llevan además FABRICA_CUENTA y FABRICA_RAIZ / FABRICA_DIR en el entorno

Resultado (estado["resultado"]): "ok", "cuarentena" (no se publica; motivo en CUARENTENA.md) o "error" (algo se rompió:
--retomar lo vuelve a intentar desde esa fase). Un claude -p que no llega a acabar (límite del plan, caída, sin
resultado.json) es «error», no cuarentena: no gasta el intento de escenas ni el arreglo, y --retomar sigue su sesión.
Solo va a cuarentena un claude que acabó bien y no dibujó, o un arreglo que acabó y no arregló.

Candado: <dir_estado>/.lock con el pid (un solo video.py por producción; la rutina no lanza otro sobre uno vivo).
Personajes: la huella sha256 de sus archivos de dibujo (los originales de la carpeta de cada personaje y sus copias en el
proyecto, por personajes_glob) se guarda tras la plantilla y se compara tras cada claude -p y antes del render; una
copia tocada se restaura desde su origen (plantilla o carpeta del personaje), y si el origen ya no es el de la huella
o se ha tocado un original, CUARENTENA. El manifiesto para publicar (portada, caption, magnet) no es de aquí: lo
escribe motor/rutina.py con lo que devuelve producir().
"""
import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import wave
from datetime import datetime
from pathlib import Path

MOTOR = Path(__file__).resolve().parent
RAIZ = MOTOR.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cifras_voz  # noqa: E402
from motor import claude_headless  # noqa: E402
from motor import cuenta as _cuenta  # noqa: E402
from motor import hook_original  # noqa: E402
from motor import movimiento  # noqa: E402

HOME = Path.home()
PROMPTS = MOTOR / 'prompts'
PY = '/Library/Frameworks/Python.framework/Versions/3.11/bin/python3'   # el de numpy y Pillow (el motor lo necesita)
if not os.path.exists(PY): PY = sys.executable
CADA_FOTOGRAMA = 2.5       # segundos entre fotogramas del QA
SOLO_EXPLICA_S = 10.0      # los primeros segundos, solo el que dice el hook (decisión 19-nov-2026)
FOTOGRAMAS_POR_HOJA = 10
HUECOS_CLAUDE = 2          # escenas y arreglos de claude -p a la vez en todo el Mac (todas las cuentas)
ESPERA_VOZ = 12 * 3600     # la cola de la GPU puede tener una tanda entera delante (unos 35 min por voz)
# la voz de prueba de `say` según el idioma de la cuenta (solo para montar mientras llega la buena)
VOZ_SAY = {'es-ES': 'Monica', 'es-MX': 'Paulina', 'es-AR': 'Paulina', 'es-CO': 'Paulina', 'en-US': 'Samantha',
           'en-GB': 'Daniel', 'pt-BR': 'Luciana', 'pt-PT': 'Joana'}

def C():
    return _cuenta.actual()


FASES = ['plantilla', 'voz_lanzada', 'prueba', 'reel_prueba', 'hook_original', 'escenas', 'voz', 'revisa_voz', 'reel', 'cifras',
         'check', 'render', 'verificar', 'exportar', 'qa', 'final']
NECESITAN_VOZ = 'voz'      # con --sin-gpu se para antes de esta fase
# el dibujo de los personajes (se usa, nunca se toca). Las copias en el proyecto que se vigilan, si la plantilla no dice
# otras en plantilla.json «personajes_glob». Los originales (rig/ y *.svg de la carpeta de cada personaje) se vigilan
# siempre.
PERSONAJES_GLOB = ['motor/rig-*.js', 'motor/cara-*.js', 'motor/dupla.js', 'personaje*.svg', 'personajes/*/*.js',
                   'personajes/*/rig/*.js', 'personajes/*/*.svg']

ENV = dict(os.environ)
ENV['PATH'] = ':'.join([str(HOME / '.local/bin'), '/opt/homebrew/bin', '/usr/local/bin', ENV.get('PATH', '/usr/bin:/bin')])

H_QA = ['Read', 'Write', 'Glob', 'Grep', 'Bash(ffmpeg:*)', 'Bash(ffprobe:*)', f'Bash({PY}:*)', 'Bash(python3:*)', 'Bash(ls:*)']


def plantilla(c=None):
    """Lo que hace falta saber de la plantilla de la cuenta: {dir, python_voz, hf, kit, personajes_glob, preparar,
    falta}. `falta` dice qué no está (el preflight lo enseña; video.py no arranca sin plantilla)."""
    c = c or C()
    d = Path(c.plantilla_dir)
    info = {}
    try:
        info = json.loads((d / 'plantilla.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        info = {}
    candidatos = [c.kit, d / str(info.get('kit') or 'kit'), RAIZ / 'plantillas' / 'kit', RAIZ / 'kit']
    kit = next((Path(k) for k in candidatos if k and (Path(k) / 'con-gpu.sh').exists()), None)
    falta = []
    if not (d / 'motor' / 'hacer-reel.py').exists():
        falta.append(f'la plantilla {d} (sin motor/hacer-reel.py)')
    if kit is None:
        falta.append('el kit (con-gpu.sh, con-render.sh, exportar.sh) en estilo.kit, la plantilla, plantillas/kit o kit/')
    return {'dir': d, 'python_voz': Path(os.path.expanduser(str(info.get('python_voz') or os.environ.get('FABRICA_PYTHON_VOZ') or '~/venvs/voz/bin/python'))),
            'hf': str(info.get('hf') or 'hyperframes@0.8.142'), 'kit': kit or d / 'kit',
            'personajes_glob': list(info.get('personajes_glob') or PERSONAJES_GLOB),
            'preparar': [str(info['preparar'])] if info.get('preparar') else list(GANCHOS), 'falta': falta}


# el gancho con el que una plantilla de FUERA del repo mete la cuenta en el proyecto, el primero que exista (las del
# repo van por plantillas/nuevo-proyecto.py)
GANCHOS = ['proyecto.py', 'motor/proyecto.py', 'motor/preparar-cuenta.py']
NUEVO_PROYECTO = RAIZ / 'plantillas' / 'nuevo-proyecto.py'


def del_repo(d):
    """¿Es la plantilla una de plantillas/<p>/ del repo? Esas se preparan con plantillas/nuevo-proyecto.py."""
    try:
        return Path(d).resolve().parent == (RAIZ / 'plantillas').resolve() and NUEVO_PROYECTO.exists()
    except OSError:
        return False


def herramientas_trabajo(hf):
    """La lista blanca de los claude -p que trabajan en el proyecto, con la versión de hyperframes de la plantilla."""
    extra = [f'Bash(npx {hf}:*)', f'Bash(npx --yes {hf}:*)']
    return claude_headless.HERRAMIENTAS + [x for x in extra if x not in claude_headless.HERRAMIENTAS]


def cuenta_para_plantilla(c, palabra):
    """Lo que la plantilla necesita saber de la cuenta (fabrica-cuenta.json en el proyecto). Sin secretos."""
    return {'nombre': c.nombre, 'marca': c.marca, 'idioma': c.idioma, 'aviso_legal': c.aviso_legal,
            'dinamica': c.dinamica, 'plantilla': c.plantilla, 'fondo': c.fondo, 'palabra': palabra,
            'musica': str(c.musica) if c.musica else None, 'musica_db': c.musica_db, 'duracion_max_s': c.duracion_max_s,
            'personajes': [{k: (str(v) if isinstance(v, Path) else v) for k, v in p.items()} for p in c.personajes]}


def originales_personajes(c=None):
    """{ruta absoluta: sha256} de los archivos de dibujo de cada personaje en su carpeta (rig/ entero y los .svg)."""
    c = c or C()
    out = {}
    for p in c.personajes:
        r = Path(p['ruta'])
        for f in sorted(list((r / 'rig').glob('**/*')) + list(r.glob('*.svg'))):
            if f.is_file():
                out[str(f)] = sha256(f)
    return out


def piezas_comunes():
    """{ruta absoluta: sha256} de las piezas comunes de los personajes del repo (personajes/*.js, p. ej. pix.js), que
    la plantilla también copia al proyecto: son origen válido para restaurar una copia tocada."""
    return {str(f): sha256(f) for f in sorted((RAIZ / 'personajes').glob('**/*.js')) if f.is_file()}


class Cuarentena(Exception):
    """El vídeo no se puede publicar: se para aquí y no se reintenta solo."""


class FaseError(Exception):
    """Algo se ha roto (no es culpa del vídeo): --retomar lo vuelve a intentar."""


def ahora():
    return datetime.now().isoformat(timespec='seconds')


def ficha(guion):
    """Número, slug y palabra de COMENTA de un guion del lote («09-barato-sale-caro….md», «**Palabra de COMENTA:** BARATO»)."""
    g = Path(guion)
    m = re.match(r'(\d+)-(.+)\.md$', g.name)
    t = g.read_text(encoding='utf-8')
    p = re.search(r'\*\*Palabra de COMENTA:\*\*\s*([^\s(.,;]+)', t)
    return (m.group(1) if m else None), (m.group(2) if m else g.stem), (p.group(1).strip('«»"*') if p else None)


def sin_prueba_privada(texto):
    """Quita las líneas de guiones.quitar_lineas de la cuenta (p. ej. una línea de estado «… no se publica»). Un
    claude -p que la lea podría negarse a dejar el vídeo listo para publicar."""
    return C().quitar_lineas(texto)


def ffprobe_duracion(ruta):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(ruta)],
                       capture_output=True, text=True, env=ENV)
    try:
        return round(float(p.stdout.strip()), 2)
    except ValueError:
        return None


def sha256(ruta):
    import hashlib
    h = hashlib.sha256()
    with open(ruta, 'rb') as f:
        for trozo in iter(lambda: f.read(1 << 20), b''):
            h.update(trozo)
    return h.hexdigest()


def huellas_personajes(base, globs=None):
    """{ruta relativa: sha256} de los archivos del dibujo de los personajes (personajes_glob) en `base`."""
    base = Path(base)
    globs = globs or PERSONAJES_GLOB
    return {str(f.relative_to(base)): sha256(f) for patron in globs for f in sorted(base.glob(patron)) if f.is_file()}


def vivo(pid, contiene=None):
    if not pid: return False
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError):
        return False
    if contiene:
        p = subprocess.run(['ps', '-p', str(pid), '-o', 'command='], capture_output=True, text=True)
        return contiene in p.stdout
    return True


class Hueco:
    """Uno de HUECOS_CLAUDE candados /tmp/fabrica-reels-claude-N.lock (mkdir es atómico, como kit/con-render.sh): como
    mucho dos claude -p pesados a la vez aunque la rutina lance varios vídeos. Un candado de un proceso muerto se tira."""

    def __init__(self, log, dry=False):
        self.log, self.dry, self.ruta = log, dry, None

    def __enter__(self):
        if self.dry: return self
        avisado = False
        while True:
            for i in range(1, HUECOS_CLAUDE + 1):
                L = Path(f'/tmp/fabrica-reels-claude-{i}.lock')
                try:
                    L.mkdir()
                except FileExistsError:
                    try:
                        pid = (L / 'pid').read_text().strip()
                    except OSError:
                        pid = ''
                    try:
                        viejo = time.time() - L.stat().st_mtime > 8 * 3600
                    except OSError:
                        continue
                    if (pid and not vivo(pid)) or viejo:
                        shutil.rmtree(L, ignore_errors=True)
                    continue
                (L / 'pid').write_text(str(os.getpid()))
                self.ruta = L
                return self
            if not avisado:
                self.log(f'espero hueco para claude -p (hay {HUECOS_CLAUDE} ocupados)'); avisado = True
            time.sleep(30)

    def __exit__(self, *a):
        if self.ruta: shutil.rmtree(self.ruta, ignore_errors=True)


class Produccion:
    def __init__(self, guion, nn, slug, dir_estado, proyectos=None, dry=False, sin_gpu=False, hasta=None,
                 copiar_finales=True, modelo='opus'):
        self.c = C()
        self.guion = Path(guion).resolve()
        self.nn, self.slug = nn, slug
        self.dir = Path(dir_estado)
        self.proyectos = Path(proyectos or self.c.ruta('proyectos'))
        self.dry, self.sin_gpu, self.hasta = dry, sin_gpu, hasta
        self.copiar_finales = copiar_finales
        self.modelo = modelo
        self.pl = plantilla(self.c)
        self.PLANTILLA = self.pl['dir']
        self.KIT = self.pl['kit']
        self.HF = self.pl['hf']
        self.PYVOZ = self.pl['python_voz']
        self.GLOBS = self.pl['personajes_glob']
        self.est = None

    # ---------------------------------------------------------------- estado y registro
    @property
    def ruta_estado(self):
        return self.dir / 'estado.json'

    def guardar(self):
        if self.dry: return
        self.est['actualizado'] = ahora()
        tmp = self.ruta_estado.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(self.est, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, self.ruta_estado)

    def log(self, *a):
        linea = f'{datetime.now():%Y-%m-%d %H:%M:%S} [{self.nn}] ' + ' '.join(str(x) for x in a)
        print(linea, flush=True)
        if not self.dry and self.dir.exists():
            with open(self.dir / 'video.log', 'a', encoding='utf-8') as f: f.write(linea + '\n')

    def aviso(self, texto):
        self.log('AVISO:', texto)
        if self.est is not None and texto not in self.est['avisos']:
            self.est['avisos'].append(texto); self.guardar()

    def fase(self, nombre):
        return self.est['fases'].setdefault(nombre, {'estado': 'pendiente'})

    @property
    def P(self):
        return Path(self.est['proyecto'])

    def sh(self, cmd, cwd=None, salida=None, timeout=3600, comprobar=True, env=None):
        """Ejecuta una orden (lista o texto para sh -c). Con --dry-run solo la imprime. La salida va a `salida`
        (un archivo) y se devuelve (rc, texto)."""
        cwd = Path(cwd or self.P)
        txt = cmd if isinstance(cmd, str) else ' '.join(shlex.quote(str(x)) for x in cmd)
        if self.dry:
            print(f'$ cd {shlex.quote(str(cwd))} && {txt}' + (f' > {salida}' if salida else ''), flush=True)
            return 0, ''
        self.log('$', txt[:300])
        try:
            p = subprocess.run(cmd if isinstance(cmd, list) else ['/bin/sh', '-c', cmd], cwd=str(cwd), env=env or self.env(),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
            rc, out = p.returncode, p.stdout or ''
        except subprocess.TimeoutExpired as x:
            rc, out = 124, (x.stdout or b'').decode(errors='replace') if isinstance(x.stdout, bytes) else (x.stdout or '')
            out += f'\n[timeout {timeout}s]'
        if salida:
            Path(salida).parent.mkdir(parents=True, exist_ok=True)
            Path(salida).write_text(out, encoding='utf-8')
        if comprobar and rc != 0:
            raise FaseError(f'«{txt[:160]}» salió con código {rc}: {out.strip()[-600:]}')
        return rc, out

    def env(self):
        """El entorno de las órdenes del proyecto: la cuenta le llega a la plantilla por aquí."""
        e = dict(ENV)
        e.update({'FABRICA_CUENTA': self.c.nombre, 'FABRICA_RAIZ': str(RAIZ), 'FABRICA_DIR': str(RAIZ)})
        if self.est and self.est.get('proyecto'):
            e['FABRICA_CUENTA_JSON'] = str(Path(self.est['proyecto']) / 'fabrica-cuenta.json')
        return e

    # ---------------------------------------------------------------- el bucle de fases
    def cargar(self, retomar):
        if self.ruta_estado.exists() and not self.dry:
            est = json.loads(self.ruta_estado.read_text(encoding='utf-8'))
            if not retomar and est.get('resultado') != 'ok':
                raise SystemExit(f'Ya hay estado en {self.ruta_estado} (fase {est.get("fase_actual")}, resultado '
                                 f'{est.get("resultado")}): usa --retomar para seguir desde ahí.')
            self.est = est
            if est.get('resultado') == 'error' and (est.get('fases', {}).get('voz') or {}).get('estado') == 'error':
                # la voz falló dos veces (un OOM de la GPU, la cola atascada): --retomar la relanza de cero en vez de
                # volver a leer el voz-hecha malo y fallar al instante
                est.setdefault('intentos', {}).pop('voz', None)
                if est.get('proyecto'):
                    (Path(est['proyecto']) / 'voz-hecha').unlink(missing_ok=True)
                self.log('retomo tras un fallo de la voz: la relanzo con sus dos intentos')
            return
        nn, slug, palabra = ficha(self.guion)
        self.est = {
            'vid': f'vid{self.nn}', 'nn': self.nn, 'slug': self.slug, 'palabra': palabra,
            'guion_origen': str(self.guion), 'proyecto': None, 'creado': ahora(), 'actualizado': ahora(),
            'fase_actual': None, 'resultado': None, 'mp4': None, 'duracion_s': None,
            'fases': {f: {'estado': 'pendiente'} for f in FASES}, 'intentos': {}, 'avisos': [],
        }
        if not palabra:
            raise SystemExit(f'El guion {self.guion.name} no trae «**Palabra de COMENTA:**» en la ficha.')

    def candado(self):
        """<dir>/.lock con el pid: un solo video.py por producción. Si la rutina se cae y se relanza, sus hijos siguen
        vivos y no puede entrar otro a escribir el mismo estado.json ni a montar el mismo proyecto."""
        L = self.dir / '.lock'
        for _ in range(2):
            try:
                fd = os.open(L, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    pid = L.read_text().strip()
                except OSError:
                    pid = ''
                if pid and pid != str(os.getpid()) and vivo(pid, 'video.py'):
                    raise SystemExit(f'Otro video.py (pid {pid}) ya trabaja en {self.dir}: no entro.')
                L.unlink(missing_ok=True)          # de un proceso muerto
                continue
            with os.fdopen(fd, 'w') as f:
                f.write(str(os.getpid()))
            return
        raise SystemExit(f'No he podido coger el candado {L}')

    def soltar(self):
        L = self.dir / '.lock'
        try:
            if L.read_text().strip() == str(os.getpid()):
                L.unlink()
        except OSError:
            pass

    def correr(self, retomar=False):
        if self.dry:
            return self._correr(retomar)
        (self.dir / 'logs').mkdir(parents=True, exist_ok=True)
        self.candado()
        try:
            return self._correr(retomar)
        finally:
            self.soltar()

    def _correr(self, retomar=False):
        self.cargar(retomar)
        if self.est.get('resultado') == 'ok' and not self.dry:
            self.log('ya estaba hecho:', self.est.get('mp4')); return self.est
        self.est['resultado'] = None
        self.guardar()
        i = 0
        while i < len(FASES):
            f = FASES[i]
            if self.dry: print(f'\n# --- {f}', flush=True)
            elif self.fase(f)['estado'] == 'ok':
                i += 1; continue
            if self.hasta and FASES.index(f) > FASES.index(self.hasta):
                self.log('--hasta', self.hasta, ': me paro antes de', f); break
            if self.sin_gpu and f == 'voz_lanzada':
                self.log('--sin-gpu: no lanzo la voz buena'); i += 1; continue
            if self.sin_gpu and f == NECESITAN_VOZ:
                self.log('--sin-gpu: me paro antes de la fase', f); break
            self.est['fase_actual'] = f
            fx = self.fase(f)
            fx.update({'estado': 'en_curso', 'inicio': ahora()}); fx.pop('error', None)
            self.guardar()
            if not self.dry: self.log('fase', f)
            try:
                volver = getattr(self, 'f_' + f)()
            except Cuarentena as x:
                fx.update({'estado': 'cuarentena', 'fin': ahora()})
                self.cuarentena(f, str(x))
                return self.est
            except Exception as x:          # sin nadie delante: cualquier fallo queda en el estado y se puede retomar
                fx.update({'estado': 'error', 'fin': ahora(), 'error': f'{type(x).__name__}: {x}'[-2000:]})
                self.est['resultado'] = 'error'
                self.guardar()
                self.log(f'ERROR en {f}: {x}')
                return self.est
            if volver:                       # el QA pidió arreglo: se reabren las fases de volver en adelante
                for g in FASES[FASES.index(volver):FASES.index(f) + 1]:
                    self.fase(g)['estado'] = 'pendiente'
                fx['fin'] = ahora(); self.guardar()
                if self.dry: i += 1
                else: i = FASES.index(volver)
                continue
            fx.update({'estado': 'ok', 'fin': ahora()})
            self.guardar()
            if self.hasta and f == self.hasta:
                self.log('--hasta', f, ': me paro aquí'); break
            i += 1
        else:
            if not self.dry:
                self.est['resultado'] = 'ok'
        self.est['fase_actual'] = None
        self.guardar()
        if not self.dry: self.log('resultado:', self.est['resultado'] or 'a medias', self.est.get('mp4') or '')
        return self.est

    def cuarentena(self, fase, motivo):
        self.est['resultado'] = 'cuarentena'
        self.est['cuarentena'] = {'fase': fase, 'motivo': motivo, 'cuando': ahora()}
        self.guardar()
        self.log('CUARENTENA en', fase, '·', motivo)
        if not self.dry:
            (self.dir / 'CUARENTENA.md').write_text(
                f'# Vídeo {self.nn} en cuarentena\n\nFase: {fase}\n\nMotivo: {motivo}\n\nProyecto: {self.est.get("proyecto")}\n'
                f'No se publica. Si se arregla a mano: `python3 -m motor.video --cuenta {self.c.nombre} {self.guion} --retomar '
                f'--estado {self.dir}`.\n',
                encoding='utf-8')

    # ---------------------------------------------------------------- 1. plantilla
    def nombre_proyecto(self):
        nums = [int(m.group(1)) for d in (self.proyectos.iterdir() if self.proyectos.exists() else [])
                if (m := re.match(r'(\d{3})-', d.name))]
        return f'{(max(nums) + 1 if nums else 1):03d}-{self.slug}'

    def f_plantilla(self):
        if not self.est.get('proyecto'):
            self.est['proyecto'] = str(self.proyectos / self.nombre_proyecto())
            self.guardar()
        P = self.P
        if self.pl['falta'] and not self.dry:
            raise FaseError('falta ' + '; '.join(self.pl['falta']))
        # el guion, sin las líneas de guiones.quitar_lineas
        texto = sin_prueba_privada(self.guion.read_text(encoding='utf-8'))
        palabra = self.est['palabra']
        if del_repo(self.PLANTILLA):
            self.plantilla_del_repo(P, texto, palabra)
        else:
            self.plantilla_de_fuera(P, texto, palabra)
        if self.dry:
            return
        if not (P / 'config.json').exists() and (P / 'config.base.json').exists():
            shutil.copy2(P / 'config.base.json', P / 'config.json')
        if not (P / 'config.json').exists():
            raise FaseError(f'{P} no tiene config.json (ni config.base.json) después de la plantilla')
        cfg = (P / 'config.json').read_text(encoding='utf-8')
        nuevo, n = re.subn(r'("keyword"\s*:\s*)"[^"]*"', lambda m: m.group(1) + json.dumps(palabra, ensure_ascii=False), cfg, count=1)
        if not n: raise FaseError('config.json de la plantilla sin "keyword"')
        (P / 'config.json').write_text(nuevo, encoding='utf-8')
        if not self.est.get('huellas_personajes'):
            self.est['huellas_personajes'] = huellas_personajes(P, self.GLOBS)
            self.est['origen_personajes'] = self.origenes(self.est['huellas_personajes'])
            self.est['huellas_originales'] = originales_personajes(self.c)
            if not self.est['huellas_personajes'] and not self.est['huellas_originales']:
                raise FaseError(f'{P} no tiene los archivos de los personajes ({", ".join(self.GLOBS)}) ni los encuentro '
                                'en las carpetas de la cuenta')
            self.guardar()
        if self.c.idioma.startswith('es'):
            self.avisa_ingles(texto, json.loads(nuevo).get('voz', {}).get('pronunciacion', {}))

    def plantilla_del_repo(self, P, texto, palabra):
        """plantillas/nuevo-proyecto.py: copia plantillas/<p>/ y ejecuta su motor/proyecto.py con la cuenta (contrato en
        plantillas/INTERFAZ.md). Un proyecto nuevo se monta en <P>.tmp-<pid> y se renombra al acabar; uno que ya existe
        (--retomar) se actualiza encima con --forzar, que no toca voz/, guion/ ni las escenas ya dibujadas."""
        limpio = self.dir / 'guion-limpio.md'
        nuevo = not P.exists()
        destino = P.with_name(P.name + f'.tmp-{os.getpid()}') if nuevo else P
        cmd = [PY, str(NUEVO_PROYECTO), '--cuenta', self.c.nombre, '--destino', str(destino), '--guion', str(limpio),
               '--plantilla', self.PLANTILLA.name]
        if not nuevo:
            if not (P / 'motor' / 'hacer-reel.py').exists():
                raise FaseError(f'{P} existe pero no es un proyecto de la plantilla: no lo piso')
            cmd.append('--forzar')
        if self.dry:
            print(f'# {limpio} = el guion sin las líneas de guiones.quitar_lineas')
            print('$ ' + ' '.join(shlex.quote(str(x)) for x in cmd) + (f' && mv {destino} {P}' if nuevo else ''))
            print(f'# config.json "keyword" = "{palabra}"')
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        limpio.write_text(texto, encoding='utf-8')
        if nuevo:
            shutil.rmtree(destino, ignore_errors=True)
            self.proyectos.mkdir(parents=True, exist_ok=True)
        try:
            self.sh(cmd, cwd=RAIZ, salida=self.dir / 'logs' / 'nuevo-proyecto.txt', timeout=900)
        except FaseError:
            if nuevo:
                shutil.rmtree(destino, ignore_errors=True)
            raise
        if nuevo:
            os.rename(destino, P)             # copia entera o nada: un corte a medias no deja un proyecto roto
        if not (P / 'guion' / 'guion.md').exists():
            raise FaseError(f'nuevo-proyecto.py no ha dejado {P}/guion/guion.md')

    def plantilla_de_fuera(self, P, texto, palabra):
        """estilo.plantilla_dir fuera del repo (una plantilla vieja, pruebas): cp -R, el guion, fabrica-cuenta.json y el
        gancho de la plantilla si lo trae, con la cuenta en el entorno."""
        if self.dry:
            print(f'$ cp -R {self.PLANTILLA} {P}.tmp && mv {P}.tmp {P}' + (f'   # OJO: falta {"; ".join(self.pl["falta"])}'
                                                                           if self.pl['falta'] else ''))
            print(f'# guion → {P}/guion/guion.md (sin las líneas de guiones.quitar_lineas) · {P}/fabrica-cuenta.json · '
                  f'el gancho de la plantilla ({" | ".join(self.pl["preparar"])}, el primero que exista) con FABRICA_CUENTA · '
                  f'config.json (o config.base.json) con "keyword": "{palabra}"')
            return
        if not P.exists():
            tmp = P.with_name(P.name + f'.tmp-{os.getpid()}')
            shutil.rmtree(tmp, ignore_errors=True)
            self.proyectos.mkdir(parents=True, exist_ok=True)
            shutil.copytree(self.PLANTILLA, tmp, symlinks=True)
            os.rename(tmp, P)                 # copia entera o nada: un corte a medias no deja un proyecto roto
        elif not (P / 'motor' / 'hacer-reel.py').exists():
            raise FaseError(f'{P} existe pero no es un proyecto de la plantilla: no lo piso')
        (P / 'guion').mkdir(exist_ok=True)
        (P / 'guion' / 'guion.md').write_text(texto, encoding='utf-8')
        (P / 'fabrica-cuenta.json').write_text(json.dumps(cuenta_para_plantilla(self.c, palabra), ensure_ascii=False,
                                                          indent=1) + '\n', encoding='utf-8')
        gancho = next((g for g in self.pl['preparar'] if (P / g).is_file()), None)
        if gancho:
            # el gancho de la plantilla: mete los personajes, el fondo y la config de la cuenta en el proyecto. Lo lee
            # todo del entorno (FABRICA_CUENTA, FABRICA_RAIZ, FABRICA_CUENTA_JSON, FABRICA_PROYECTO); idempotente
            self.sh([PY, gancho], salida=self.dir / 'logs' / 'preparar-cuenta.txt', timeout=900,
                    env={**self.env(), 'FABRICA_PROYECTO': str(P)})

    def origenes(self, huellas):
        """{ruta relativa en el proyecto: ruta absoluta de su origen} para restaurar una copia tocada: el mismo archivo
        de la plantilla o, si no, el de la carpeta de un personaje con el mismo nombre y la misma huella."""
        out = {}
        originales = {**piezas_comunes(), **originales_personajes(self.c)}
        for rel, h in huellas.items():
            en_plantilla = self.PLANTILLA / rel
            if en_plantilla.is_file() and sha256(en_plantilla) == h:
                out[rel] = str(en_plantilla); continue
            out[rel] = next((r for r, hh in originales.items() if hh == h and Path(r).name == Path(rel).name), None)
        return out

    def vigilar_personajes(self, momento):
        """El dibujo de los personajes sigue como salió de la plantilla. Si un claude -p (escenas, QA, arreglo) ha tocado
        una copia del proyecto, se restaura desde su origen y se avisa; si el origen ya no es el de la huella (o no está),
        o si se ha tocado un original de la carpeta de un personaje, CUARENTENA."""
        if self.dry:
            print(f'# ({momento}: sha256 de {", ".join(self.GLOBS)} y de los originales de los personajes contra la huella '
                  'de tras la plantilla; si cambió, se restaura desde su origen o CUARENTENA)'); return
        orig_ref = self.est.get('huellas_originales') or {}
        if orig_ref:
            orig_ahora = originales_personajes(self.c)
            tocados = [r for r, h in orig_ref.items() if orig_ahora.get(r) != h]
            if tocados:
                raise Cuarentena(f'{momento}: se ha tocado el dibujo ORIGINAL de los personajes, fuera del proyecto '
                                 f'({", ".join(tocados)}): míralo antes de seguir')
        ref = self.est.get('huellas_personajes')
        if not ref:                       # producción de antes de esta regla: la referencia es la plantilla
            ref = self.est['huellas_personajes'] = huellas_personajes(self.PLANTILLA, self.GLOBS)
            self.est['origen_personajes'] = {r: str(self.PLANTILLA / r) for r in ref}
            self.guardar()
        origen = self.est.get('origen_personajes') or {}
        ahora = huellas_personajes(self.P, self.GLOBS)
        cambiados = [r for r in ref if ahora.get(r) != ref[r]]
        nuevos = [r for r in ahora if r not in ref]
        if nuevos:
            self.aviso(f'{momento}: archivos nuevos con nombre de personaje (no se usan solos, pero míralos): {", ".join(nuevos)}')
        if not cambiados:
            return
        malos = []
        for r in cambiados:
            o = Path(origen.get(r) or self.PLANTILLA / r)
            if o.is_file() and sha256(o) == ref[r]:
                (self.P / r).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(o, self.P / r)
            else:
                malos.append(r)
        if malos:
            raise Cuarentena(f'{momento}: se ha tocado el dibujo de los personajes ({", ".join(malos)}) y su origen ya '
                             'no tiene esa versión para restaurarlo')
        self.aviso(f'{momento}: se había tocado el dibujo de los personajes ({", ".join(cambiados)}); restaurado desde su '
                   'origen')

    def avisa_ingles(self, texto, pron):
        """Los nombres en inglés van al diccionario voz.pronunciacion ANTES de la voz (cuentas en castellano).
        Aquí solo se avisa de los que lo parecen y no están: la voz los leerá en castellano."""
        voz = ' '.join(f for _, f in cifras_voz.frases(self.P / 'guion' / 'guion.md'))
        raros = set()
        for m in re.finditer(r'\b[A-Z][a-z]+\b', voz):
            w = m.group(0)
            if re.search(r'[wk]|sh|th|tt|ck|ee|oo', w) and not any(w in k for k in pron):
                raros.add(w)
        if raros:
            self.aviso('nombres que parecen en inglés y no están en voz.pronunciacion: ' + ', '.join(sorted(raros)))

    # ---------------------------------------------------------------- 2. voz buena, en segundo plano
    def orden_voz(self, extra=''):
        return (f'nohup {shlex.quote(str(self.KIT / "con-gpu.sh"))} env PYTORCH_ENABLE_MPS_FALLBACK=1 '
                f'{shlex.quote(str(self.PYVOZ))} motor/voz.py guion/guion.md{extra} > voz-log.txt 2>&1; echo $? > voz-hecha')

    def f_voz_lanzada(self):
        fx = self.fase('voz_lanzada')
        if self.dry:
            print(f'$ cd {self.P} && ( {self.orden_voz()} ) &   # en segundo plano'); return
        if (self.P / 'voz-hecha').exists():
            self.log('la voz ya estaba hecha'); return
        if vivo(fx.get('pid'), 'con-gpu.sh'):
            self.log('la voz ya está en marcha (pid', fx['pid'], ')'); return
        self.lanzar_voz()

    def lanzar_voz(self):
        (self.P / 'voz-hecha').unlink(missing_ok=True)
        p = subprocess.Popen(['/bin/sh', '-c', self.orden_voz()], cwd=str(self.P), env=self.env(), start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fx = self.fase('voz_lanzada')
        fx.update({'pid': p.pid, 'lanzada': ahora()})
        self.guardar()
        self.log('voz lanzada en segundo plano (pid', p.pid, '), por la cola de la GPU')

    # ---------------------------------------------------------------- 3. voz de prueba con say
    def f_prueba(self):
        filas = cifras_voz.frases(self.P / 'guion' / 'guion.md') if not self.dry or self.P.exists() else \
            cifras_voz.frases(self.guion)
        tmp = self.P / 'voz' / '_prueba'
        voz_say = VOZ_SAY.get(self.c.idioma, 'Monica')
        if self.dry:
            print(f'$ say -v {voz_say} -f fila.txt -o {tmp}/NN.aiff && ffmpeg -i NN.aiff -ar 24000 -ac 1 -c:a pcm_s16le NN.wav'
                  f'   # × {len(filas)} filas, juntas con 0,14 s → voz/prueba.wav'); return
        tmp.mkdir(parents=True, exist_ok=True)
        trozos = []
        for i, (_, f) in enumerate(filas, 1):
            (tmp / f'{i:02d}.txt').write_text(f, encoding='utf-8')
            self.sh(['say', '-v', voz_say, '-f', str(tmp / f'{i:02d}.txt'), '-o', str(tmp / f'{i:02d}.aiff')], timeout=120)
            self.sh(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp / f'{i:02d}.aiff'), '-ar', '24000', '-ac', '1',
                     '-c:a', 'pcm_s16le', str(tmp / f'{i:02d}.wav')], timeout=120)
            trozos.append(tmp / f'{i:02d}.wav')
        with wave.open(str(self.P / 'voz' / 'prueba.wav'), 'wb') as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(24000)
            silencio = b'\x00\x00' * int(24000 * 0.14)
            out.writeframes(b'\x00\x00' * int(24000 * 0.25))
            for k, t in enumerate(trozos):
                with wave.open(str(t), 'rb') as w: out.writeframes(w.readframes(w.getnframes()))
                if k < len(trozos) - 1: out.writeframes(silencio)
        shutil.rmtree(tmp, ignore_errors=True)
        self.fase('prueba')['duracion_s'] = ffprobe_duracion(self.P / 'voz' / 'prueba.wav')

    # ---------------------------------------------------------------- 4. montar con la voz de prueba
    @staticmethod
    def por_dibujar(salida):
        """Las escenas que construir.py dice que faltan: «HAY QUE DIBUJAR N escena(s)» y luego «  - id | filas [n] |
        s a e s | descripción». Manda construir.py (el archivo de la escena no existe o sigue con el rótulo de esqueleto),
        no la tabla de preparar.py, que marca «HAY QUE DIBUJAR:» toda escena que no está en el catálogo aunque ya esté dibujada."""
        cab = re.search(r'HAY QUE DIBUJAR \d+ escena', salida)
        if not cab: return []
        bloque = salida[cab.start():]
        out = []
        for m in re.finditer(r'^\s+- (\S+) \| filas \[([^\]]*)\] \| ([\d.]+) a ([\d.]+) s \| (.*)$', bloque, re.M):
            out.append({'id': m.group(1), 'filas': m.group(2), 'desde': float(m.group(3)), 'hasta': float(m.group(4)),
                        'descripcion': m.group(5).strip()})
        if not out:   # el formato cambió: que no pase en silencio
            out.append({'id': '?', 'filas': '', 'desde': 0, 'hasta': 0, 'descripcion': 'hacer-reel dice HAY QUE DIBUJAR (ver log)'})
        return out

    def f_reel_prueba(self):
        _, out = self.sh([PY, 'motor/hacer-reel.py', 'guion/guion.md', 'voz/prueba.wav'], salida=self.dir / 'logs' / 'reel-prueba.txt',
                         timeout=3600)
        if self.dry: return
        faltan = self.por_dibujar(out)
        self.fase('reel_prueba')['por_dibujar'] = faltan
        self.log(f'{len(faltan)} escena(s) por dibujar' if faltan else 'todas las escenas salen de la biblioteca')

    # ---------------------------------------------------------------- 5. dibujar con claude -p
    def claude(self, prompt, valores, salida, traza, permisos='auto', herramientas=None, timeout=3 * 3600, hueco=True):
        """claude -p con su candado de hueco; si hay una traza de un intento cortado, retoma esa sesión."""
        retomar = None
        if not self.dry and Path(traza).exists() and not Path(salida).exists():
            m = re.findall(r'"session_id":"([0-9a-f-]{36})"', Path(traza).read_text(errors='replace'))
            retomar = m[-1] if m else None
            if retomar: self.log('retomo la sesión de claude cortada', retomar[:8])
        add = [self.PLANTILLA, self.proyectos, self.dir] + ([self.c.receta.parent] if self.c.receta else [])
        valores = {**self.c.placeholders(), 'NN': self.nn, 'SLUG': self.slug, 'PROYECTO': self.P,
                   'PALABRA': self.est['palabra'], 'PLANTILLA': self.PLANTILLA, 'SALIDA': salida, 'HF': self.HF,
                   'HOOK_ORIGINAL': self.hook_bloque() if not self.dry else '(dry-run)',
                   'ORIGINAL_TRAMOS': self.movimiento_bloque() if not self.dry else '(dry-run)', **valores}
        with Hueco(self.log, dry=self.dry or not hueco):
            r = claude_headless.ejecutar(PROMPTS / prompt, valores, cwd=self.P, add_dirs=add, modelo=self.modelo,
                                         permisos=permisos, salida_esperada=salida, timeout=timeout,
                                         herramientas=herramientas_trabajo(self.HF) if herramientas is None else herramientas,
                                         env_extra={'FABRICA_CUENTA': self.c.nombre, 'FABRICA_RAIZ': str(RAIZ)},
                                         traza=traza, retomar=retomar, dry_run=self.dry)
        if not self.dry:
            self.log(f'claude {prompt}: rc {r.rc}, modelo {r.modelo}, salida {"sí" if r.datos is not None else "no"}'
                     + (f', {r.esperas} espera(s) al límite' if r.esperas else ''))
        self.vigilar_personajes(f'tras {prompt}')
        return r

    @staticmethod
    def apartar_salida(salida):
        """Un resultado.json de un claude que no acabó bien se aparta: así el siguiente intento retoma la sesión cortada
        (claude() solo retoma si no hay salida) y no se fía de un resultado a medias."""
        s = Path(salida)
        if s.exists():
            s.replace(s.with_name(f'{s.stem}-cortado-{datetime.now():%Y%m%d-%H%M%S}{s.suffix}'))

    def f_hook_original(self):
        """Decisión 18-nov-2026: si el original enseña un texto o una imagen en el hook, el nuestro también."""
        carpeta = self.dir / 'hook-original'
        if self.dry:
            print(f'$ {PY} -m motor.hook_original {self.guion} --dir {carpeta}')
            print(f'$ {PY} -m motor.movimiento analizar {carpeta}/original.mp4 {self.P}/guion/guion.md --dir {carpeta}   # → {self.P}/original/movimiento.json'); return
        datos = hook_original.analizar(self.guion, carpeta, marca=self.c.marca, modelo='sonnet')
        hook_original.copiar_imagenes(datos, carpeta, self.P)
        if datos.get('sin_original'):
            self.aviso(f'hook del original sin analizar: {datos["sin_original"][:200]}')
        # el calco del movimiento (decisión 19-nov-2026): los golpes solo donde se mueve el original, alineado por frase
        mov = movimiento.analizar(carpeta / 'original.mp4', self.P / 'guion' / 'guion.md', carpeta,
                                  hook_hasta_s=datos.get('hook_hasta_s'), modelo='sonnet')
        (self.P / 'original').mkdir(exist_ok=True)
        (self.P / 'original' / 'movimiento.json').write_text(json.dumps(mov, ensure_ascii=False, indent=1), encoding='utf-8')
        self.fase('hook_original')['movimiento'] = movimiento.resumen(mov)
        if mov.get('sin_original'):
            self.aviso(f'sin el movimiento del original, el vídeo sale sin golpes: {mov["sin_original"][:200]}')
        elif mov.get('alineado') != 'frases':
            self.aviso('el original no se ha podido alinear frase a frase: los golpes van en proporción (hook con hook, '
                       'cuerpo con cuerpo)')

    def movimiento_bloque(self):
        ruta = self.dir / 'hook-original' / 'movimiento.json'
        return movimiento.bloque_escenas(json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else None)

    def hook_bloque(self):
        ruta = self.dir / 'hook-original' / 'hook-original.json'
        datos = json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else None
        return hook_original.bloque(datos)

    def f_escenas(self):
        faltan = [] if self.dry else self.fase('reel_prueba').get('por_dibujar', [])
        if self.dry:
            print('# (solo si reel_prueba dijo HAY QUE DIBUJAR)')
            faltan = [{'id': '<id>', 'filas': 'N', 'desde': 0, 'hasta': 0, 'descripcion': '<lo que diga hacer-reel>'}]
        if not faltan: return
        n = self.est['intentos'].get('escenas', 0)
        if n >= 2:
            raise Cuarentena('las escenas siguen sin dibujar después de dos intentos de claude: '
                             + ', '.join(e['id'] for e in faltan))
        self.est['intentos']['escenas'] = n + 1; self.guardar()
        lista = '\n'.join(f'- {e["id"]} · filas {e["filas"]} · {e["desde"]:.2f}-{e["hasta"]:.2f} s · {e["descripcion"]}' for e in faltan)
        salida = self.dir / f'escenas-{n + 1}' / 'resultado.json'
        r = self.claude('escenas.md', {'ESCENAS': lista}, salida, self.dir / f'escenas-{n + 1}' / 'claude.jsonl')
        if self.dry: return
        self.fase('escenas')['resultado'] = r.datos
        # se comprueba de verdad, no por lo que diga claude
        _, out = self.sh([PY, 'motor/hacer-reel.py', 'guion/guion.md', 'voz/prueba.wav'],
                         salida=self.dir / 'logs' / f'reel-prueba-tras-escenas-{n + 1}.txt', timeout=3600)
        quedan = self.por_dibujar(out)
        if quedan and not r.ok:
            # claude no ha llegado a acabar (límite del plan más largo que el timeout, caída, sin resultado.json): eso
            # no es culpa del vídeo y no gasta intento. Queda en «error» y --retomar sigue la misma sesión.
            self.fase('reel_prueba')['por_dibujar'] = quedan
            self.est['intentos']['escenas'] = n; self.guardar()
            self.apartar_salida(salida)
            raise FaseError(f'claude de escenas no ha acabado (rc {r.rc}, resultado.json {"sí" if r.datos is not None else "no"}): '
                            f'{(r.error or r.texto or "")[-300:]} · no cuenta como intento; se retoma con --retomar')
        if not r.ok:
            self.aviso(f'claude de escenas no acabó bien (rc {r.rc}), pero hacer-reel ya no pide dibujar nada')
        if quedan:
            self.fase('reel_prueba')['por_dibujar'] = quedan
            if n + 1 >= 2:
                raise Cuarentena('quedan escenas por dibujar: ' + ', '.join(e['id'] for e in quedan))
            self.log(f'claude no ha dibujado todo ({len(quedan)} pendientes): segundo intento')
            return self.f_escenas()
        for p in (r.datos or {}).get('pendientes', []) if isinstance(r.datos, dict) else []:
            self.aviso(f'escenas: {p}')

    # ---------------------------------------------------------------- 6. esperar a la voz buena
    def f_voz(self):
        hecha = self.P / 'voz-hecha'
        if self.dry:
            print(f'# espera a que exista {hecha} (máx. {ESPERA_VOZ // 3600} h); si la voz murió, se relanza una vez'); return
        fx = self.fase('voz_lanzada')
        if not hecha.exists() and not vivo(fx.get('pid'), 'con-gpu.sh'):
            self.log('la voz no está en marcha ni hecha: la lanzo'); self.lanzar_voz()
        fin, ultimo = time.time() + ESPERA_VOZ, 0
        while not hecha.exists():
            if time.time() > fin:
                raise FaseError(f'la voz no ha acabado en {ESPERA_VOZ // 3600} h (¿la cola de la GPU está atascada?)')
            if not vivo(self.fase('voz_lanzada').get('pid'), 'con-gpu.sh') and not hecha.exists():
                time.sleep(5)
                if hecha.exists(): break
                raise FaseError('el proceso de la voz ha muerto sin dejar voz-hecha')
            if time.time() - ultimo > 900:
                log = (self.P / 'voz-log.txt')
                cola = log.read_text(errors='replace').strip().splitlines()[-1:] if log.exists() else []
                self.log('esperando a la voz…', cola[0][:120] if cola else '(en la cola de la GPU)')
                ultimo = time.time()
            time.sleep(30)
        rc = hecha.read_text().strip() or '0'
        if rc != '0' or not (self.P / 'voz' / 'voz.wav').exists():
            n = self.est['intentos'].get('voz', 0)
            if n >= 1:
                raise FaseError(f'la voz ha fallado dos veces (código {rc}); mira {self.P}/voz-log.txt')
            self.est['intentos']['voz'] = 1
            self.log(f'la voz salió con código {rc}: la relanzo una vez (la caché por texto aprovecha lo hecho)')
            shutil.copy(self.P / 'voz-log.txt', self.dir / 'logs' / 'voz-log-fallo-1.txt') if (self.P / 'voz-log.txt').exists() else None
            self.lanzar_voz()
            return self.f_voz()
        self.fase('voz')['duracion_s'] = ffprobe_duracion(self.P / 'voz' / 'voz.wav')
        shutil.copy(self.P / 'voz-log.txt', self.dir / 'logs' / 'voz-log.txt') if (self.P / 'voz-log.txt').exists() else None

    # ---------------------------------------------------------------- 7. revisa_voz y una ronda de retoques
    def retoque(self, filas, log, otra_semilla=False):
        """motor/voz.py --solo N,M --intentos 6 por la cola de la GPU (los retoques pasan delante), esperando.
        otra_semilla: con --solo repite la misma semilla, así que para una segunda vuelta se sube voz.semilla (y la de
        cada subclave de voz que tenga la suya, la del otro personaje) y voz.parecido_minimo a 0,95 solo para esa
        pasada, y el config.json se deja como estaba."""
        orden = [str(self.KIT / 'con-gpu.sh'), 'env', 'PYTORCH_ENABLE_MPS_FALLBACK=1', str(self.PYVOZ), 'motor/voz.py', 'guion/guion.md',
                 '--solo', ','.join(map(str, filas)), '--intentos', '6']
        cfg_ruta = self.P / 'config.json'
        original = None if self.dry else cfg_ruta.read_text(encoding='utf-8')
        if otra_semilla and not self.dry:
            c = json.loads(original)
            c['voz']['semilla'] = c['voz'].get('semilla', 7) + 50
            for sub in c['voz'].values():
                if isinstance(sub, dict) and 'semilla' in sub: sub['semilla'] = sub.get('semilla', 7) + 50
            c['voz']['parecido_minimo'] = max(0.95, c['voz'].get('parecido_minimo', 0.85))
            cfg_ruta.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding='utf-8')
        elif otra_semilla:
            print('# (config.json: voz.semilla y la de cada personaje +50, parecido_minimo 0,95 solo para esta pasada)')
        try:
            self.sh(orden, salida=log, timeout=4 * 3600)
        finally:
            if original is not None: cfg_ruta.write_text(original, encoding='utf-8')

    def f_revisa_voz(self):
        revisa = [str(self.PYVOZ), 'motor/revisa_voz.py', 'guion/guion.md']
        _, out = self.sh(revisa, salida=self.P / 'revisa-voz.txt', timeout=3600)
        if self.dry:
            print('# (solo si dice «Regenerar: N,M»)')
            self.retoque(['N', 'M'], self.P / 'voz-retoque-log.txt'); return
        shutil.copy(self.P / 'revisa-voz.txt', self.dir / 'logs' / 'revisa-voz-1.txt')
        m = re.search(r'^Regenerar:\s*(.+)$', out, re.M)
        filas = [int(x) for x in re.findall(r'\d+', m.group(1))] if m else []
        rees = re.search(r'^Reescribir en el guion.*?:\s*(.+)$', out, re.M)
        if rees and re.search(r'\d', rees.group(1)):
            self.aviso(f'revisa_voz: frases que empiezan por «Y» (habría que reescribirlas): {rees.group(1).strip()}')
        fx = self.fase('revisa_voz')
        fx['regenerar'] = filas
        if not filas: return
        self.log('retoque de voz (una ronda):', filas)
        self.retoque(filas, self.P / 'voz-retoque-log.txt')
        _, out2 = self.sh(revisa, salida=self.P / 'revisa-voz.txt', timeout=3600)
        shutil.copy(self.P / 'revisa-voz.txt', self.dir / 'logs' / 'revisa-voz-2.txt')
        m2 = re.search(r'^Regenerar:\s*(.+)$', out2, re.M)
        siguen = [int(x) for x in re.findall(r'\d+', m2.group(1))] if m2 else []
        fx['siguen'] = siguen
        if siguen:
            # una sola ronda (cada vuelta a la cola cuesta): lo que siga raro se apunta; las cifras, los «no» y los
            # nombres los vigila la fase de cifras, que sí puede mandar el vídeo a cuarentena
            self.aviso(f'revisa_voz: tras el retoque siguen flojas las frases {",".join(map(str, siguen))} (ver revisa-voz-2.txt)')

    # ---------------------------------------------------------------- 8. montar con la voz buena
    def montar(self, nombre):
        _, out = self.sh([PY, 'motor/hacer-reel.py', 'guion/guion.md', 'voz/voz.wav', '--retranscribir'],
                         salida=self.dir / 'logs' / f'{nombre}.txt', timeout=3600)
        if not self.dry and self.por_dibujar(out):
            raise FaseError('con la voz buena hacer-reel dice HAY QUE DIBUJAR: ' + ', '.join(e['id'] for e in self.por_dibujar(out)))

    def f_reel(self):
        self.montar('reel')
        if not self.dry:
            self.solo_explica()

    def solo_explica(self):
        """Decisión 19-nov-2026. Con los tiempos de la voz buena: del 0 al SOLO_EXPLICA_S solo habla y sale en plano el que dice el
        hook. Si no, el guion está mal (guiones/check.py ya lo para al escribirlo): no se publica."""
        try:
            t = (self.P / 'datos-reel.js').read_text(encoding='utf-8')
            R = json.loads(t[t.index('{'):].rstrip().rstrip(';'))
        except (OSError, ValueError):
            return
        turnos, planos = R.get('turnos') or [], R.get('planos') or []
        if not R.get('dupla') or not turnos:
            return
        quien = turnos[0][2]
        malos = [f'habla {x[2]} en el segundo {x[0]:.1f}' for x in turnos if x[2] != quien and x[0] < SOLO_EXPLICA_S]
        malos += [f'sale en plano {x[2]} en el segundo {x[0]:.1f}' for x in planos if x[2] != quien and x[0] < SOLO_EXPLICA_S]
        if malos:
            raise Cuarentena(f'los primeros {SOLO_EXPLICA_S:g} s tienen que ser solo de {quien} (decisión 19-nov-2026) y '
                             + ', '.join(dict.fromkeys(malos)) + '. Hay que mover esa fila del guion a después y rehacerlo.')

    # ---------------------------------------------------------------- 9. cifras voz ↔ guion
    def comprobar_cifras(self, n):
        g, t = self.P / 'guion' / 'guion.md', self.P / 'voz' / 'transcript.json'
        if self.dry:
            print(f'$ {PY} {MOTOR / "cifras_voz.py"} {g} {t} --json {self.dir}/cifras-{n}.json'); return None
        pron = json.loads((self.P / 'config.json').read_text(encoding='utf-8')).get('voz', {}).get('pronunciacion', {})
        r = cifras_voz.comprobar(g, t, pron)
        (self.dir / f'cifras-{n}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
        for m in r['malas']:
            self.log(f'cifras: fila {m["fila"]} {"; ".join(m["motivos"])} · oído: {m["oido"][:120]}')
        return r

    def f_cifras(self):
        fx = self.fase('cifras')
        r = self.comprobar_cifras(1 if not fx.get('regenerado') else 2)
        if self.dry:
            print('# (solo si alguna fila no casa: se regenera UNA vez con otra semilla, se retranscribe y se comprueba)')
            self.retoque(['N'], self.P / 'voz-cifras-log.txt', otra_semilla=True)
            self.montar('reel-tras-cifras'); self.comprobar_cifras(2); return
        if r['ok']: return
        if fx.get('regenerado'):
            raise Cuarentena('la voz no dice lo que pone el guion: ' + ' · '.join(
                f'fila {m["fila"]}: {"; ".join(m["motivos"])}' for m in r['malas']))
        filas = [m['fila'] for m in r['malas']]
        fx['filas'] = filas; self.guardar()
        self.log('cifras: regenero una vez las filas', filas)
        self.retoque(filas, self.P / 'voz-cifras-log.txt', otra_semilla=True)
        self.montar('reel-tras-cifras')
        fx['regenerado'] = True; self.guardar()
        r2 = self.comprobar_cifras(2)
        if not r2['ok']:
            raise Cuarentena('la voz no dice lo que pone el guion (también tras regenerar): ' + ' · '.join(
                f'fila {m["fila"]}: {"; ".join(m["motivos"])}' for m in r2['malas']))

    # ---------------------------------------------------------------- 10. check y snapshots
    def duracion_reel(self):
        try:
            t = (self.P / 'datos-reel.js').read_text(encoding='utf-8')
            return float(json.loads(t[t.index('{'):].rstrip().rstrip(';'))['duracion'])
        except Exception:
            return ffprobe_duracion(self.P / 'voz' / 'voz.wav') or 60.0

    def f_check(self):
        rc, out = self.sh(['npx', '--yes', self.HF, 'check'], salida=self.dir / 'logs' / 'check.txt', timeout=1800, comprobar=False)
        if self.dry:
            print(f'$ cd {self.P} && npx --yes {self.HF} snapshot --at <10 instantes> && {PY} motor/hoja.py snapshots hoja.png 5')
            print('# (si el check no da «passed»: claude -p prompts/arreglo.md una vez con la salida del check)')
            return
        if rc != 0 or not re.search(r'check passed', out, re.I):
            n = self.est['intentos'].get('arreglo_check', 0)
            if n >= 1:
                raise Cuarentena('hyperframes check no pasa ni después del arreglo: ' + out.strip()[-400:])
            self.est['intentos']['arreglo_check'] = 1; self.guardar()
            try:
                self.arreglar('el check de HyperFrames no da «passed»', [out.strip()[-3000:]], [], 'check')
            except FaseError:
                self.est['intentos']['arreglo_check'] = 0; self.guardar()   # no ha llegado a arreglar: no cuenta
                raise
            rc, out = self.sh(['npx', '--yes', self.HF, 'check'], salida=self.dir / 'logs' / 'check-2.txt', timeout=1800, comprobar=False)
            if rc != 0 or not re.search(r'check passed', out, re.I):
                raise Cuarentena('hyperframes check no pasa ni después del arreglo: ' + out.strip()[-400:])
        # una hoja de snapshots rápida (para el que mire luego; no bloquea)
        dur = self.duracion_reel()
        ts = ','.join(f'{dur * (k + 0.5) / 10:.1f}' for k in range(10))
        shutil.rmtree(self.P / 'snapshots', ignore_errors=True)
        rc, out = self.sh(['npx', '--yes', self.HF, 'snapshot', '--at', ts], salida=self.dir / 'logs' / 'snapshot.txt',
                          timeout=1800, comprobar=False)
        if rc == 0:
            self.sh([PY, 'motor/hoja.py', 'snapshots', 'hoja.png', '5'], comprobar=False, timeout=600)
        else:
            self.aviso('no he podido sacar los snapshots (no bloquea): ver logs/snapshot.txt')

    # ---------------------------------------------------------------- 11-13. render, verificar, exportar
    def f_render(self):
        self.vigilar_personajes('antes del render')
        mp4 = self.P / 'reel.mp4'
        antes = mp4.stat().st_mtime if mp4.exists() else 0
        self.sh([str(self.KIT / 'con-render.sh'), 'npx', '--yes', self.HF, 'render', '--quality', 'looks', '--fps', str(getattr(self.c, 'fps', 30)), '--no-browser-gpu',
                 '--output', 'reel.mp4'], salida=self.dir / 'logs' / 'render.txt', timeout=4 * 3600)
        if not self.dry and (not mp4.exists() or mp4.stat().st_mtime <= antes):
            raise FaseError('el render no ha dejado un reel.mp4 nuevo')

    def f_verificar(self):
        rc, out = self.sh([PY, 'motor/verificar.py', 'reel.mp4', 'voz/voz.wav'], salida=self.dir / 'logs' / 'verificar.txt',
                          timeout=1800, comprobar=False)
        if self.dry: return
        if rc != 0:
            raise FaseError('motor/verificar.py falló: ' + out.strip()[-400:])
        fx = self.fase('verificar')
        c = re.search(r'correlacion ([\d.-]+)', out)
        r = re.search(r'racha mas larga de fotogramas casi iguales: \d+ fotogramas \(([\d.]+) s\)', out)
        fx['correlacion'] = float(c.group(1)) if c else None
        fx['racha_quieta_s'] = float(r.group(1)) if r else None
        # el audio del render tiene que ser la voz (la boca no se mide)
        if fx['correlacion'] is not None and fx['correlacion'] < 0.8:
            raise FaseError(f'el audio del render no casa con la voz (correlación {fx["correlacion"]})')
        if fx['correlacion'] is not None and fx['correlacion'] < 0.95:
            self.aviso(f'verificar: correlación del audio con la voz algo baja ({fx["correlacion"]})')
        if fx['racha_quieta_s'] and fx['racha_quieta_s'] > 3:
            self.aviso(f'verificar: {fx["racha_quieta_s"]} s seguidos casi sin movimiento')

    def f_exportar(self):
        mus, db = self.c.musica, self.c.musica_db
        env = None
        # Decisión 22-nov-2026: la música de fondo, la del original, a la misma distancia de la voz que en él (y sin música si
        # el original no la lleva). Si no hay original o falla la separación, la de la cuenta (motor/musica_original.py).
        original = self.dir / 'hook-original' / 'original.mp4'
        if not self.dry and original.exists():
            from motor import musica_original
            mo = musica_original.preparar(original, self.P / 'reel.mp4', self.dir / 'musica-original', log=self.log)
            if mo:
                self.est['musica'] = {'de': 'original', **mo}
                mus, db = (mo['musica'], mo['volumen_db']) if not mo['sin_musica'] else (None, 0)
                env = {**self.env(), 'DUCK': '0'}
            else:
                self.aviso('la música del original no se ha podido separar: va la de la cuenta')
        orden = [str(self.KIT / 'exportar.sh'), 'reel.mp4'] + ([str(mus), f'{db:g}'] if mus else [])
        if mus and not Path(mus).exists() and not self.dry:
            raise FaseError(f'no está la música: {mus}')
        self.sh(orden, salida=self.dir / 'logs' / 'exportar.txt', timeout=1800, env=env)
        if self.dry: return
        final = self.P / 'reel-final.mp4'
        if not final.exists(): raise FaseError('exportar.sh no ha dejado reel-final.mp4')
        # Decisión 23-nov-2026: si la ficha pide «Intro original», el vídeo arranca con el clip real (su voz y subtítulos en
        # español) y después entra el personaje (motor/intro_original.py)
        from motor import intro_original
        spec = intro_original.spec_de(self.guion.read_text(encoding='utf-8'))
        if spec:
            try:
                intro = intro_original.construir(spec, self.dir / 'intro', log=self.log, aviso=self.c.aviso_legal)
                intro_original.pegar(intro, final, final)
                self.est['intro_original'] = str(intro)
            except Exception as ex:   # noqa: BLE001
                raise FaseError(f'no se ha podido montar la intro con el clip original: {ex}')
        d = ffprobe_duracion(final)
        self.est['duracion_s'] = d
        if d and d > self.c.duracion_max_s:
            self.aviso(f'dura {d} s: más de {self.c.duracion_max_s} s (no bloquea)')

    # ---------------------------------------------------------------- 14. control de calidad y arreglo
    def fotogramas(self, n):
        """Un fotograma cada 2,5 s con ffmpeg y hojas de 10 (motor/hoja.py, con lo que tapa Instagram en rojo)."""
        mp4 = self.P / 'reel-final.mp4'
        qa = self.P / f'qa-fabrica-{n}'
        dur = 90.0 if self.dry else (ffprobe_duracion(mp4) or 0)
        ts = [round(k * CADA_FOTOGRAMA, 2) for k in range(int(dur / CADA_FOTOGRAMA) + 1) if k * CADA_FOTOGRAMA < dur - 0.05]
        if self.dry:
            print(f'$ ffmpeg -ss <t> -i {mp4} -frames:v 1 {qa}/parte-K/frame-NN-at-<t>s.png   # × {len(ts)} (cada {CADA_FOTOGRAMA} s)')
            print(f'$ {PY} motor/hoja.py {qa}/parte-K {qa}/hoja-K.png 5   # una hoja por cada {FOTOGRAMAS_POR_HOJA}')
            return qa, [qa / 'hoja-1.png']
        shutil.rmtree(qa, ignore_errors=True)
        hojas = []
        for k, t in enumerate(ts):
            parte = qa / f'parte-{k // FOTOGRAMAS_POR_HOJA + 1}'
            parte.mkdir(parents=True, exist_ok=True)
            self.sh(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t}', '-i', str(mp4), '-frames:v', '1',
                     str(parte / f'frame-{k:02d}-at-{t:g}s.png')], timeout=120)
        for parte in sorted(qa.glob('parte-*'), key=lambda p: int(p.name.split('-')[1])):
            hoja = qa / f'hoja-{parte.name.split("-")[1]}.png'
            self.sh([PY, 'motor/hoja.py', str(parte), str(hoja), '5'], timeout=300)
            hojas.append(hoja)
        return qa, hojas

    def saltos(self, qa):
        """Saltos de un fotograma (motor/saltos.py; el oficio del movimiento, LEEME-MOVIMIENTO.md de la plantilla) para el
        QA. Informativo: si falla, el QA sigue sin la lista."""
        mp4 = self.P / 'reel-final.mp4'
        hoja = qa / 'saltos.png'
        if self.dry:
            print(f'$ {PY} {RAIZ}/motor/saltos.py {mp4} --hoja {hoja}')
            return '(dry-run)'
        try:
            p = subprocess.run([PY, str(RAIZ / 'motor' / 'saltos.py'), str(mp4), '--hoja', str(hoja)],
                               capture_output=True, text=True, timeout=600)
            txt = (p.stdout or '').strip()
            if p.returncode not in (0, 1) or not txt:
                return 'no se pudo medir (' + (p.stderr or '').strip()[-200:] + ')'
            self.fase('qa')['saltos'] = txt.splitlines()[0]
            return txt + (f'\nHoja (pares antes|después, en orden): {hoja}' if hoja.exists() else '')
        except Exception as ex:   # noqa: BLE001
            return f'no se pudo medir ({ex})'

    def lado_a_lado(self, qa):
        """El nuestro junto al original (motor/movimiento.py): lado-a-lado.mp4 y hojas de pares cada 0,5 s para el QA.
        Decisión 19-nov-2026: antes de dar un vídeo por hecho, se mira al lado del original. Sin original, el QA lo sabe."""
        original = self.dir / 'hook-original' / 'original.mp4'
        if self.dry:
            print(f'$ {PY} -m motor.movimiento lado {self.P} --original {original} --dir {qa}/lado-a-lado')
            return '(dry-run)'
        if not original.exists() or not (self.P / 'original' / 'mapa.json').exists():
            return '(no hay original medido para este vídeo: esta parte no aplica)'
        try:
            r = movimiento.lado_a_lado(self.P, original, qa / 'lado-a-lado')
            self.fase('qa')['lado_a_lado'] = r['mp4']
            self.est['lado_a_lado'] = r['mp4']
            return r['texto']
        except Exception as ex:   # noqa: BLE001
            self.aviso(f'no he podido hacer el lado a lado con el original: {ex}'[:300])
            return f'(no se ha podido hacer el lado a lado: {ex})'[:400]

    def arreglar(self, motivo, graves, leves, etiqueta):
        salida = self.dir / f'arreglo-{etiqueta}' / 'resultado.json'
        lista = lambda xs: '\n'.join(f'- {x}' for x in xs) or '- (ninguno)'
        r = self.claude('arreglo.md', {'MOTIVO': motivo, 'GRAVES': lista(graves), 'LEVES': lista(leves),
                                              'MP4': self.P / 'reel-final.mp4'},
                        salida, self.dir / f'arreglo-{etiqueta}' / 'claude.jsonl', timeout=3 * 3600)
        if not self.dry:
            self.fase('qa' if etiqueta.startswith('qa') else 'check')[f'arreglo_{etiqueta}'] = r.datos
            if not r.ok:
                # límite del plan, caída o sin resultado.json: no es que el vídeo no tenga arreglo. Se para en «error»
                # (no en cuarentena) y quien llama devuelve el intento; --retomar sigue la misma sesión
                self.apartar_salida(salida)
                raise FaseError(f'el arreglo ({etiqueta}) no ha acabado (rc {r.rc}, resultado.json '
                                f'{"sí" if r.datos is not None else "no"}): {(r.error or r.texto or "")[-300:]}')
        return r

    def f_qa(self):
        pend = None if self.dry else self.est.get('arreglo_qa_pendiente')
        if pend:
            # el arreglo del QA anterior se cortó (límite, caída): se sigue ese, con los mismos graves y su sesión
            self.log('retomo el arreglo del QA que se cortó:', pend['etiqueta'])
            return self.arreglo_qa(pend['graves'], pend['leves'], pend['etiqueta'])
        n = self.est['intentos'].get('qa', 0) + 1
        self.est['intentos']['qa'] = n; self.guardar()
        qa, hojas = self.fotogramas(n)
        saltos = self.saltos(qa)
        lado = self.lado_a_lado(qa)
        salida = self.dir / f'qa-{n}' / 'resultado.json'
        r = self.claude('qa.md', {'MP4': self.P / 'reel-final.mp4', 'DURACION': self.est.get('duracion_s') or '?',
                                         'FOTOGRAMAS': qa, 'HOJAS': ', '.join(str(h) for h in hojas), 'SALTOS': saltos,
                                         'LADO_A_LADO': lado},
                        salida, self.dir / f'qa-{n}' / 'claude.jsonl', permisos='acceptEdits', herramientas=H_QA,
                        timeout=3600, hueco=False)
        if self.dry:
            print('# (si resultado.json trae graves y aún no se ha arreglado: claude -p prompts/arreglo.md, y otra vez '
                  'check → render → verificar → exportar → qa; si siguen, CUARENTENA)')
            self.arreglar('el control de calidad ha encontrado fallos graves', ['<graves>'], ['<leves>'], 'qa-1')
            return
        if not isinstance(r.datos, dict):
            self.est['intentos']['qa'] = n - 1
            raise FaseError(f'el control de calidad no ha dejado un resultado.json válido (rc {r.rc}): {r.error[-300:]}')
        graves = [str(x) for x in r.datos.get('graves') or []]
        leves = [str(x) for x in r.datos.get('leves') or []]
        fx = self.fase('qa')
        fx[f'qa_{n}'] = {'ok': bool(r.datos.get('ok')) and not graves, 'graves': graves, 'leves': leves}
        self.est['qa_leves'] = leves
        if not graves and r.datos.get('ok') is not False:
            return
        if not graves:   # ok: false sin graves: se trata como grave genérico
            graves = ['el control de calidad dice que no está bien: ' + str(r.datos.get('notas', ''))[:300]]
        if self.est['intentos'].get('arreglo_qa'):
            raise Cuarentena('el control de calidad sigue encontrando fallos graves tras el arreglo: ' + ' · '.join(graves))
        self.log('QA: graves →', len(graves), '· lanzo el arreglo')
        return self.arreglo_qa(graves, leves, f'qa-{n}')

    def arreglo_qa(self, graves, leves, etiqueta):
        """El único arreglo del QA. Se apunta antes como pendiente: si claude no acaba (FaseError), el vídeo queda en
        «error», el arreglo no se da por gastado y --retomar lo sigue en vez de volver a pasar el QA y mandarlo a
        cuarentena por los mismos graves."""
        self.est['intentos']['arreglo_qa'] = 1
        if not self.dry:
            self.est['arreglo_qa_pendiente'] = {'etiqueta': etiqueta, 'graves': graves, 'leves': leves}
        self.guardar()
        self.arreglar('el control de calidad independiente ha encontrado fallos graves', graves, leves, etiqueta)
        self.est.pop('arreglo_qa_pendiente', None); self.guardar()
        return 'check'    # y vuelta a check → render → verificar → exportar → qa

    # ---------------------------------------------------------------- 15. el final
    def f_final(self):
        origen = self.P / 'reel-final.mp4'
        finales = self.c.ruta('finales')
        destino = finales / f'{self.nn}-{self.slug}.mp4'
        copia = self.c.ruta('copias', self.P.name, 'reel-final.mp4') if self.c.tiene_ruta('copias') else None
        if self.dry:
            print(f'$ cp {origen} {destino}   # si no existe ya uno que no sea de esta fábrica')
            if copia: print(f'$ mkdir -p {copia.parent} && cp {origen} {copia}')
            return
        if not self.copiar_finales:
            shutil.copy2(origen, self.dir / destino.name)
            self.est['mp4'] = str(self.dir / destino.name)
            self.log('--sin-finales: el MP4 se queda en', self.est['mp4']); return
        if destino.exists() and self.est.get('mp4') != str(destino):
            raise FaseError(f'ya existe {destino} y no lo ha hecho esta fábrica: no lo piso (bórralo o cambia el slug)')
        finales.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen, destino)
        if copia:
            copia.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origen, copia)
        self.est['mp4'] = str(destino)


def producir(guion_path, nn=None, slug=None, dir_estado=None, retomar=False, dry_run=False, proyectos=None,
             sin_gpu=False, hasta=None, copiar_finales=True, modelo='opus'):
    """Produce (o retoma) un vídeo. Devuelve el estado: resultado ("ok" | "cuarentena" | "error" | None si se paró con
    --hasta/--sin-gpu), proyecto, mp4, duracion_s, palabra, avisos, fases…"""
    n0, s0, _ = ficha(guion_path)
    nn = nn or n0
    slug = slug or s0
    if not nn: raise SystemExit('No sé el número del vídeo: pásalo con --nn')
    dir_estado = Path(dir_estado or C().ruta('datos', f'{datetime.now():%Y-%m-%d}', nn))
    return Produccion(guion_path, nn, slug, dir_estado, proyectos=proyectos, dry=dry_run, sin_gpu=sin_gpu, hasta=hasta,
                      copiar_finales=copiar_finales, modelo=modelo).correr(retomar=retomar)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    _cuenta.añadir_argumento(ap)
    ap.add_argument('guion')
    ap.add_argument('--nn', help='número del vídeo (por defecto, el del nombre del guion)')
    ap.add_argument('--slug', help='slug del final (por defecto, el del nombre del guion)')
    ap.add_argument('--estado', help='carpeta del estado (por defecto <rutas.datos>/<hoy>/<NN>)')
    ap.add_argument('--proyectos', help='dónde se crea NNN-slug (por defecto rutas.proyectos)')
    ap.add_argument('--retomar', action='store_true', help='sigue desde la primera fase que no esté OK')
    ap.add_argument('--dry-run', action='store_true', help='imprime las órdenes sin ejecutar nada')
    ap.add_argument('--hasta', choices=FASES, help='se para después de esta fase')
    ap.add_argument('--sin-gpu', action='store_true', help='no lanza la voz buena y se para antes de esperarla (pruebas)')
    ap.add_argument('--sin-finales', action='store_true', help='no copia a finales/ (el MP4 se queda en la carpeta del estado)')
    ap.add_argument('--modelo', default='opus')
    a = ap.parse_args()
    _cuenta.cargar_o_salir(a.cuenta)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # que launchd al matar deje el estado guardado
    if not a.dry_run and shutil.which('caffeinate'):
        # su propio caffeinate: el de rutina.py va atado al pid de la rutina y, si esta se cae, el Mac se dormiría
        # con este vídeo a medias (-w: se va solo cuando acaba este proceso)
        subprocess.Popen(['caffeinate', '-i', '-s', '-w', str(os.getpid())], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    est = producir(a.guion, a.nn, a.slug, a.estado, retomar=a.retomar, dry_run=a.dry_run, proyectos=a.proyectos,
                   sin_gpu=a.sin_gpu, hasta=a.hasta, copiar_finales=not a.sin_finales, modelo=a.modelo)
    if not a.dry_run:
        print(json.dumps({k: est.get(k) for k in ('vid', 'resultado', 'proyecto', 'mp4', 'duracion_s', 'palabra', 'avisos',
                                                  'cuarentena')}, ensure_ascii=False, indent=1))
    sys.exit(0 if a.dry_run or est.get('resultado') in ('ok', None) else 1)


if __name__ == '__main__':
    main()
