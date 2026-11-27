"""Lo común de los scripts del kit (cola de GPU, huecos de render, exportar, guías), igual en macOS, Windows y Linux.
Sin dependencias: se importa desde el propio kit (python <kit>/cola_gpu.py …)."""
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ES_WIN = sys.platform == 'win32'


def temporal():
    return Path(tempfile.gettempdir())


def orden(cmd):
    """La orden con su programa resuelto en el PATH (en Windows, npx es npx.cmd y subprocess no lo encuentra solo)."""
    cmd = [str(x) for x in cmd]
    if cmd and not os.path.isabs(cmd[0]):
        cmd[0] = shutil.which(cmd[0]) or cmd[0]
    return cmd


def pid_vivo(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if ES_WIN:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        try:
            codigo = ctypes.c_ulong()
            return bool(ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def candado_viejo(ruta, segundos):
    """True si el candado (una carpeta) existe y tiene más de `segundos`: es de un proceso que murió sin quitarlo."""
    try:
        return time.time() - Path(ruta).stat().st_mtime > segundos
    except OSError:
        return False
