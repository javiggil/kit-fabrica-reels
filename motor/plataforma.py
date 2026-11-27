#!/usr/bin/env python3
"""LO QUE CAMBIA DE UN SISTEMA A OTRO (macOS, Windows 10/11 y, de propina, Linux), en un solo sitio.

El resto del motor no pregunta por el sistema: usa esto.
- python(): el Python del motor (FABRICA_PYTHON, el 3.11 de python.org en Mac si está, o el que ejecuta esto).
- con_path(env): el PATH con ~/.local/bin y las rutas de Homebrew delante, solo si existen, unidas con os.pathsep
  (y PYTHONUTF8=1, para que los Python hijos lean UTF-8 también en Windows).
- binario(nombre): la ruta de un ejecutable del PATH (en Windows resuelve npx.cmd, npm.cmd…), o el nombre tal cual.
- orden(lista): la misma lista con el primer elemento resuelto por binario(); sin shell en ningún sistema.
- chrome(): el ejecutable de Chrome (FABRICA_CHROME, o el sitio habitual de cada sistema).
- fuente_negrita(): una fuente TrueType en negrita del sistema, para los textos de las hojas de revisión.
- despierto(): context manager que impide que el equipo se duerma mientras dura (caffeinate en Mac,
  SetThreadExecutionState en Windows; en otros sistemas no hace nada).
- enchufado(): True / False / None (no se sabe) según si el equipo va con el cargador.
- pid_vivo(pid): si existe ese proceso, en cualquier sistema.
- temporal(): la carpeta temporal del sistema (los candados compartidos entre cuentas van ahí).
- separar(): los kwargs de subprocess.Popen para lanzar un proceso que sobreviva al que lo lanza.
"""
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ES_WIN = sys.platform == 'win32'
ES_MAC = sys.platform == 'darwin'
HOME = Path.home()
PY_MAC = '/Library/Frameworks/Python.framework/Versions/3.11/bin/python3'


def python():
    p = os.environ.get('FABRICA_PYTHON')
    if p and os.path.exists(p):
        return p
    if ES_MAC and os.path.exists(PY_MAC):
        return PY_MAC
    return sys.executable


def rutas_extra():
    """Carpetas de binarios que se ponen delante del PATH, solo las que existen en este equipo."""
    cand = [HOME / '.local' / 'bin']
    if not ES_WIN:
        cand += [Path('/opt/homebrew/bin'), Path('/usr/local/bin')]
    else:
        cand += [Path(os.environ.get('APPDATA', '')) / 'npm'] if os.environ.get('APPDATA') else []
    return [str(c) for c in cand if c.is_dir()]


def con_path(env=None):
    """Una copia de env (o de os.environ) con rutas_extra() delante del PATH."""
    e = dict(os.environ if env is None else env)
    clave = next((k for k in e if k.upper() == 'PATH'), 'PATH')
    actual = e.get(clave) or os.defpath
    trozos = [r for r in rutas_extra() if r not in actual.split(os.pathsep)]
    e[clave] = os.pathsep.join(trozos + [actual])
    # los hijos de Python leen y escriben UTF-8 aunque Windows esté en cp1252 (los guiones y prompts llevan tildes)
    e.setdefault('PYTHONUTF8', '1')
    return e


def binario(nombre, env=None):
    """La ruta completa de un ejecutable (con el PATH de con_path); si no se encuentra, el nombre tal cual."""
    return shutil.which(nombre, path=con_path(env).get('PATH') or con_path(env).get('Path')) or nombre


def orden(cmd, env=None):
    """La orden con su programa resuelto: en Windows, subprocess no encuentra solo npx.cmd ni npm.cmd."""
    cmd = [str(x) for x in cmd]
    if cmd and not os.path.isabs(cmd[0]):
        cmd[0] = binario(cmd[0], env)
    return cmd


def chrome():
    if os.environ.get('FABRICA_CHROME'):
        return os.environ['FABRICA_CHROME']
    if ES_MAC:
        return '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    if ES_WIN:
        for base in (os.environ.get('PROGRAMFILES'), os.environ.get('PROGRAMFILES(X86)'), os.environ.get('LOCALAPPDATA')):
            if base:
                p = Path(base) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe'
                if p.exists():
                    return str(p)
        return 'chrome.exe'
    return shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium') or 'google-chrome'


FUENTES_NEGRITA = {
    'darwin': ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/System/Library/Fonts/Helvetica.ttc'],
    'win32': [os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts', f) for f in ('arialbd.ttf', 'segoeuib.ttf')],
    'linux': ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
              '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'],
}


def fuentes_negrita(plataforma=None):
    return FUENTES_NEGRITA.get(plataforma or sys.platform, FUENTES_NEGRITA['linux'])


def fuente_negrita(plataforma=None):
    """La primera fuente en negrita que existe; None si no hay ninguna (Pillow usará la suya)."""
    return next((f for f in fuentes_negrita(plataforma) if os.path.exists(f)), None)


@contextlib.contextmanager
def despierto(activo=True):
    """Que el equipo no se duerma mientras dura el bloque."""
    proc, win = None, False
    if activo:
        try:
            if ES_MAC and shutil.which('caffeinate'):
                # -i: sin reposo por inactividad; -s: tampoco con la tapa (solo con el cargador); -w: se va con este proceso
                proc = subprocess.Popen(['caffeinate', '-i', '-s', '-w', str(os.getpid())], stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif ES_WIN:
                import ctypes
                ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
                win = True
        except Exception:  # noqa: BLE001 · no poder impedir el reposo no para la fábrica
            pass
    try:
        yield
    finally:
        if proc:
            proc.terminate()
        if win:
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            except Exception:  # noqa: BLE001
                pass


def enchufado():
    """True si va con el cargador, False si va con batería, None si no se sabe (o es un sobremesa sin batería)."""
    try:
        if ES_MAC:
            p = subprocess.run(['pmset', '-g', 'batt'], capture_output=True, text=True, timeout=20)
            return None if p.returncode else ('AC Power' in p.stdout)
        if ES_WIN:
            import ctypes

            class SPS(ctypes.Structure):
                _fields_ = [('ACLineStatus', ctypes.c_byte), ('BatteryFlag', ctypes.c_byte),
                            ('BatteryLifePercent', ctypes.c_byte), ('SystemStatusFlag', ctypes.c_byte),
                            ('BatteryLifeTime', ctypes.c_ulong), ('BatteryFullLifeTime', ctypes.c_ulong)]
            s = SPS()
            if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
                return None
            return {0: False, 1: True}.get(s.ACLineStatus & 0xFF)
        f = Path('/sys/class/power_supply/AC/online')
        return f.read_text().strip() == '1' if f.exists() else None
    except Exception:  # noqa: BLE001
        return None


def pid_vivo(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if ES_WIN:
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION, STILL_ACTIVE = 0x1000, 259
        h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return False
        try:
            codigo = ctypes.c_ulong()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))
            return bool(ok) and codigo.value == STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def linea_de_orden(pid):
    """La línea de orden de un proceso, o None si no se puede saber (en Windows no se mira: hace falta WMI)."""
    if ES_WIN:
        return None
    try:
        p = subprocess.run(['ps', '-p', str(int(pid)), '-o', 'command='], capture_output=True, text=True, timeout=10)
        return p.stdout
    except Exception:  # noqa: BLE001
        return None


def temporal():
    return Path(tempfile.gettempdir())


def separar():
    """kwargs de Popen para que el hijo siga vivo aunque se cierre quien lo lanzó."""
    if ES_WIN:
        return {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, 'DETACHED_PROCESS', 0x8)}
    return {'start_new_session': True}


def dispositivo_torch(torch):
    """'mps' en Mac con Apple Silicon, 'cuda' con una NVIDIA, si no 'cpu' (avisa: la voz en CPU va muy lenta)."""
    if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available():
        return 'mps'
    if torch.cuda.is_available():
        return 'cuda'
    print('AVISO: sin GPU (ni MPS ni CUDA): la voz va en CPU y será muy lenta', file=sys.stderr, flush=True)
    return 'cpu'


# ── La voz de prueba del sistema (sin GPU ni dependencias) ──────────────────────────────────────────────────────
# En Mac, `say`; en Windows, System.Speech por PowerShell (viene con Windows); en Linux, espeak-ng si está.
# Solo sirve para montar el vídeo mientras llega la voz buena: nunca se publica.
VOCES_MAC = {'es-ES': 'Monica', 'es-MX': 'Paulina', 'es-AR': 'Paulina', 'es-CO': 'Paulina', 'en-US': 'Samantha',
             'en-GB': 'Daniel', 'pt-BR': 'Luciana', 'pt-PT': 'Joana'}


def voz_defecto(idioma='es-ES', plataforma=None):
    """El nombre de la voz de prueba por defecto (en Windows, None: la elige por idioma)."""
    plataforma = plataforma or sys.platform
    if plataforma == 'darwin':
        return VOCES_MAC.get(idioma, 'Monica')
    return None


def orden_voz_sistema(texto_archivo, salida, voz=None, velocidad=1.0, idioma='es-ES', plataforma=None):
    """La orden (lista) que lee el texto de `texto_archivo` y deja el audio en `salida` (.aiff en Mac; .wav en el resto)."""
    plataforma = plataforma or sys.platform
    if plataforma == 'darwin':
        return ['say', '-v', voz or voz_defecto(idioma, plataforma), '-r', str(int(175 * velocidad)), '-f',
                str(texto_archivo), '-o', str(salida)]
    if plataforma == 'win32':
        # Rate de System.Speech: -10..10 (0 normal). La voz: la pedida, o la primera instalada del idioma de la cuenta.
        rate = max(-10, min(10, round((velocidad - 1.0) * 10)))
        def q(s):
            return "'" + str(s).replace("'", "''") + "'"
        ps = ('Add-Type -AssemblyName System.Speech; '
              '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
              + (f'$s.SelectVoice({q(voz)}); ' if voz else
                 f'$v = $s.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -eq {q(idioma)} }} | '
                 'Select-Object -First 1; if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; ')
              + f'$s.Rate = {rate}; $s.SetOutputToWaveFile({q(salida)}); '
              f'$s.Speak([IO.File]::ReadAllText({q(texto_archivo)}, [Text.Encoding]::UTF8)); $s.Dispose()')
        return ['powershell', '-NoProfile', '-NonInteractive', '-Command', ps]
    return ['espeak-ng', '-v', (idioma or 'es').split('-')[0], '-s', str(int(160 * velocidad)), '-f', str(texto_archivo),
            '-w', str(salida)]


def extension_voz_sistema(plataforma=None):
    return '.aiff' if (plataforma or sys.platform) == 'darwin' else '.wav'


def venv_python(nombre, plataforma=None):
    """El Python de ~/venvs/<nombre> (bin/python en Mac y Linux; Scripts\\python.exe en Windows)."""
    if (plataforma or sys.platform) == 'win32':
        return HOME / 'venvs' / nombre / 'Scripts' / 'python.exe'
    return HOME / 'venvs' / nombre / 'bin' / 'python'
