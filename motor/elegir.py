#!/usr/bin/env python3
"""ELEGIR los guiones de la tanda (común a todas las cuentas; 4-nov-2026).

El stock son los guiones NN-slug.md de rutas.guiones de la cuenta con «**Palabra de COMENTA:**» que todavía no tienen:
  - final en rutas.finales (<NN>-*.mp4) ni manifiesto en rutas.manifiestos;
  - cuarentena (CUARENTENA.md o resultado "cuarentena" en <datos>/<fecha>/<NN>/);
  - una producción a medias (eso no se elige: se retoma con rutina --retomar NN);
  - y que no están en guiones.saltar de cuenta.yaml.
Entran los guiones de antes de la fábrica (p. ej. un primer lote escrito a mano, que no pasan el check nuevo de guiones/check.py: no
se les pasa) y los nuevos que el revisor aprobó. Fuera, por su línea de estado (el primer párrafo bajo el título): los
«pendiente de revisión» (guiones/escribir.py los deja así) y los «NO APROBADO por el revisor» (guiones/revisar.py).

Los grupos de tema salen de cuenta.grupos() (guiones.grupos_nota si se puede leer; si no, guiones.grupos): dos del
mismo grupo nunca van seguidos. elegir() coge en orden de número y se salta el que repetiría grupo con el anterior;
si no queda otro, coge el que haya (la producción no es el orden de publicación: el orden lo vuelve a mirar la rutina
al programar).

    python3 -m motor.elegir --cuenta ejemplo                 # el stock y las semanas que da
    python3 -m motor.elegir --cuenta ejemplo --n 7           # los 7 de la tanda
    python3 -m motor.elegir --cuenta ejemplo --n 7 --json
"""
import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402


def C():
    return _cuenta.actual()


def grupos():
    """{número: nombre del grupo} de la cuenta."""
    return C().grupos()


FUERA_DEL_STOCK = re.compile(r'pendiente de revisi[oó]n|no aprobado', re.I)


def estado_de(texto):
    """La línea de estado de un guion: el primer párrafo bajo el «# título» (antes de la primera «## »)."""
    lineas = texto.splitlines()
    i = next((k for k, l in enumerate(lineas) if l.startswith('# ')), None)
    if i is None:
        return ''
    for l in lineas[i + 1:]:
        if l.startswith('## '):
            return ''
        if l.strip():
            return l.strip()
    return ''


def revisado(texto):
    """¿Puede ser stock? No si está pendiente de revisión o el revisor no lo aprobó."""
    return not FUERA_DEL_STOCK.search(estado_de(texto))


def palabra_de(texto):
    m = re.search(r'\*\*Palabra de COMENTA:\*\*\s*([^\s(.,;]+)', texto)
    return m.group(1).strip('«»"*') if m else None


def ocupados():
    """{número: motivo} de lo que no se puede elegir: final, manifiesto, cuarentena o producción a medias."""
    c = C()
    finales, manifiestos, datos = c.ruta('finales'), c.ruta('manifiestos'), c.ruta('datos')
    fuera = {}
    for f in finales.glob('[0-9][0-9]-*.mp4') if finales.exists() else []:
        fuera[int(f.name[:2])] = 'final'
    for f in manifiestos.glob('[0-9][0-9]-*.json') if manifiestos.exists() else []:
        try:
            m = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        n = int(f.name[:2])
        fuera[n] = 'cuarentena' if m.get('estado') == 'cuarentena' else fuera.get(n, 'manifiesto')
    for e in sorted(datos.glob('20??-??-??/[0-9][0-9]/estado.json')) if datos.exists() else []:
        n = int(e.parent.name)
        if (e.parent / 'CUARENTENA.md').exists():
            fuera[n] = 'cuarentena'; continue
        try:
            est = json.loads(e.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        r = est.get('resultado')
        if r == 'cuarentena':
            fuera[n] = 'cuarentena'
        elif r != 'ok' and n not in fuera:
            fuera[n] = 'a medias'
    return fuera


def stock(con_saltados=False):
    """Los guiones elegibles, en orden de número: [{nn, n, slug, guion, palabra, grupo}]."""
    c = C()
    saltar = set(c.saltar)
    fuera = ocupados()
    G = grupos()
    out = []
    guiones = c.ruta('guiones')
    for g in sorted(guiones.glob('[0-9][0-9]-*.md')) if guiones.exists() else []:
        n = int(g.name[:2])
        if n in fuera or (n in saltar and not con_saltados):
            continue
        try:
            texto = g.read_text(encoding='utf-8')
        except OSError:
            continue
        palabra = palabra_de(texto)
        if not palabra or not revisado(texto):
            continue
        out.append({'nn': f'{n:02d}', 'n': n, 'slug': g.stem[3:], 'guion': str(g), 'palabra': palabra,
                    'grupo': G.get(n)})
    return out


def ordenar(items, previo=None, grupo=lambda x: x.get('grupo')):
    """Ordena para que dos del mismo grupo no vayan seguidos, respetando el orden que traen todo lo posible.
    `previo` es el grupo de lo último que va antes. Devuelve (orden, avisos)."""
    resto, out, avisos = list(items), [], []
    ultimo = previo
    while resto:
        i = next((k for k, x in enumerate(resto) if not grupo(x) or grupo(x) != ultimo), None)
        if i is None:
            i = 0
            avisos.append(f'{resto[0].get("nn") or resto[0].get("video")}: va seguido de otro de «{ultimo}» (no había otro)')
        x = resto.pop(i)
        out.append(x)
        ultimo = grupo(x)
    return out, avisos


def elegir(n, previo=None):
    """Los n guiones de la tanda (o los que haya), sin dos del mismo grupo seguidos. Devuelve (lista, avisos)."""
    disponibles = stock()
    if n <= 0:
        return [], []
    # primero, los que no repiten grupo con el anterior y como mucho 2 del mismo grupo por tanda, en orden de número;
    # luego, lo que quede
    tanda, ultimo, cuenta = [], previo, {}
    for x in disponibles:
        if len(tanda) == n:
            break
        if x['grupo'] and (x['grupo'] == ultimo or cuenta.get(x['grupo'], 0) >= 2):
            continue
        tanda.append(x); ultimo = x['grupo']
        if x['grupo']: cuenta[x['grupo']] = cuenta.get(x['grupo'], 0) + 1
    if len(tanda) < n:
        for x in disponibles:
            if len(tanda) == n:
                break
            if x not in tanda:
                tanda.append(x)
    return ordenar(tanda, previo)


def main():
    ap = argparse.ArgumentParser(description='Los guiones de la tanda')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--n', type=int, default=0, help='cuántos elegir (0: solo enseña el stock)')
    ap.add_argument('--previo', help='grupo del último vídeo programado')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    s = stock()
    por_dia = c.por_dia
    tanda, avisos = elegir(a.n, a.previo) if a.n else ([], [])
    if a.json:
        print(json.dumps({'stock': len(s), 'semanas': round(len(s) / (7 * por_dia), 1), 'tanda': tanda,
                          'avisos': avisos}, ensure_ascii=False, indent=1))
        return
    print(f'Stock: {len(s)} guiones ({len(s) / (7 * por_dia):.1f} semanas a {por_dia} al día). '
          f'Saltados por la cuenta: {", ".join(str(x) for x in c.saltar) or "ninguno"}')
    for x in s:
        print(f'  {x["nn"]}  {x["palabra"]:<10} {x["grupo"] or "-":<36} {x["slug"]}')
    if a.n:
        print(f'\nTanda de {a.n}:')
        for x in tanda:
            print(f'  {x["nn"]}  {x["palabra"]:<10} {x["grupo"] or "-"}')
        for v in avisos:
            print('  aviso:', v)


if __name__ == '__main__':
    sys.exit(main())
