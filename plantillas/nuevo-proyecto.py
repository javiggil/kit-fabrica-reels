#!/usr/bin/env python3
"""NUEVO PROYECTO DE REEL: copia plantillas/<p>/ al destino y lo prepara para la cuenta (motor/proyecto.py).

    python3 plantillas/nuevo-proyecto.py --cuenta <nombre | cuenta.yaml> --destino <rutas.proyectos>/NNN-slug \\
        [--plantilla solo|dupla] [--guion guion.md] [--forzar] [--dry-run]

Sin --plantilla, la de la cuenta (estilo.plantilla) o la que toca por el número de personajes (1 → solo, 2 → dupla).
Si el destino ya existe y no está vacío, se para; con --forzar actualiza el motor (copia encima) sin borrar voz/, guion/ ni
escenas dibujadas en el proyecto. Después se sigue igual que con plantilla-dupla: motor/voz.py y motor/hacer-reel.py.
Todo lo detalla plantillas/INTERFAZ.md."""
import argparse
import os
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(REPO, 'personajes'))
import fabrica_personajes as FP  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cuenta', required=False)
    ap.add_argument('--destino', required=True)
    ap.add_argument('--plantilla', choices=['solo', 'dupla'])
    ap.add_argument('--guion')
    ap.add_argument('--forzar', action='store_true', help='el destino ya existe: copia la plantilla encima (no borra nada del proyecto)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    try:
        C = FP.carga_cuenta(a.cuenta, REPO)
    except FP.ErrorCuenta as e:
        sys.exit(str(e))
    p = a.plantilla or (C.get('estilo') or {}).get('plantilla') or ('dupla' if len(C['personajes']['lista']) == 2 else 'solo')
    src = os.path.join(AQUI, p)
    dst = os.path.abspath(os.path.expanduser(a.destino))
    if os.path.commonpath([dst, REPO]) == REPO:
        sys.exit('El proyecto no puede ir dentro del repo (%s): va en rutas.proyectos de la cuenta.' % dst)
    if os.path.isdir(dst) and os.listdir(dst) and not a.forzar:
        sys.exit('%s ya existe y no está vacío (usa --forzar para actualizar el motor encima).' % dst)
    print('%splantilla %s → %s' % ('[dry-run] ' if a.dry_run else '', p, dst))
    if not a.dry_run:
        def ignora(carpeta, nombres):
            # con --forzar no se pisa lo propio del proyecto: las escenas que ya tiene (dibujadas aquí) y su catálogo
            fuera = {'__pycache__', '.DS_Store'}
            rel = os.path.relpath(carpeta, src)
            if rel == os.path.join('motor', 'escenas'):
                fuera |= {n for n in nombres if os.path.exists(os.path.join(dst, rel, n))}
            return fuera
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignora)
    cmd = [sys.executable, os.path.join(dst if not a.dry_run else src, 'motor', 'proyecto.py'), '--cuenta', C['_ruta'], '--repo', REPO]
    if a.guion:
        cmd += ['--guion', a.guion]
    if a.dry_run:
        cmd.append('--dry-run')
    sys.exit(subprocess.run(cmd).returncode)


if __name__ == '__main__':
    main()
