#!/usr/bin/env python3
"""VALIDAR UN PERSONAJE contra personajes/CONTRATO.md.

    python3 personajes/validar.py <carpeta del personaje> [--id x] [--json] [--dry-run]

Comprueba, sin tocar nada:
  1. la carpeta: CARTA.md con contenido, rig/ con sus .js, voz/config.json (motor y referencia);
  2. rig/rig.json (si no está, avisa y deduce los archivos como hace la fábrica);
  3. el rig de verdad, cargado en Node con un DOM de mentira (personajes/sonda.js): que deja un objeto con montar(),
     que pinta en modo solo y en los dos huecos de la dupla, que es determinista, y que cada cara con nombre, cada
     gesto y cada boca del contrato cambian el dibujo;
  4. pix.js (opcional) y lo que no debe estar: nada del personaje dentro del repo de la fábrica.
Sale con 0 si cumple (puede haber avisos), con 1 si no. --dry-run es igual (no escribe nada nunca)."""
import argparse
import json
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import fabrica_personajes as FP  # noqa: E402

DUPLA_JS = os.path.join(FP.REPO, 'plantillas', 'dupla', 'motor', 'dupla.js')


def sonda(archivos, global_=None):
    r = subprocess.run(['node', os.path.join(AQUI, 'sonda.js'), json.dumps({'archivos': archivos, 'dupla': DUPLA_JS, 'global': global_})],
                       capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {'errores': ['la sonda no ha podido cargar el rig: ' + (r.stderr.strip()[-600:] or 'sin salida')]}


def valida(carpeta, pid=None):
    carpeta = os.path.abspath(os.path.expanduser(carpeta))
    errores, avisos, ok = [], [], []
    if not os.path.isdir(carpeta):
        return {'carpeta': carpeta, 'ok': False, 'errores': ['no existe la carpeta'], 'avisos': [], 'bien': []}
    if os.path.commonpath([carpeta, FP.REPO]) == FP.REPO:
        errores.append('la carpeta está dentro del repo de la fábrica: los personajes viven fuera (y nunca van a git)')
    # 1. CARTA.md
    carta = os.path.join(carpeta, 'CARTA.md')
    if not os.path.isfile(carta):
        errores.append('falta CARTA.md (quién es, cómo habla, papel, rasgos: la lee la receta del guion)')
    else:
        txt = open(carta, encoding='utf-8').read()
        if len(txt.strip()) < 200:
            errores.append('CARTA.md casi vacía (%d letras)' % len(txt.strip()))
        else:
            ok.append('CARTA.md (%d letras)' % len(txt.strip()))
            faltan = [s for s in ('habla', 'papel') if s not in txt.lower()]
            if faltan:
                avisos.append('CARTA.md no dice nada de: %s (la receta del guion lo usa)' % ', '.join(faltan))
    # 2 y 3. el personaje tal como lo cargaría la fábrica
    entrada = {'id': pid or os.path.basename(carpeta).split('-')[-1], 'carpeta': os.path.basename(carpeta)}
    try:
        pj = FP.carga_personaje(entrada, os.path.dirname(carpeta), 'B')
    except FP.ErrorCuenta as e:
        return {'carpeta': carpeta, 'ok': False, 'errores': errores + [str(e)], 'avisos': avisos, 'bien': ok}
    errores += pj['errores']
    avisos += pj['avisos']
    if not os.path.exists(os.path.join(carpeta, 'voz', 'config.json')):
        errores.append('falta voz/config.json ({"motor": "f5|chatterbox|kokoro|say", ...}; ver CONTRATO.md)')
    else:
        ok.append('voz/config.json (motor %s)' % pj['voz'].get('motor', 'chatterbox'))
    rig = pj['rig']
    if rig['archivos_abs'] and all(os.path.isfile(a) for a in rig['archivos_abs']):
        ok.append('rig: %s' % ', '.join(rig['archivos']))
        s = sonda(rig['archivos_abs'], rig.get('global'))
        errores += ['rig: ' + e for e in s.get('errores', [])]
        avisos += ['rig: ' + a for a in s.get('avisos', [])]
        if s.get('global_montar'):
            ok.append('rig: window.%s.montar()' % s['global_montar'])
            if s['global_montar'] in ('Rig', 'Cara', 'Personaje'):
                avisos.append('rig: el global «%s» es genérico; si el otro personaje de la dupla usa el mismo nombre, chocan (mejor Rig<Nombre>)' % s['global_montar'])
        genericos = [g for g in s.get('globales', []) if g in ('Cara', 'Dupla', 'PIX', 'PIXART', 'gsap')]
        if genericos:
            errores.append('rig: pisa globales del motor o genéricos: %s' % ', '.join(genericos))
        for grupo, nombres in (('caras', FP.CARAS), ('gestos', FP.GESTOS), ('bocas', FP.BOCAS)):
            res = s.get(grupo) or {}
            if res:
                faltan = [n for n in nombres if not res.get(n)]
                if faltan:
                    errores.append('rig: %s que no cambian el dibujo (no existen): %s' % (grupo, ', '.join(faltan)))
                else:
                    ok.append('rig: %s %d %s del contrato' % ('los' if grupo == 'gestos' else 'las', len(nombres), grupo))
        if s.get('determinista') is False:
            errores.append('rig: no es determinista (el mismo t da otro dibujo): nada de Math.random ni Date.now')
        if s.get('dibujo_vacio'):
            errores.append('rig: el dibujo sale vacío')
    # 4. pix.js y lo que no tiene que haber
    if rig.get('pix_abs'):
        ok.append('pix: %s' % os.path.basename(rig['pix_abs']))
    else:
        avisos.append('sin rig/pix.js: en las escenas y la barra de tareas sale un muñeco pixel genérico')
    if not os.path.exists(os.path.join(carpeta, 'rig', 'rig.json')):
        avisos.append('propuesta: crea rig/rig.json (ver CONTRATO.md); hasta entonces la cuenta puede llevar «rig:» en línea')
    return {'carpeta': carpeta, 'id': pj['id'], 'nombre': pj['nombre'], 'ok': not errores, 'errores': errores, 'avisos': avisos, 'bien': ok}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('carpeta')
    ap.add_argument('--id', help='id del personaje en la cuenta (por defecto, lo último del nombre de la carpeta)')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--dry-run', action='store_true', help='igual que sin él: validar.py nunca escribe nada')
    a = ap.parse_args()
    r = valida(a.carpeta, a.id)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print('%s · %s' % (r['carpeta'], 'CUMPLE el contrato' if r['ok'] else 'NO CUMPLE el contrato'))
        for x in r['bien']:
            print('  ok     ' + x)
        for x in r['avisos']:
            print('  aviso  ' + x)
        for x in r['errores']:
            print('  ERROR  ' + x)
    sys.exit(0 if r['ok'] else 1)


if __name__ == '__main__':
    main()
