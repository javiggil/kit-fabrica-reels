#!/usr/bin/env python3
"""PREPARAR EL PROYECTO PARA UNA CUENTA: personajes, fondo, kit y config.json desde cuenta.yaml.

    python3 motor/proyecto.py --cuenta <nombre | ruta de cuenta.yaml> [--repo <fabrica-reels>] [--guion guion.md] [--dry-run]

Se ejecuta desde la carpeta del proyecto (una copia de plantillas/<p>/), una vez, antes de motor/voz.py y motor/hacer-reel.py.
Repetirlo es seguro: vuelve a copiar y a escribir lo mismo (y se queda con la cuenta y el repo en fabrica.json).

  1. Lee la cuenta y sus personajes (personajes/fabrica_personajes.py, contrato en personajes/CONTRATO.md).
  2. Copia al proyecto SOLO los .js del rig de cada personaje (personajes/<id>/) y su pix.js; nunca dibujos, cartas ni voces:
     las referencias de voz se quedan en la carpeta del personaje y config.json apunta a ellas con ruta absoluta.
  3. Copia el fondo de la cuenta (plantillas/fondos/<estilo.fondo>/ → fondo/) y el kit (plantillas/kit/ → kit/).
  4. Escribe config.json: config.base.json de la plantilla + lo de la cuenta (huecos, voces, colores, música, aviso legal,
     idioma, textos de las escenas) y fabrica.json (de dónde salió).
  5. Comprueba con Node (personajes/sonda.js) que los dos personajes no pisan los mismos globales.
"""
import argparse
import datetime
import glob
import json
import os
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(AQUI)


def busca_repo(arg):
    """El repo de la fábrica: --repo, FABRICA_DIR, fabrica.json del proyecto o el repo donde vive esta plantilla."""
    cands = [arg, os.environ.get('FABRICA_DIR')]
    fj = os.path.join(P, 'fabrica.json')
    if os.path.exists(fj):
        cands.append(json.load(open(fj, encoding='utf-8')).get('repo'))
    cands.append(os.path.dirname(os.path.dirname(P)))       # plantillas/<p>/ dentro del propio repo
    for c in cands:
        if c and os.path.exists(os.path.join(os.path.expanduser(c), 'personajes', 'fabrica_personajes.py')):
            return os.path.abspath(os.path.expanduser(c))
    sys.exit('No encuentro el repo de la fábrica (personajes/fabrica_personajes.py): pasa --repo <ruta de fabrica-reels>.')


def sin_guiones(d):
    return {k: v for k, v in d.items() if not str(k).startswith('_')}


def main():
    ap = argparse.ArgumentParser(description='Prepara este proyecto para una cuenta (personajes, fondo, kit, config.json).')
    ap.add_argument('--cuenta', help='nombre de la cuenta (cuentas/<nombre>/cuenta.yaml) o ruta de un cuenta.yaml; si no, FABRICA_CUENTA o fabrica.json')
    ap.add_argument('--repo', help='carpeta de fabrica-reels (si no, FABRICA_DIR o fabrica.json)')
    ap.add_argument('--guion', help='guion a copiar a guion/guion.md')
    ap.add_argument('--dry-run', action='store_true', help='dice lo que haría sin copiar ni escribir nada')
    a = ap.parse_args()

    repo = busca_repo(a.repo)
    sys.path.insert(0, os.path.join(repo, 'personajes'))
    import fabrica_personajes as FP
    fj = os.path.join(P, 'fabrica.json')
    cuenta_arg = a.cuenta or os.environ.get('FABRICA_CUENTA') or (json.load(open(fj, encoding='utf-8')).get('cuenta') if os.path.exists(fj) else None)
    try:
        C = FP.carga_cuenta(cuenta_arg, repo)
        pjs = FP.personajes_de(C)
    except FP.ErrorCuenta as e:
        sys.exit(str(e))
    base = json.load(open(os.path.join(P, 'config.base.json'), encoding='utf-8'))
    plantilla = base.get('plantilla', 'dupla')
    n = 2 if plantilla == 'dupla' else 1
    if len(pjs) != n:
        sys.exit('La plantilla %s lleva %d personaje(s) y la cuenta %s tiene %d: usa plantillas/%s.' % (plantilla, n, C['nombre'], len(pjs), 'dupla' if len(pjs) == 2 else 'solo'))
    est = C.get('estilo') or {}
    acciones = []      # (descripción, función)

    # ---- 1. personajes: solo los .js del rig (y pix.js)
    def copia(src, dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    rel = {}
    for pj in pjs:
        d = os.path.join('personajes', pj['id'])
        rel[pj['id']] = {'archivos': [os.path.join(d, os.path.basename(f)) for f in pj['rig']['archivos_abs']],
                         'pix': os.path.join(d, 'pix.js') if pj['rig'].get('pix_abs') else None}
        for f in pj['rig']['archivos_abs']:
            acciones.append(('personaje %s: %s' % (pj['id'], os.path.basename(f)), lambda f=f, d=d: copia(f, os.path.join(P, d, os.path.basename(f)))))
        if pj['rig'].get('pix_abs'):
            acciones.append(('personaje %s: pix.js' % pj['id'], lambda pj=pj, d=d: copia(pj['rig']['pix_abs'], os.path.join(P, d, 'pix.js'))))
    # quita personajes de otra cuenta que se hubieran quedado
    viejos = [x for x in glob.glob(os.path.join(P, 'personajes', '*')) if os.path.basename(x) not in rel]
    for v in viejos:
        acciones.append(('fuera personajes/%s (no es de esta cuenta)' % os.path.basename(v), lambda v=v: shutil.rmtree(v)))

    # ---- 2. fondo y kit
    fondo = est.get('fondo') or 'prado-win98'
    fdir = os.path.join(repo, 'plantillas', 'fondos', fondo)
    if not os.path.isdir(fdir):
        sys.exit('El fondo «%s» no existe. Fondos: %s' % (fondo, ', '.join(sorted(os.listdir(os.path.join(repo, 'plantillas', 'fondos'))))))
    acciones.append(('fondo: %s' % fondo, lambda: shutil.copytree(fdir, os.path.join(P, 'fondo'), dirs_exist_ok=True)))
    acciones.append(('kit: plantillas/kit/ → kit/', lambda: shutil.copytree(os.path.join(repo, 'plantillas', 'kit'), os.path.join(P, 'kit'), dirs_exist_ok=True)))
    if a.guion:
        g = os.path.abspath(os.path.expanduser(a.guion))
        if not os.path.isfile(g):
            sys.exit('No existe el guion %s' % g)
        acciones.append(('guion: %s → guion/guion.md' % g, lambda g=g: copia(g, os.path.join(P, 'guion', 'guion.md'))))

    # ---- 3. que los dos personajes no pisen los mismos globales (y cuál es el objeto con montar() de cada uno)
    globales = {}
    if shutil.which('node'):
        for pj in pjs:
            r = subprocess.run(['node', os.path.join(repo, 'personajes', 'sonda.js'), json.dumps({'archivos': pj['rig']['archivos_abs'], 'dupla': os.path.join(AQUI, 'dupla.js'), 'global': pj['rig'].get('global')})],
                               capture_output=True, text=True, timeout=120)
            try:
                s = json.loads(r.stdout)
            except ValueError:
                sys.exit('No puedo cargar el rig de %s: %s' % (pj['id'], r.stderr[-400:]))
            if s.get('errores'):
                sys.exit('El rig de %s falla: %s (personajes/validar.py da el detalle)' % (pj['id'], '; '.join(s['errores'])))
            globales[pj['id']] = s
        if len(pjs) == 2:
            comun = set(globales[pjs[0]['id']]['globales']) & set(globales[pjs[1]['id']]['globales'])
            if comun:
                sys.exit('Los dos personajes dejan los mismos globales (%s): chocarían. Uno de los dos tiene que renombrarlos.' % ', '.join(sorted(comun)))
    else:
        print('AVISO: sin Node no compruebo los globales de los rigs (los captura el navegador al montar).')

    # ---- 4. config.json
    cfg = json.loads(json.dumps(base))
    cfg['_ayuda'] = 'GENERADO por motor/proyecto.py desde %s y config.base.json (%s). No se edita a mano: se cambia la cuenta o la base y se vuelve a ejecutar proyecto.py.' % (C['_ruta'], datetime.date.today().isoformat())
    cfg['cuenta'] = C['nombre']
    cfg['idioma'] = C.get('idioma', 'es-ES')
    cfg['aviso_legal'] = C.get('aviso_legal', '')
    cfg['fondo'] = fondo
    fcfg = json.load(open(os.path.join(fdir, 'fondo.json'), encoding='utf-8')) if os.path.exists(os.path.join(fdir, 'fondo.json')) else {}
    cfg['colores'] = dict(sin_guiones(cfg['colores']), **sin_guiones(fcfg.get('colores', {})), **(est.get('colores') or {}))
    if est.get('fondo_ajustes'):
        cfg['fondo_ajustes'] = est['fondo_ajustes']
    cfg['keyword'] = FP.normalizar_palabra(est.get('palabra_defecto') or C['nombre']) or 'COMENTA'
    if est.get('duracion_max_s'):
        cfg['duracion_max_s'] = est['duracion_max_s']
    if est.get('musica'):
        if not os.path.isfile(est['musica']):
            print('AVISO: la música de la cuenta no existe: %s' % est['musica'])
        cfg['ritmo']['musica']['archivo'] = est['musica']
        if est.get('musica_db') is not None:
            cfg['ritmo']['musica']['volumen_db'] = est['musica_db']
    H = cfg.pop('huecos')
    cfg['personaje'] = {k: v for k, v in cfg['personaje'].items()}
    marcas, nombres, textos = {'B': 'B'}, {}, {}
    if plantilla == 'dupla':
        marcas['X'] = 'X'
    pron = dict((C.get('voz') or {}).get('pronunciacion') or {})
    voz = cfg['voz']
    # lo común de la voz que pone la cuenta (cuenta.yaml → voz: pausa_frases, silencios, nivel_lufs…) va sobre la base;
    # lo de cada personaje (su motor, referencia, velocidad, tempo) va después y manda
    voz.update({k: v for k, v in (C.get('voz') or {}).items() if k != 'pronunciacion' and not str(k).startswith('_')})
    for pj in pjs:
        h = pj['hueco']
        hh = H[h]
        glob_ = (globales.get(pj['id']) or {}).get('global_montar') or pj['rig'].get('global')
        cfg['personaje']['rig' if h == 'B' else 'rigX'] = {
            'nombre': pj['nombre'], 'id': pj['id'], 'archivos': rel[pj['id']]['archivos'], 'pix': rel[pj['id']]['pix'], 'global': glob_,
            'izquierda': 0, 'arriba': 0, 'ancho': FP.CAJA[0], 'alto': FP.CAJA[1], 'base': 0.7, 'quien': h,
            'espejo': FP.espejo(pj, hh['lado']),
            'plano': {'ancla': pj['rig']['ancla'], 'pantalla': hh['pantalla'], 'escala': round(hh['escala'] * float(pj['rig'].get('tamano') or 1), 4), 'salida': hh['salida']}}
        marcas[FP.normalizar_palabra(pj['id'])] = h
        nombres[h] = sorted(set(pj['nombres'] + [h.lower()]))
        # textos de las escenas: {{PJ_B}} (nombre), {{pj_b}} (en minúsculas, como un usuario), {{PJ_B_MAY}}
        for suf, val in (('', pj['nombre']), ('_MAY', pj['nombre'].upper())):
            textos['PJ_%s%s' % (h, suf)] = val
        textos['pj_%s' % h.lower()] = pj['nombre'].lower()
        # la voz de cada uno: la del hueco B en la raíz, la del X en voz.x
        v = dict(pj['voz'])
        pron.update(v.pop('pronunciacion', {}) or {})
        if h == 'B':
            voz.update(v)
        else:
            voz['x'] = v
    if plantilla != 'dupla':        # en solo no hay hueco X: las escenas que lo nombran dicen el del único personaje
        for k in ('', '_MAY'):
            textos['PJ_X' + k] = textos['PJ_B' + k]
        textos['pj_x'] = textos['pj_b']
        cfg['dupla_siempre'] = True
    voz['pronunciacion'] = pron
    voz['idioma'] = cfg['idioma'][:2]
    cfg['marcas'], cfg['nombres'], cfg['hueco_por_defecto'] = marcas, nombres, 'B'
    textos.update({'SISTEMA': est.get('sistema') or (pjs[-1]['nombre'] + '.exe').upper(),
                   'BIO': est.get('bio') or C.get('nicho') or C.get('marca', ''),
                   'MARCA': C.get('marca', C['nombre']), 'INSTAGRAM': C.get('instagram', ''),
                   'AVISO_LEGAL': C.get('aviso_legal', ''), 'LANG': cfg['idioma'][:2]})
    cfg['textos'] = textos
    acciones.append(('config.json (%s, %d personaje(s), fondo %s)' % (plantilla, len(pjs), fondo),
                     lambda: json.dump(cfg, open(os.path.join(P, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)))
    meta = {'cuenta': C['_ruta'], 'nombre': C['nombre'], 'repo': repo, 'plantilla': plantilla, 'preparado': datetime.datetime.now().isoformat(timespec='seconds'),
            'personajes': [{'id': p['id'], 'hueco': p['hueco'], 'carpeta': p['carpeta']} for p in pjs]}
    acciones.append(('fabrica.json', lambda: json.dump(meta, open(fj, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)))

    print('cuenta %s · plantilla %s · proyecto %s' % (C['nombre'], plantilla, P))
    for pj in pjs:
        print('  hueco %s: %s (%s) · voz %s%s' % (pj['hueco'], pj['nombre'], pj['carpeta'], pj['voz'].get('motor', 'chatterbox'),
                                                ''.join('\n    aviso: ' + x for x in pj['avisos'])))
    for desc, f in acciones:
        print(('  [dry-run] ' if a.dry_run else '  ') + desc)
        if not a.dry_run:
            f()
    if not a.dry_run:
        print('listo. Ahora: la voz (motor/voz.py guion/guion.md, con kit/cola_gpu.py) y el reel (motor/hacer-reel.py guion/guion.md voz/voz.wav).')


if __name__ == '__main__':
    main()
