#!/usr/bin/env python3
"""Ejecuta un render con uno de N huecos (por defecto 2 renders a la vez en todo el equipo).

    python kit/con_render.py <comando…>

RENDER_HUECOS cambia el número de huecos. Los candados son carpetas en la carpeta temporal del sistema
(FABRICA_RENDER_LOCK para otro prefijo); uno de más de 90 min es de un render que murió y se tira.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_comun import candado_viejo, orden, temporal  # noqa: E402


def main():
    cmd = sys.argv[1:]
    if cmd and cmd[0] == '--':
        cmd = cmd[1:]
    if not cmd:
        sys.exit(__doc__)
    n = int(os.environ.get('RENDER_HUECOS') or 2)
    prefijo = os.environ.get('FABRICA_RENDER_LOCK') or str(temporal() / 'fabrica-render')
    while True:
        for i in range(1, n + 1):
            L = Path(f'{prefijo}-{i}.lock')
            if candado_viejo(L, 5400):
                try:
                    L.rmdir()
                except OSError:
                    pass
            try:
                L.mkdir()
            except FileExistsError:
                continue
            try:
                sys.exit(subprocess.run(orden(cmd)).returncode)
            finally:
                try:
                    L.rmdir()
                except OSError:
                    pass
        time.sleep(20)


if __name__ == '__main__':
    main()
