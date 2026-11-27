#!/usr/bin/env python3
"""Pone los guiones al día con dos reglas del 19-nov-2026, sin tocar nada más:
  1. los primeros 10 s, solo el que explica («nos cargamos todo el enganche»);
  2. cada pique, una frase de cada uno y listo («cuando se insultan, solo una cada uno»).

    python3 guiones/primeros10.py --cuenta ejemplo 23 25 26        (por número; o rutas a los .md)
    python3 guiones/primeros10.py --cuenta ejemplo --stock          (los del stock que no cumplen)
    python3 guiones/primeros10.py --cuenta ejemplo 23 --dry-run

Para cada guion que no cumple (guiones/check.py: «entra con solo» o «tercera réplica»): copia el de antes a
<rutas.guiones>/../antes-de-primeros-10s/, lanza un `claude -p` (sonnet, prompts/PROMPT-primeros10.md) que edita solo la
entrada y los piques, y vuelve a pasar el check. Si sigue sin cumplir, otro intento con los errores nuevos; si tampoco,
el guion vuelve a como estaba y se dice. Los demás errores del check (de guiones de antes) no son de aquí.
"""
import argparse
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from guiones import comun  # noqa: E402
from guiones.check import PALABRAS_SOLO_EXPLICA, revisar_archivo  # noqa: E402
from guiones.comun import CHECK, PROMPTS, archivos_guion, argumentos_cuenta, cargar_cuenta, log, rellenar  # noqa: E402

MARCAS = ('entra con solo', 'tercera réplica')
HERRAMIENTAS = ['Read', 'Edit', 'Write', 'Bash(python3:*)']


def suyos(r):
    return [e for e in r['errores'] if any(m in e for m in MARCAS)]


def arreglar(archivo, cuenta, modelo='sonnet', dry=False):
    archivo = Path(archivo)
    r = revisar_archivo(archivo, cuenta)
    malos = suyos(r)
    if not malos:
        return {'archivo': archivo.name, 'ok': True, 'cambiado': False}
    explica, otro = cuenta.reparto(r['dinamica'])
    if not otro:
        return {'archivo': archivo.name, 'ok': True, 'cambiado': False}
    antes = archivo.parent.parent / 'antes-de-primeros-10s' / archivo.name
    if not dry:
        antes.parent.mkdir(parents=True, exist_ok=True)
        if not antes.exists():
            shutil.copy2(archivo, antes)
    trazas = Path(cuenta.datos) / 'primeros10' / f'{date.today()}'
    for intento in (1, 2):
        salida = trazas / f'{archivo.stem}-{intento}.json'
        prompt = rellenar((PROMPTS / 'PROMPT-primeros10.md').read_text(encoding='utf-8'), {
            'ARCHIVO': archivo, 'MARCA': cuenta.marca, 'EXPLICA': explica['nombre'], 'EXPLICA_ET': explica['etiqueta'],
            'CONTRAPUNTO': otro['nombre'], 'CONTRAPUNTO_ET': otro['etiqueta'], 'MIN_PALABRAS': PALABRAS_SOLO_EXPLICA,
            'INSULTOS': ', '.join(f'«{x}»' for x in cuenta.insultos) or '(los de las cartas)',
            'ERRORES': '\n'.join(f'- {e}' for e in malos),
            'CHECK': f'python3 {CHECK} --cuenta {cuenta.nombre} {archivo}', 'SALIDA': salida})
        res = comun.lanzar(prompt, f'primeros10-{archivo.stem[:18]}-{intento}', trazas, cwd=archivo.parent, salida=salida,
                           modelo=modelo, herramientas=HERRAMIENTAS, add_dirs=[trazas], timeout=1800, dry_run=dry)
        if dry:
            return {'archivo': archivo.name, 'ok': None, 'dry_run': True, 'errores': malos}
        r2 = revisar_archivo(archivo, cuenta)
        malos = suyos(r2)
        if not malos:
            datos = res.datos if isinstance(res.datos, dict) else {}
            return {'archivo': archivo.name, 'ok': True, 'cambiado': True, 'cambios': datos.get('cambios'), 'antes': str(antes)}
    shutil.copy2(antes, archivo)                    # no ha quedado bien: vuelve a como estaba
    return {'archivo': archivo.name, 'ok': False, 'errores': malos, 'antes': str(antes)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos_cuenta(ap)
    ap.add_argument('guiones', nargs='*', help='números (23) o rutas a los .md')
    ap.add_argument('--stock', action='store_true', help='los guiones del stock (motor/elegir.py) que no cumplen')
    ap.add_argument('--modelo', default='sonnet')
    ap.add_argument('--a-la-vez', type=int, default=3)
    a = ap.parse_args()
    cuenta = cargar_cuenta(a.cuenta, a.yaml)
    todos = archivos_guion(cuenta.guiones, recursivo=False)
    archivos = []
    for g in a.guiones:
        p = Path(g).expanduser()
        if p.exists():
            archivos.append(p)
        else:
            archivos += [f for f in todos if f.name.startswith(f'{int(g):02d}-')]
    if a.stock:
        from motor import elegir
        archivos += [Path(x['guion']) for x in elegir.stock()]
    if not archivos:
        sys.exit('No hay guiones que mirar')
    with ThreadPoolExecutor(max_workers=max(1, a.a_la_vez)) as ex:
        res = list(ex.map(lambda f: arreglar(f, cuenta, a.modelo, a.dry_run), dict.fromkeys(archivos)))
    for r in res:
        log(('OK   ' if r.get('ok') else 'MAL  ' if r.get('ok') is False else '…    ') + r['archivo']
            + (' · sin cambios (ya cumplía)' if r.get('ok') and not r.get('cambiado') else '')
            + ('' if r.get('ok') is not False else ' · ' + ' | '.join(r['errores'])[:300]))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    sys.exit(0 if all(r.get('ok') is not False for r in res) else 1)


if __name__ == '__main__':
    main()
