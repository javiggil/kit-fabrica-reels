#!/usr/bin/env python3
"""PIEZAS COMUNES DEL MOTOR: config.json, personaje.svg, ids obligatorios y puntos de giro.
Las usan preparar.py, construir.py y verificar.py. No se ejecuta solo."""
import json, math, os, re, sys
import xml.etree.ElementTree as ET

AQUI = os.path.dirname(os.path.abspath(__file__))      # carpeta motor/
PROYECTO = os.path.dirname(AQUI)                       # carpeta del reel (donde estan config.json, personajes/ y fondo/)
HF = 'hyperframes@0.8.142'                             # version fijada: el mismo reel sale igual dentro de meses

# Los 13 ids que fija el Prompt 11 en el SVG del personaje. Sin ellos el motor no puede animarlo.
IDS = ['cuerpo', 'cabeza', 'ojos-abiertos', 'ojos-cerrados',
       'boca-cerrada', 'boca-entreabierta', 'boca-abierta', 'boca-redonda', 'boca-sonrisa',
       'brazo-reposo', 'brazo-senala-arriba', 'brazo-senala-lado', 'brazo-saluda']

# Valores por defecto: si falta algo en config.json se usa esto (config.json manda siempre).
DEFECTO = {
    'keyword': 'EJEMPLO',
    'colores': {'fondo': '#f5efe4', 'papel': '#fffdf8', 'tinta': '#1f2933', 'acento': '#e8553d',
                'apoyo1': '#8fc9a9', 'apoyo2': '#2d5f5d', 'apoyo3': '#a8cbe6'},
    'personaje': {'archivo': 'personaje.svg', 'izquierda': 481, 'arriba': 1020, 'escala': 1.0,
                  'giro_brazo': {'x': 150, 'y': 410}, 'angulo_entrada': -55},
    'subtitulos': {'izquierda': 48, 'arriba': 1120, 'ancho': 500},
    'cierre': {'boton': 'Abrir el enlace', 'sello': 'NUEVO'},
    'siglas': {'ia': {'silabas': ['i', 'a'], 'tonica': 1}},
}

def _fusiona(base, extra):
    out = dict(base)
    for k, v in extra.items():
        if k.startswith('_'): continue                  # las claves con _ son comentarios del archivo
        out[k] = _fusiona(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out

def _hex(nombre, valor):
    v = str(valor).strip().lower()
    if re.fullmatch(r'#[0-9a-f]{3}', v): v = '#' + ''.join(c * 2 for c in v[1:])
    if not re.fullmatch(r'#[0-9a-f]{6}', v):
        sys.exit('config.json: el color "%s" vale "%s" y tiene que ser un codigo como #1f2933.' % (nombre, valor))
    return v

def carga_config(P=PROYECTO):
    ruta = os.path.join(P, 'config.json')
    if not os.path.exists(ruta):
        print('AVISO: no hay config.json en %s; uso los valores por defecto del kit.' % P)
        cfg = json.loads(json.dumps(DEFECTO))
    else:
        try: usuario = json.load(open(ruta, encoding='utf-8'))
        except ValueError as e: sys.exit('config.json no es un JSON valido: %s' % e)
        cfg = _fusiona(DEFECTO, usuario)
    cfg['colores'] = {k: _hex(k, v) for k, v in cfg['colores'].items()}
    return cfg

def rgb(hexcolor):
    h = hexcolor.lstrip('#'); return '%d, %d, %d' % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

# ---------------------------------------------------------------- el SVG del personaje
def ruta_personaje(P, cfg):
    """personaje.svg del comprador; si no esta, el de ejemplo (y avisa)."""
    propio = os.path.join(P, cfg['personaje']['archivo'])
    if os.path.exists(propio): return propio, False
    ejemplo = os.path.join(P, 'personaje-ejemplo.svg')
    if os.path.exists(ejemplo):
        print('AVISO: no encuentro %s; uso personaje-ejemplo.svg (solo sirve para probar el kit).' % cfg['personaje']['archivo'])
        return ejemplo, True
    sys.exit('No encuentro %s en %s. Pon ahi el SVG que sale del Prompt 11.' % (cfg['personaje']['archivo'], P))

def svg_vacio():
    """Con rig no hay SVG por piezas: la plantilla recibe uno vacío con los 13 ids (ocultos) para no cambiar su código."""
    return ('<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">' +
            ''.join('<g id="%s"></g>' % i for i in IDS) + '</svg>')

def _num(s): return float(s)

def lee_svg(ruta):
    """-> dict(texto, vb=(x,y,w,h)). Falla en voz alta si faltan ids o no hay viewBox."""
    texto = open(ruta, encoding='utf-8').read().lstrip('﻿')
    m = re.search(r'<svg\b[^>]*>', texto)
    if not m: sys.exit('%s no parece un SVG (no hay etiqueta <svg>).' % ruta)
    raiz = m.group(0)
    v = re.search(r'viewBox\s*=\s*["\']([^"\']+)["\']', raiz)
    if v:
        p = [_num(x) for x in re.split(r'[\s,]+', v.group(1).strip())]
        vb = tuple(p) if len(p) == 4 else None
    else:
        w = re.search(r'\bwidth\s*=\s*["\']([\d.]+)', raiz); h = re.search(r'\bheight\s*=\s*["\']([\d.]+)', raiz)
        vb = (0.0, 0.0, _num(w.group(1)), _num(h.group(1))) if (w and h) else None
    if not vb: sys.exit('%s: el <svg> no tiene viewBox ni width y height.' % ruta)
    faltan = [i for i in IDS if not re.search(r'\bid\s*=\s*["\']%s["\']' % re.escape(i), texto)]
    if faltan:
        sys.exit('El SVG %s no tiene estos ids del Prompt 11: %s. Pide a Claude que los anada (cada pieza en su <g id="...">).' % (os.path.basename(ruta), ', '.join(faltan)))
    return {'texto': texto, 'vb': vb}

def giro_de_comentarios(texto):
    """Busca en los comentarios del SVG (los que pide el Prompt 11) el punto de giro del hombro.
    Acepta 'hombro (112,428)', 'hombro: x=112 y=428' y 'hombro 112, 428'. Devuelve (x, y) o None."""
    coms = ' '.join(re.findall(r'<!--(.*?)-->', texto, re.S))
    n = r'(-?\d+(?:\.\d+)?)'
    pats = [r'hombro[^()\[\n]{0,60}[\(\[]\s*%s\s*[,; ]\s*%s\s*[\)\]]' % (n, n),
            r'hombro[^\n]{0,40}?\bx\s*[=:]\s*%s[^\n]{0,12}?\by\s*[=:]\s*%s' % (n, n),
            r'hombro[^\d\n-]{0,30}%s\s*[,; ]\s*%s' % (n, n)]
    for p in pats:
        m = re.search(p, coms, re.I)
        if m: return (float(m.group(1)), float(m.group(2)))
    return None

def giro_brazo(texto, cfg):
    """(x, y, origen): comentarios del SVG primero, config.json como plan B."""
    g = giro_de_comentarios(texto)
    if g: return g[0], g[1], 'comentarios del SVG'
    c = cfg['personaje']['giro_brazo']
    return float(c['x']), float(c['y']), 'config.json'

def caja_personaje(svg, cfg):
    """Caja del SVG en el lienzo 1080x1920: (izquierda, arriba, ancho, alto). Ancho y alto salen del viewBox por la escala."""
    p = cfg['personaje']; vb = svg['vb']; s = float(p['escala'])
    ancho = float(p['ancho']) if p.get('ancho') else vb[2] * s
    alto = float(p['alto']) if p.get('alto') else vb[3] * s
    return float(p['izquierda']), float(p['arriba']), ancho, alto

# ---------------------------------------------------------------- caja de una pieza del SVG (para verificar.py)
def _mul(a, b):
    return (a[0]*b[0]+a[2]*b[1], a[1]*b[0]+a[3]*b[1], a[0]*b[2]+a[2]*b[3], a[1]*b[2]+a[3]*b[3], a[0]*b[4]+a[2]*b[5]+a[4], a[1]*b[4]+a[3]*b[5]+a[5])

def _transf(attr):
    M = (1, 0, 0, 1, 0, 0)
    for nombre, args in re.findall(r'(\w+)\s*\(([^)]*)\)', attr or ''):
        a = [float(x) for x in re.split(r'[\s,]+', args.strip()) if x]
        if nombre == 'translate': T = (1, 0, 0, 1, a[0], a[1] if len(a) > 1 else 0)
        elif nombre == 'scale': T = (a[0], 0, 0, a[1] if len(a) > 1 else a[0], 0, 0)
        elif nombre == 'matrix' and len(a) == 6: T = tuple(a)
        elif nombre == 'rotate':
            r = math.radians(a[0]); c, s = math.cos(r), math.sin(r)
            T = (c, s, -s, c, 0, 0)
            if len(a) == 3: T = _mul(_mul((1, 0, 0, 1, a[1], a[2]), T), (1, 0, 0, 1, -a[1], -a[2]))
        else: continue
        M = _mul(M, T)
    return M

def _puntos(el, M):
    t = el.tag.split('}')[-1]; g = el.attrib; pts = []
    f = lambda k, d=0.0: float(re.sub(r'[a-z%]+$', '', g.get(k, str(d))) or d)
    if t == 'circle': pts = [(f('cx') - f('r'), f('cy') - f('r')), (f('cx') + f('r'), f('cy') + f('r'))]
    elif t == 'ellipse': pts = [(f('cx') - f('rx'), f('cy') - f('ry')), (f('cx') + f('rx'), f('cy') + f('ry'))]
    elif t == 'rect': pts = [(f('x'), f('y')), (f('x') + f('width'), f('y') + f('height'))]
    elif t == 'line': pts = [(f('x1'), f('y1')), (f('x2'), f('y2'))]
    elif t in ('polygon', 'polyline'):
        v = [float(x) for x in re.findall(r'-?\d*\.?\d+(?:[eE][-+]?\d+)?', g.get('points', ''))]
        pts = list(zip(v[0::2], v[1::2]))
    elif t == 'path':
        tok = re.findall(r'[a-zA-Z]|-?\d*\.?\d+(?:[eE][-+]?\d+)?', g.get('d', '')); i = 0; cmd = None; x = y = sx = sy = 0.0
        def nums(k):
            nonlocal i
            r = [float(tok[i + j]) for j in range(k)]; i += k; return r
        while i < len(tok):
            if re.fullmatch(r'[a-zA-Z]', tok[i]): cmd = tok[i]; i += 1
            if cmd in 'Zz': x, y = sx, sy; continue
            rel = cmd.islower(); c = cmd.upper()
            try:
                if c in 'ML':
                    a, b = nums(2); x, y = (x + a, y + b) if rel else (a, b); pts.append((x, y))
                    if cmd in 'Mm': sx, sy = x, y
                    cmd = 'l' if cmd == 'm' else ('L' if cmd == 'M' else cmd)
                elif c == 'H': a, = nums(1); x = x + a if rel else a; pts.append((x, y))
                elif c == 'V': a, = nums(1); y = y + a if rel else a; pts.append((x, y))
                elif c == 'C':
                    q = nums(6); q = [q[0]+x, q[1]+y, q[2]+x, q[3]+y, q[4]+x, q[5]+y] if rel else q
                    pts += [(q[0], q[1]), (q[2], q[3]), (q[4], q[5])]; x, y = q[4], q[5]
                elif c in 'SQ':
                    q = nums(4); q = [q[0]+x, q[1]+y, q[2]+x, q[3]+y] if rel else q
                    pts += [(q[0], q[1]), (q[2], q[3])]; x, y = q[2], q[3]
                elif c == 'T': a, b = nums(2); x, y = (x + a, y + b) if rel else (a, b); pts.append((x, y))
                elif c == 'A': q = nums(7); x, y = (x + q[5], y + q[6]) if rel else (q[5], q[6]); pts.append((x, y))
                else: i += 1
            except (IndexError, ValueError): break
    return [(M[0]*px + M[2]*py + M[4], M[1]*px + M[3]*py + M[5]) for px, py in pts]

def caja_pieza(texto, ident):
    """Caja (x0, y0, x1, y1) en coordenadas del SVG de la pieza con ese id; None si no se puede calcular."""
    try: raiz = ET.fromstring(re.sub(r'<\?xml[^>]*\?>', '', texto))
    except ET.ParseError: return None
    def busca(el, M):
        M2 = _mul(M, _transf(el.attrib.get('transform')))
        if el.attrib.get('id') == ident: return el, M2
        for h in el:
            r = busca(h, M2)
            if r: return r
        return None
    r = busca(raiz, (1, 0, 0, 1, 0, 0))
    if not r: return None
    pts = []
    def recoge(el, M):
        M2 = _mul(M, _transf(el.attrib.get('transform')) if el is not r[0] else (1, 0, 0, 1, 0, 0))
        pts.extend(_puntos(el, M2))
        for h in el: recoge(h, M2)
    recoge(r[0], r[1])
    if not pts: return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)

def centro_boca_lienzo(svg, cfg):
    """Centro (x, y) en pixeles del lienzo de la union de las cinco bocas, o None."""
    cajas = [caja_pieza(svg['texto'], i) for i in IDS if i.startswith('boca-')]
    cajas = [c for c in cajas if c]
    if not cajas: return None
    x0 = min(c[0] for c in cajas); y0 = min(c[1] for c in cajas); x1 = max(c[2] for c in cajas); y1 = max(c[3] for c in cajas)
    izq, arr, w, h = caja_personaje(svg, cfg); vb = svg['vb']
    s = min(w / vb[2], h / vb[3]); ox = (w - vb[2] * s) / 2; oy = (h - vb[3] * s) / 2
    cx = izq + ox + ((x0 + x1) / 2 - vb[0]) * s; cy = arr + oy + ((y0 + y1) / 2 - vb[1]) * s
    return cx, cy, (x1 - x0) * s, (y1 - y0) * s
