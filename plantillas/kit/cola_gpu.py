#!/usr/bin/env python3
"""Ejecuta un comando con la GPU en exclusiva (las voces F5/Chatterbox no pueden ir a la vez).

    python kit/cola_gpu.py [--log voz-log.txt] [--hecha voz-hecha] -- <comando…>

Cola con turno (3-nov-2026). Antes el turno era «el primero que lo pille» y, con seis vídeos a la vez, una voz entera
esperó más de tres horas mientras los demás se colaban a repetir frases. Ahora:
  1. Cada espera saca un número en la cola (FABRICA_GPU_COLA) y entra cuando es el primero de la fila.
  2. Los RETOQUES (el comando lleva --solo) van delante de las voces enteras: son unos minutos y desbloquean un vídeo
     que ya está casi listo. Entre los de la misma clase, por orden de llegada.
  3. Números de procesos que ya no existen se tiran solos; el candado huérfano (más de 2 h) también.
GPU_PRIORIDAD=0 (delante) o 1 (normal) fuerza la clase a mano.
La cola es UNA por equipo (la GPU es una), la compartan las cuentas que la compartan: por defecto en la carpeta temporal
del sistema (FABRICA_GPU_LOCK y FABRICA_GPU_COLA para otra).
--log: la salida del comando va a ese archivo. --hecha: al acabar, escribe ahí el código de salida (lo espera video.py).
PYTORCH_ENABLE_MPS_FALLBACK=1 va siempre en el entorno del comando (en Mac, lo que MPS no sabe hacer lo hace la CPU).
"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_comun import candado_viejo, orden, pid_vivo, temporal  # noqa: E402


def partir(argv):
    log = hecha = None
    while argv and argv[0] != '--':
        if argv[0] == '--log' and len(argv) > 1:
            log, argv = argv[1], argv[2:]
        elif argv[0] == '--hecha' and len(argv) > 1:
            hecha, argv = argv[1], argv[2:]
        else:
            break
    if argv and argv[0] == '--':
        argv = argv[1:]
    return log, hecha, argv


def esperar_turno(cmd):
    L = Path(os.environ.get('FABRICA_GPU_LOCK') or temporal() / 'fabrica-gpu.lock')
    C = Path(os.environ.get('FABRICA_GPU_COLA') or temporal() / 'fabrica-gpu.cola')
    C.mkdir(parents=True, exist_ok=True)
    clase = os.environ.get('GPU_PRIORIDAD') or ('0' if '--solo' in cmd else '1')
    T = C / f'{clase}-{int(time.time())}-{os.getpid()}'
    T.touch()
    try:
        while True:
            for t in list(C.iterdir()):
                if not pid_vivo(t.name.rsplit('-', 1)[-1]):
                    t.unlink(missing_ok=True)
            if candado_viejo(L, 7200):
                try:
                    L.rmdir()
                except OSError:
                    pass
            fila = sorted(C.iterdir(), key=lambda p: tuple(int(x) if x.isdigit() else 0 for x in p.name.split('-')[:2]))
            if fila and fila[0] == T:
                try:
                    L.mkdir()
                    return L
                except FileExistsError:
                    pass
            time.sleep(5)
    finally:
        T.unlink(missing_ok=True)


def main():
    log, hecha, cmd = partir(sys.argv[1:])
    if not cmd:
        sys.exit(__doc__)
    L = esperar_turno(cmd)
    rc = 1
    try:
        env = {**os.environ, 'PYTORCH_ENABLE_MPS_FALLBACK': '1'}
        if log:
            with open(log, 'w', encoding='utf-8', errors='replace') as fo:
                rc = subprocess.run(orden(cmd), stdout=fo, stderr=subprocess.STDOUT, env=env).returncode
        else:
            rc = subprocess.run(orden(cmd), env=env).returncode
    finally:
        try:
            L.rmdir()
        except OSError:
            pass
        if hecha:
            Path(hecha).write_text(str(rc))
    sys.exit(rc)


if __name__ == '__main__':
    main()
