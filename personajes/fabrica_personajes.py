#!/usr/bin/env python3
"""PERSONAJES Y CUENTA (lo comparten plantillas/, miniaturas/ y personajes/validar.py).

Lee cuenta.yaml (solo lo que hace falta para vídeos y portadas) y resuelve cada personaje de la cuenta según
personajes/CONTRATO.md: su carpeta (FUERA del repo), el manifiesto del rig (rig/rig.json), su voz (voz/config.json)
y su hueco en pantalla (X = izquierda, B = derecha).

No copia nada ni escribe nada: devuelve rutas absolutas y datos. Quien copia es plantillas/<p>/motor/proyecto.py.

    from fabrica_personajes import carga_cuenta, personajes_de
    c = carga_cuenta('ejemplo')                 # o la ruta de un cuenta.yaml, o FABRICA_CUENTA
    for pj in personajes_de(c): print(pj['hueco'], pj['nombre'], pj['rig']['archivos'])
"""
import copy
import glob
import json
import os
import re
import sys
import unicodedata

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ------------------------------------------------------------------------------------------- el contrato (CONTRATO.md)
CARAS = ['neutro', 'sonrisa', 'risa', 'listo', 'borde', 'esceptico', 'duda', 'asombro', 'susto', 'grito',
         'aburrido', 'cansado', 'triste', 'asco', 'mirada', 'enfadado', 'orgullo']
GESTOS = ['reposo', 'lado', 'arriba', 'saluda', 'explica', 'encoge']
BOCAS = ['cerrada', 'entreabierta', 'abierta', 'redonda', 'sonrisa']
MOTORES_VOZ = ['f5', 'chatterbox', 'kokoro', 'say']
VIEWBOX = [520, 640]          # unidades del dibujo del rig; los pies en y = 625
CAJA = [598, 736]             # la caja del rig en el lienzo (viewBox × 1,15); origen de transformación en los pies (299, 719)

RIG_DEFECTO = {
    'nombre': None,           # cómo se llama en pantalla (barra de tareas, escenas); por defecto, el id con mayúscula
    'archivos': None,         # .js del rig EN ORDEN DE CARGA (cara antes que cuerpo); por defecto se deducen
    'global': None,           # el objeto de window con montar(); por defecto se detecta al cargar
    'ancla': [260, 290],      # punto del dibujo que cae en el sitio del hueco (medio cuerpo): la boca
    'mira': 'izquierda',      # hacia dónde señala el gesto «lado» sin espejo (izquierda del espectador)
    'cara': {'centro': [260, 262], 'medio': [88, 96]},   # centro de la cara y medio ancho/alto (portadas)
    'tamano': 1.0,            # multiplica la escala del hueco (1 = el tamaño del motor; 1,1 = un 10 % más grande)
    'alias': [],              # otras palabras con las que el guion lo nombra en PLANO:
    'pix': None,              # pix.js opcional: su icono pixel, su cara pixel y su mini (escenas y barra de tareas)
}
# la voz de prueba del sistema: say (Mónica) en Mac; en Windows, System.Speech con la voz instalada del idioma
VOZ_DEFECTO = ({'motor': 'say', 'voz': 'Mónica', 'velocidad': 1.0} if sys.platform == 'darwin'
               else {'motor': 'say', 'velocidad': 1.0})


class ErrorCuenta(Exception):
    pass


def _sin_tildes(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def normalizar_palabra(p):
    """MILLÓN = MILLON: mayúsculas, sin tildes ni puntuación (la misma regla que el embudo)."""
    return re.sub(r'[^A-Z0-9Ñ]', '', _sin_tildes((p or '').upper().replace('Ñ', '\0')).replace('\0', 'Ñ'))


def _expande(v, datos=None):
    if not isinstance(v, str):
        return v
    if datos and '<datos>' in v:
        v = v.replace('<datos>', datos)
    # rutas: ~, absolutas (también C:\… en Windows) o relativas con ./
    return os.path.abspath(os.path.expanduser(v)) if (v.startswith(('~', '.')) or os.path.isabs(v)) else v


def _fusiona(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _fusiona(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


# ------------------------------------------------------------------------------------------- la cuenta
def ruta_cuenta(arg=None, repo=None):
    """--cuenta ejemplo → <repo>/cuentas/ejemplo/cuenta.yaml; también vale la ruta de un .yaml o la variable FABRICA_CUENTA."""
    arg = arg or os.environ.get('FABRICA_CUENTA')
    if not arg:
        raise ErrorCuenta('Falta la cuenta: pasa --cuenta <nombre> (o la ruta de su cuenta.yaml) o define FABRICA_CUENTA.')
    if arg.endswith(('.yaml', '.yml')) or os.path.isfile(os.path.expanduser(arg)):
        r = os.path.abspath(os.path.expanduser(arg))
    else:
        r = os.path.join(repo or REPO, 'cuentas', arg, 'cuenta.yaml')
    if not os.path.isfile(r):
        raise ErrorCuenta('No encuentro la cuenta: %s' % r)
    return r


def carga_cuenta(arg=None, repo=None):
    """cuenta.yaml → dict con ~ y <datos> expandidos y lo mínimo validado (lo que usan vídeos y portadas).
    Si existe motor/cuenta.py (el cargador común) no se usa aquí a propósito: esto solo necesita la parte de personajes
    y estilo, y así plantillas/ y miniaturas/ funcionan aunque el resto de la fábrica no esté."""
    import yaml
    r = ruta_cuenta(arg, repo)
    try:
        c = yaml.safe_load(open(r, encoding='utf-8')) or {}
    except yaml.YAMLError as e:
        raise ErrorCuenta('%s no es un YAML válido: %s' % (r, e))
    c['_ruta'] = r
    if not re.fullmatch(r'[a-z0-9-]+', str(c.get('nombre', ''))):
        raise ErrorCuenta('%s: «nombre» tiene que ser un id corto [a-z0-9-].' % r)
    pj = c.get('personajes') or {}
    if not pj.get('dir') or not pj.get('lista'):
        raise ErrorCuenta('%s: faltan personajes.dir y personajes.lista (1 o 2 personajes).' % r)
    if not 1 <= len(pj['lista']) <= 2:
        raise ErrorCuenta('%s: personajes.lista lleva 1 o 2 personajes (lleva %d).' % (r, len(pj['lista'])))
    rutas = c.get('rutas') or {}
    datos = _expande(rutas.get('datos')) if rutas.get('datos') else None
    c['rutas'] = {k: _expande(v, datos) for k, v in rutas.items()}
    pj['dir'] = _expande(pj['dir'])
    est = c.setdefault('estilo', {}) or {}
    c['estilo'] = est
    if est.get('musica'):
        est['musica'] = _expande(est['musica'])
    if os.path.commonpath([pj['dir'], REPO]) == REPO:
        raise ErrorCuenta('personajes.dir (%s) está dentro del repo: los personajes viven FUERA (ESPEC).' % pj['dir'])
    return c


# ------------------------------------------------------------------------------------------- un personaje
def _deduce_archivos(rig_dir):
    """Sin rig.json: cada rig-<s>.js que tenga su cara-<s>.js al lado (en ese orden: cara, cuerpo).
    Si hay un solo rig-*.js, ese. dupla.js nunca: es del motor, no del personaje."""
    rigs = sorted(os.path.basename(p) for p in glob.glob(os.path.join(rig_dir, 'rig-*.js')))
    pares = [(('cara-' + r[4:]), r) for r in rigs if os.path.exists(os.path.join(rig_dir, 'cara-' + r[4:]))]
    if len(pares) == 1:
        return list(pares[0])
    if not pares and len(rigs) == 1:
        return rigs
    return None


def carga_personaje(entrada, dir_personajes, hueco=None):
    """entrada = {id, carpeta, papel[, rig: {...}][, voz: {...}]} de cuenta.yaml → dict resuelto con rutas absolutas.
    rig.json (en la carpeta) manda sobre lo deducido, y lo de la cuenta (rig:/voz: en línea) manda sobre rig.json:
    sirve para personajes que aún no tienen rig.json (ver CONTRATO.md, «Personajes de antes del contrato»)."""
    avisos, errores = [], []
    pid = str(entrada.get('id') or '').strip()
    carpeta = os.path.join(dir_personajes, entrada.get('carpeta') or pid)
    if not pid:
        errores.append('un personaje de la lista no tiene id')
    if not os.path.isdir(carpeta):
        raise ErrorCuenta('No existe la carpeta del personaje %s: %s' % (pid, carpeta))
    rig_dir = os.path.join(carpeta, 'rig')
    man_ruta = os.path.join(rig_dir, 'rig.json')
    rig = copy.deepcopy(RIG_DEFECTO)
    if os.path.exists(man_ruta):
        try:
            rig = _fusiona(rig, json.load(open(man_ruta, encoding='utf-8')))
        except ValueError as e:
            errores.append('rig/rig.json no es un JSON válido: %s' % e)
    else:
        avisos.append('sin rig/rig.json: se deducen los archivos y se usan anclas por defecto' + (' (más lo que pone la cuenta)' if entrada.get('rig') else ''))
    rig = _fusiona(rig, {k: v for k, v in (entrada.get('rig') or {}).items()})
    if not rig['archivos']:
        rig['archivos'] = _deduce_archivos(rig_dir) if os.path.isdir(rig_dir) else None
        if not rig['archivos']:
            errores.append('no sé qué .js forman el rig: pon rig/rig.json con «archivos»')
    rig['archivos_abs'] = [os.path.join(rig_dir, a) for a in (rig['archivos'] or [])]
    for a in rig['archivos_abs']:
        if not os.path.isfile(a):
            errores.append('falta el archivo del rig %s' % a)
        elif not a.endswith('.js'):
            errores.append('el rig solo lleva .js (%s)' % os.path.basename(a))
    if rig.get('pix') is None and os.path.exists(os.path.join(rig_dir, 'pix.js')):
        rig['pix'] = 'pix.js'
    rig['pix_abs'] = os.path.join(rig_dir, rig['pix']) if rig.get('pix') else None
    if rig['pix_abs'] and not os.path.isfile(rig['pix_abs']):
        errores.append('rig.json dice pix «%s» y no existe' % rig['pix'])
        rig['pix_abs'] = None
    if rig['mira'] not in ('izquierda', 'derecha'):
        errores.append('rig.mira es «izquierda» o «derecha»')
    nombre = rig.get('nombre') or (pid[:1].upper() + pid[1:])
    # la voz
    vz_ruta = os.path.join(carpeta, 'voz', 'config.json')
    voz = None
    if os.path.exists(vz_ruta):
        try:
            voz = json.load(open(vz_ruta, encoding='utf-8'))
        except ValueError as e:
            errores.append('voz/config.json no es un JSON válido: %s' % e)
    if entrada.get('voz'):
        voz = _fusiona(voz or {}, entrada['voz'])
    if voz is None:
        avisos.append('sin voz/config.json: voz de prueba del sistema (say en Mac, System.Speech en Windows)')
        voz = copy.deepcopy(VOZ_DEFECTO)
    voz = {k: v for k, v in voz.items() if not k.startswith('_')}
    if voz.get('motor', 'chatterbox') not in MOTORES_VOZ:
        errores.append('voz.motor «%s» no es uno de %s' % (voz.get('motor'), ', '.join(MOTORES_VOZ)))
    base_voz = os.path.join(carpeta, 'voz')
    if voz.get('referencia'):
        ref = voz['referencia'] if os.path.isabs(os.path.expanduser(voz['referencia'])) else os.path.join(base_voz, voz['referencia'])
        voz['referencia'] = os.path.abspath(os.path.expanduser(ref))
        if not os.path.isfile(voz['referencia']):
            errores.append('la referencia de voz no existe: %s' % voz['referencia'])
    elif voz.get('motor', 'chatterbox') in ('f5', 'chatterbox'):
        errores.append('voz.motor %s necesita «referencia» (grabación con permiso, en voz/referencia/)' % voz.get('motor', 'chatterbox'))
    alias = [a.lower() for a in rig.get('alias') or []]
    nombres = sorted({_sin_tildes(x.lower()) for x in [pid, nombre] + alias + re.split(r'[-_ ]+', entrada.get('carpeta') or '') if x and len(x) >= 1})
    return {'id': pid, 'nombre': nombre, 'papel': entrada.get('papel'), 'carpeta': carpeta, 'hueco': hueco,
            'rig': rig, 'voz': voz, 'nombres': nombres, 'carta': os.path.join(carpeta, 'CARTA.md'),
            'avisos': avisos, 'errores': errores}


def personajes_de(cuenta):
    """La lista en orden con su hueco: con dos, el primero va a la izquierda (X) y el segundo a la derecha (B);
    con uno, va en el hueco B. Lanza ErrorCuenta si alguno tiene errores."""
    pj = cuenta['personajes']
    lista = pj['lista']
    huecos = ['X', 'B'] if len(lista) == 2 else ['B']
    out = [carga_personaje(e, pj['dir'], h) for e, h in zip(lista, huecos)]
    malos = ['%s: %s' % (p['id'], '; '.join(p['errores'])) for p in out if p['errores']]
    if malos:
        raise ErrorCuenta('Personajes que no cumplen el contrato (personajes/validar.py los revisa):\n  ' + '\n  '.join(malos))
    return out


def por_papel(pjs, papel):
    """El personaje con ese papel (explica | contrapunto); si no hay, el otro; con uno solo, ese."""
    for p in pjs:
        if p.get('papel') == papel:
            return p
    if len(pjs) == 2:
        return pjs[0] if papel == 'explica' else pjs[1]
    return pjs[0]


def espejo(pj, hueco_lado):
    """¿Hay que darle la vuelta para que mire hacia el centro? En la izquierda tiene que señalar a la derecha."""
    quiere = 'derecha' if hueco_lado == 'izquierda' else 'izquierda'
    return pj['rig']['mira'] != quiere


if __name__ == '__main__':
    try:
        c = carga_cuenta(sys.argv[1] if len(sys.argv) > 1 else None)
        for p in personajes_de(c):
            print(p['hueco'], p['id'], p['nombre'], p['rig']['archivos'], p['voz'].get('motor'), p['avisos'])
    except ErrorCuenta as e:
        sys.exit(str(e))
