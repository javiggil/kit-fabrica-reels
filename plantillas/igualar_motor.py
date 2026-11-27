#!/usr/bin/env python3
"""solo/motor y dupla/motor son el MISMO motor (la plantilla solo lo usa con un personaje y su config.base.json propio).
Se cambia en dupla/motor y se copia a solo/motor con esto (como rsync --delete, sin __pycache__). Igual en Mac y Windows.

    python plantillas/igualar_motor.py [--dry-run]
"""
import filecmp
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ORIGEN, DESTINO = AQUI / 'dupla' / 'motor', AQUI / 'solo' / 'motor'
IGNORAR = {'__pycache__', '.DS_Store'}


def archivos(base):
    return {p.relative_to(base) for p in base.rglob('*') if p.is_file() and not (IGNORAR & set(p.parts))}


def main():
    seco = '--dry-run' in sys.argv[1:]
    a, b = archivos(ORIGEN), archivos(DESTINO)
    cambios = []
    for r in sorted(a):
        if r not in b:
            cambios.append(('+', r))
        elif not filecmp.cmp(ORIGEN / r, DESTINO / r, shallow=False):
            cambios.append(('~', r))
    cambios += [('-', r) for r in sorted(b - a)]
    for signo, r in cambios:
        print(f'{signo} {r.as_posix()}')
        if seco:
            continue
        if signo == '-':
            (DESTINO / r).unlink()
        else:
            (DESTINO / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ORIGEN / r, DESTINO / r)
    if not seco:
        print('solo/motor = dupla/motor')


if __name__ == '__main__':
    main()
