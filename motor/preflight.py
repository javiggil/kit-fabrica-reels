#!/usr/bin/env python3
"""PREFLIGHT de la fábrica: antes de una tanda (o a mano), qué falta para que salga bien. Nunca escribe nada.

    python3 -m motor.preflight --cuenta ejemplo                    # lo de la tanda semanal (todo)
    python3 -m motor.preflight --cuenta ejemplo --modos programar  # solo lo de programar
    python3 -m motor.preflight --cuenta ejemplo --repo             # solo que el repo esté limpio

Lo que mira (según los modos; producir vídeo necesita todo):
  - el disco de rutas.datos montado (si vive en un disco externo) y con sitio; el interno con sitio; el Mac enchufado;
  - la plantilla de la cuenta y su kit, npx hyperframes, el Python del motor, los venvs de las voces;
  - claude y node; las variables del env de la cuenta (solo si tienen valor, nunca el valor); cómo se manda el correo;
  - las carpetas de los personajes (CARTA.md, rig/, voz/) y el stock de guiones;
  - EL REPO LIMPIO: ningún personaje (ni copia de sus archivos), voz, grabación, vídeo, música, env ni valor de un secreto
    de la cuenta dentro de fabrica-reels; y que personajes, música, datos y env de la cuenta viven fuera.
Devuelve (fallos, avisos): un fallo para la tanda; un aviso va al correo.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import correo  # noqa: E402
from motor import cuenta as _cuenta  # noqa: E402
from motor import plataforma  # noqa: E402

HOME = Path.home()
# el binario de Claude Code: FABRICA_CLAUDE o `claude` del PATH (el mismo que usa motor/claude_headless.py)
CLAUDE = Path(os.environ.get('FABRICA_CLAUDE') or shutil.which('claude') or 'claude')
NODE = plataforma.binario('node')
PY = plataforma.python()
LIBRE_DATOS_GB = 30
LIBRE_INTERNO_GB = 20
VENV_DE_MOTOR = {'f5': plataforma.venv_python('voz'), 'chatterbox': plataforma.venv_python('chatterbox'),
                 'kokoro': plataforma.venv_python('kokoro')}
SALTAR_DIRS = {'.git', 'node_modules', '__pycache__', '.next', '.vercel', '.venv', 'venv', '.turbo', '.pytest_cache'}
AUDIO = {'.wav', '.mp3', '.m4a', '.aiff', '.aif', '.flac', '.ogg', '.opus', '.aac'}
VIDEO = {'.mp4', '.mov', '.webm', '.mkv', '.avi', '.m4v'}
TEXTO = {'.py', '.mjs', '.js', '.ts', '.tsx', '.jsx', '.json', '.md', '.yaml', '.yml', '.txt', '.sh', '.html', '.css',
         '.env', '.toml', '.ini', '.cfg', '.sql', '.plist', '.xml', '.csv', ''}
ENV_ENV = plataforma.con_path()


def sh(cmd, timeout=120):
    try:
        p = subprocess.run(plataforma.orden(cmd, ENV_ENV), capture_output=True, text=True, timeout=timeout, env=ENV_ENV)
    except FileNotFoundError as x:
        return 127, '', str(x)
    except subprocess.TimeoutExpired:
        return 124, '', f'timeout ({timeout}s)'
    return p.returncode, p.stdout or '', p.stderr or ''


def volumen_de(ruta):
    """El disco externo donde vive la ruta (/Volumes/<disco> en Mac; la unidad D:\\, E:\\… en Windows si no es la del
    sistema); None si es del interno."""
    if plataforma.ES_WIN:
        unidad = Path(ruta).drive
        sistema = os.environ.get('SystemDrive', 'C:')
        return Path(unidad + os.sep) if unidad and unidad.upper() != sistema.upper() else None
    partes = Path(ruta).parts
    return Path('/', partes[1], partes[2]) if len(partes) > 2 and partes[1] == 'Volumes' else None


def libre_gb(ruta):
    try:
        return shutil.disk_usage(ruta).free / 1e9
    except OSError:
        return None


def sha256(f):
    h = hashlib.sha256()
    with open(f, 'rb') as fi:
        for trozo in iter(lambda: fi.read(1 << 20), b''):
            h.update(trozo)
    return h.hexdigest()


def archivos_repo():
    for base, dirs, files in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in SALTAR_DIRS]
        for f in files:
            yield Path(base) / f


def archivos_personajes(c):
    """Todos los archivos de las carpetas de los personajes de la cuenta (rig, svg, carta, voz…)."""
    out = []
    for p in c.personajes:
        r = Path(p['ruta'])
        if r.is_dir():
            out += [f for f in r.rglob('*') if f.is_file() and f.stat().st_size > 0]
    return out


def revisar_repo(c):
    """(fallos, avisos): que en el repo no haya nada que no puede entrar (ESPEC: «Qué entra en el repo y qué no»)."""
    fallos, avisos = [], []
    rel = lambda f: str(Path(f).relative_to(RAIZ))  # noqa: E731
    # lo de la cuenta vive fuera
    fuera = [('personajes.dir', getattr(c, 'personajes_dir', None)), ('estilo.musica', c.musica),
             ('el env', c.env_origen)] + [(f'rutas.{k}', v) for k, v in c._rutas.items()]
    for nombre, ruta in fuera:
        if ruta and _cuenta.dentro_del_repo(ruta):
            fallos.append(f'{nombre} ({ruta}) está dentro del repo: tiene que vivir fuera')
    # huellas de los archivos de los personajes (para cazar copias dentro del repo)
    pers = archivos_personajes(c)
    tamaños = {f.stat().st_size for f in pers}
    huellas_pers = None
    # valores del env que no pueden aparecer en ningún archivo del repo (secretos y emails)
    secretos = {k: v for k, v in c.env.items() if v and not v.startswith(('/', '~', 'http')) and (
        (re.search(r'SECRET|KEY|PASS|TOKEN', k) and len(v) >= 12) or (k in ('CORREO_A', 'CORREO_SMTP_USER') and len(v) >= 6))}
    for f in archivos_repo():
        try:
            st = f.stat()
        except OSError:
            continue
        nombre, ext, partes = f.name, f.suffix.lower(), {x.lower() for x in f.relative_to(RAIZ).parts[:-1]}
        if ext in VIDEO:
            fallos.append(f'vídeo dentro del repo: {rel(f)}')
        elif ext in AUDIO:
            if partes & {'voz', 'voces', 'referencia', 'voz-referencia', 'grabaciones', 'voice'}:
                fallos.append(f'voz o grabación dentro del repo: {rel(f)}')
            elif partes & {'musica', 'música', 'music'}:
                fallos.append(f'música dentro del repo (es de la cuenta, va en estilo.musica): {rel(f)}')
            elif 'sonidos' not in partes:
                avisos.append(f'audio dentro del repo (¿con licencia en LICENCIAS.md?): {rel(f)}')
        if (nombre == '.env' or nombre.endswith('.env') or nombre.startswith('.env.')) and \
                not nombre.endswith(('.ejemplo', '.example', '.sample', '.plantilla')):
            fallos.append(f'archivo de entorno dentro del repo: {rel(f)}')
        if nombre == 'CARTA.md' and f.relative_to(RAIZ).parts[0] != 'personajes':
            fallos.append(f'una carta de personaje dentro del repo: {rel(f)}')
        if (f.parent / 'rig').is_dir() and nombre == 'CARTA.md':
            fallos.append(f'un personaje entero dentro del repo: {rel(f.parent)}')
        if st.st_size in tamaños and st.st_size < 50_000_000:
            if huellas_pers is None:
                huellas_pers = {}
                for x in pers:
                    try:
                        huellas_pers.setdefault(sha256(x), x)
                    except OSError:
                        pass
            try:
                h = sha256(f)
            except OSError:
                h = None
            if h in huellas_pers:
                fallos.append(f'{rel(f)} es una copia de {huellas_pers[h]} (personaje de la cuenta): fuera del repo')
        if secretos and ext in TEXTO and st.st_size < 2_000_000:
            try:
                txt = f.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            for k, v in secretos.items():
                if v in txt:
                    fallos.append(f'el valor de {k} del env de la cuenta aparece en {rel(f)}: quítalo (y cámbialo)')
    if not (RAIZ / '.gitignore').exists():
        avisos.append('el repo no tiene .gitignore (personajes, voces, medios y env tienen que quedar fuera)')
    return fallos, avisos


def comprobar(c, modos, por_dia=None, repo=True):
    """(fallos, avisos) para estos modos (semana, videos, retomar, magnets, portadas, programar, guiones, diario)."""
    fallos, avisos = [], []
    modos = set(modos)
    por_dia = int(por_dia or c.por_dia)
    pesado = bool(modos & {'videos', 'retomar', 'semana'})
    ligero = modos <= {'diario'}

    # discos
    for clave in ('datos', 'finales', 'proyectos', 'guiones', 'manifiestos'):
        if not c.tiene_ruta(clave):
            continue
        vol = volumen_de(c.ruta(clave))
        if vol and not os.path.ismount(vol):
            (avisos if ligero else fallos).append(f'{vol} no está montado (rutas.{clave} vive ahí)')
    vol = volumen_de(c.ruta('datos'))
    if vol and os.path.ismount(vol):
        g = libre_gb(vol)
        if g is not None and g < LIBRE_DATOS_GB:
            (fallos if pesado else avisos).append(f'{vol} tiene {g:.0f} GB libres (hacen falta {LIBRE_DATOS_GB})')
    g = libre_gb(HOME)
    if g is not None and g < LIBRE_INTERNO_GB and not ligero:
        (fallos if pesado else avisos).append(f'el disco interno tiene {g:.0f} GB libres (hacen falta {LIBRE_INTERNO_GB}; '
                                              'cada proyecto ocupa unos 300 MB)')
    if not ligero:
        if plataforma.enchufado() is False:      # solo lee el estado de la batería (None: no se sabe o no hay batería)
            (fallos if pesado else avisos).append('el equipo no está enchufado (con batería se puede dormir a media tanda)')

    # plantilla, render y voces
    if pesado or 'portadas' in modos:
        from motor import video
        pl = video.plantilla(c)
        if pesado:
            fallos += [f'falta {x}' for x in pl['falta']]
        rc, out, err = sh(['npx', '--yes', pl['hf'], '--version'], timeout=180)
        if rc != 0:
            fallos.append(f'npx {pl["hf"]} no responde: {(err or out).strip()[-200:]}')
        if not os.path.exists(PY):
            fallos.append(f'no está {PY} (el motor necesita numpy y Pillow)')
        if 'portadas' in modos and not (RAIZ / 'miniaturas' / 'portada.py').exists():
            avisos.append('no está miniaturas/portada.py: los Reels salen sin portada (fotograma de 1,5 s)')
        if pesado:
            venvs = [Path(v) for v in c.venvs] + [pl['python_voz']]
            for p in c.personajes:
                try:
                    motor_voz = json.loads((Path(p['voz']) / 'config.json').read_text(encoding='utf-8')).get('motor')
                except (OSError, json.JSONDecodeError):
                    motor_voz = None
                if motor_voz in VENV_DE_MOTOR:
                    venvs.append(VENV_DE_MOTOR[motor_voz])
            for v in dict.fromkeys(venvs):
                if not v.exists():
                    fallos.append(f'no está {v} (voz)')
            if c.musica and not Path(c.musica).exists():
                fallos.append(f'no está la música de la cuenta: {c.musica}')
    if pesado or 'portadas' in modos:
        for p in c.personajes:
            r = Path(p['ruta'])
            if not r.is_dir():
                fallos.append(f'no está la carpeta del personaje {p["nombre"]}: {r}'); continue
            if not (r / 'CARTA.md').exists():
                avisos.append(f'el personaje {p["nombre"]} no tiene CARTA.md')
            if not any((r / 'rig').glob('*.js')) and not any(r.glob('*.svg')):
                fallos.append(f'el personaje {p["nombre"]} no tiene rig/*.js ni .svg ({r})')

    # claude y node
    if pesado or modos & {'magnets', 'guiones', 'textos'}:
        if not CLAUDE.exists():
            fallos.append(f'no está {CLAUDE}')
        else:
            rc, _, err = sh([str(CLAUDE), '--version'], timeout=60)
            if rc != 0:
                fallos.append(f'claude no arranca: {err.strip()[-200:]}')
        if not Path(NODE).exists():
            fallos.append(f'no está {NODE} (verificar-magnet.mjs)')

    # env y correo
    origen = c.env_origen or f'~/.config/fabrica/{c.nombre}.env'
    if modos & {'magnets', 'programar', 'semana'}:
        faltan = [k for k in _cuenta.ENV_PUBLICAR if not c.env.get(k)]
        if not c.env_origen:
            fallos.append(f'no hay env de la cuenta ({origen})')
        elif faltan:
            (fallos if modos & {'programar', 'semana'} else avisos).append(f'el env ({origen}) sin valor para {", ".join(faltan)}')
    # el env viejo puede traer el id de la cuenta de Zernio: si no es el de cuenta.yaml, algo está cruzado
    for k, v in (('ZERNIO_ACCOUNT_ID', c.zernio_account_id), ('ZERNIO_PROFILE_ID', c.zernio_profile_id)):
        if c.env.get(k) and v and c.env[k] != v:
            fallos.append(f'{k} del env ({origen}) no es el de cuenta.yaml: ¿env de otra cuenta?')
    if 'diario' in modos and not c.env.get('ZERNIO_API_KEY'):
        fallos.append(f'el env ({origen}) sin ZERNIO_API_KEY: no se puede leer lo publicado')
    if modos & {'semana', 'diario'} and not correo.como_se_manda(c):
        avisos.append('sin cómo mandar el correo (CORREO_PUENTE o CORREO_SMTP_HOST/USER/PASS en el env, o correo.puente '
                      'en cuenta.yaml): el resumen solo saldrá por pantalla y en el log')

    # stock de guiones
    if pesado:
        from motor import elegir
        try:
            s = elegir.stock()
        except OSError as x:
            s = []
            avisos.append(f'no he podido leer el stock: {x}')
        semanas = len(s) / (7 * por_dia)
        if not s:
            fallos.append(f'no quedan guiones en el stock ({c.ruta("guiones")} sin final, sin cuarentena y sin saltar)')
        elif semanas < c.stock_minimo_semanas:
            avisos.append(f'quedan {len(s)} guiones: {semanas:.1f} semanas a {por_dia} al día (la tanda pide guiones '
                          'nuevos: radar → escribir)')

    # el repo limpio
    if repo and not ligero:
        f2, a2 = revisar_repo(c)
        fallos += f2; avisos += a2
    avisos += [a for a in c.avisos if a not in avisos]
    return fallos, avisos


def main():
    ap = argparse.ArgumentParser(description='Preflight de la fábrica (no escribe nada)')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--modos', default='semana', help='semana, videos, magnets, portadas, programar, guiones, diario '
                                                       '(separados por comas)')
    ap.add_argument('--repo', action='store_true', help='solo que el repo esté limpio')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    if a.repo:
        fallos, avisos = revisar_repo(c)
    else:
        fallos, avisos = comprobar(c, [m.strip() for m in a.modos.split(',') if m.strip()])
    for f in fallos:
        print('FALLO:', f)
    for x in avisos:
        print('aviso:', x)
    print('OK' if not fallos else f'{len(fallos)} fallo(s)')
    sys.exit(1 if fallos else 0)


if __name__ == '__main__':
    main()
