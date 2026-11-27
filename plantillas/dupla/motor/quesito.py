#!/usr/bin/env python3
"""QUESITO (4-nov-2026): el diagrama de quesitos que se queda en pantalla en los vídeos de repartos
(«destina tanto de tu sueldo a esto y tanto a esto otro»). Lo usa preparar.py; el dibujo y la animación están en motor/quesito.js.

En el guion, la marca va AL FINAL de la celda PANTALLA de la fila (después de PERSONAJE, PLANO, CARA…):
    QUESITO: grande · Tu sueldo neto                       la ventana sale grande, todo en gris (lo de detrás del «·» es el todo)
    QUESITO: 50 % lo básico (casa, carro=súper, bombilla=facturas) · Fuente: Warren y Warren Tyagi, 2005
                                                          se pone grande y rellena su porción, con sus dibujos
    QUESITO: 50-60 % lo básico (…)                         tramo: se pinta hasta el 50 y una franja rayada llega al 60
    QUESITO: ~10 % invertir (grafica)                      «alrededor del»
    QUESITO: mira 1 ?                                      grande, resalta el tramo 1 (los demás, apagados); «?» = interrogante encima
    QUESITO: añade 1 (recibo=cuota) = lo básico y deudas   grande, mete dibujos en el tramo 1 (y, con «=», le cambia el nombre)
    QUESITO: parte 1 30 % alquiler                         (004) una parte rayada dentro del tramo 1, hasta el 30 % del todo, con raya roja y rótulo
    QUESITO: sello REFERENCIAS, NO REGLAS FIJAS            (004) grande, todo encendido y un sello rojo encima (se va al encogerse)
    QUESITO: esquina                                       se encoge a la esquina de arriba a la derecha
    … · todo: Tu sueldo neto                               en cualquier marca: el rótulo del todo («TU SUELDO NETO = 100 %»)
  Sin marca en la fila siguiente, se encoge solo a la esquina al empezar esa fila. Una vez sale, no desaparece hasta el final.
  @palabra (opcional) = la palabra de la voz en la que se rellena; sin ella, la cifra dicha, o el nombre del tramo, o el principio de la frase.
  Dibujos: nombres de PIXART o PIX (index.plantilla.html); «nombre=rótulo» le pone rótulo debajo y engancha su salida a esa palabra."""
import os, re, sys, unicodedata

MARCA = re.compile(r'\bQUESITO:\s*(.*)$', re.S)


def sin_acentos(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def norm(s):
    return re.sub(r'[^a-z0-9]', '', sin_acentos(s.lower()))


def saca(pantalla):
    """-> (pantalla sin la marca, texto de la marca o None). La marca va siempre al final de la celda."""
    m = MARCA.search(pantalla)
    if not m: return pantalla, None
    return pantalla[:m.start()].rstrip(), m.group(1).strip().rstrip('.').strip()


UNI = 'cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte'.split()
DEC = {3: 'treinta', 4: 'cuarenta', 5: 'cincuenta', 6: 'sesenta', 7: 'setenta', 8: 'ochenta', 9: 'noventa'}
def palabra_numero(n):
    n = int(round(n))
    if 0 <= n <= 20: return UNI[n]
    if 21 <= n <= 29: return 'veinti'
    if n < 100: return DEC[n // 10]
    return 'cien' if n == 100 else str(n)


def _dibujos(t):
    m = re.search(r'[\(\[]([^\)\]]*)[\)\]]', t)
    if not m: return t, []
    cosas = []
    for parte in m.group(1).split(','):
        parte = parte.strip()
        if not parte: continue
        n, _, cap = parte.partition('=')
        cosas.append([n.strip(), cap.strip()])
    return (t[:m.start()] + ' ' + t[m.end():]).strip(), cosas


def lee(texto, n_fila):
    """Texto de la marca -> dict con su tipo. Sale con un mensaje claro si no se entiende."""
    t = texto.strip()
    d = {'fila': n_fila, 'crudo': texto}
    m = re.search(r'\s*[·|]?\s*\bfuente:\s*(.+)$', t, re.I | re.S)
    if m: d['fuente'] = 'Fuente: ' + m.group(1).strip().rstrip('.'); t = t[:m.start()].strip()
    m = re.search(r'\s*[·|]\s*todo:\s*([^·|]+)', t, re.I)          # «· todo: Tu sueldo neto» en cualquier marca
    if m: d['todo'] = m.group(1).strip(); t = (t[:m.start()] + ' ' + t[m.end():]).strip()
    m = re.search(r'@(\S+)', t)
    if m: d['ancla'] = m.group(1).strip('.,;:'); t = (t[:m.start()] + t[m.end():]).strip()
    low = sin_acentos(t.lower())
    if low.startswith('grande'):
        d['tipo'] = 'grande'
        resto = t[len('grande'):].strip(' ·:-–,')
        if resto: d['todo'] = resto
        return d
    if low.startswith('esquina'):
        d['tipo'] = 'esquina'; return d
    # 004 v4 (4-nov-2026): «parte 1 30 % alquiler» = una parte rayada dentro del tramo 1, de su
    # principio al 30 % del todo, con su raya roja y su rótulo dentro; «sello REFERENCIAS, NO REGLAS FIJAS» = grande,
    # todo encendido y un sello rojo que cae encima de la ventana (se va al encogerse)
    m = re.match(r'^parte\s+(\d+)\s+(\d+(?:[.,]\d+)?)\s*%?\s*(.*)$', t, re.S | re.I)
    if m:
        d.update({'tipo': 'parte', 'tramo': int(m.group(1)) - 1, 'p': float(m.group(2).replace(',', '.')), 'nombre': m.group(3).strip(' ·:-–,')})
        d['pc'] = ('%g' % d['p']).replace('.', ',') + ' %'
        return d
    if low.startswith('sello'):
        d['tipo'] = 'sello'; d['texto'] = t[len('sello'):].strip(' ·:-–,'); return d
    m = re.match(r'^(mira|anade)\s+(\d+)\s*(.*)$', low, re.S)
    if m:
        d['tipo'] = m.group(1); d['tramo'] = int(m.group(2)) - 1
        resto = t[m.start(3):]
        if d['tipo'] == 'mira':
            d['duda'] = '?' in resto
        else:
            resto, d['cosas'] = _dibujos(resto)
            if '=' in resto: d['nombre'] = resto.split('=', 1)[1].strip(' ·:-–,')
        return d
    m = re.match(r'^(~)?\s*(\d+(?:[.,]\d+)?)(?:\s*(?:-|–|a|al)\s*(\d+(?:[.,]\d+)?))?\s*%?\s*(.*)$', t, re.S)
    if not m:
        sys.exit('QUESITO (fila %d): no entiendo «%s». Mira motor/quesito.py: grande · 50 %% lo básico (casa, carro) · mira 1 · añade 1 (recibo) · esquina' % (n_fila, texto))
    aprox, a, b, resto = m.groups()
    a = float(a.replace(',', '.')); b = float(b.replace(',', '.')) if b else a
    resto, cosas = _dibujos(resto)
    nombre = resto.strip(' ·:-–,')
    fmt = lambda x: ('%g' % x).replace('.', ',')
    d.update({'tipo': 'llena', 'a': a, 'b': b, 'pc': ('~' if aprox else '') + fmt(a) + ('-' + fmt(b) if b != a else '') + ' %',
              'nombre': nombre, 'cosas': cosas})
    return d


def nombres_dibujos(plantilla):
    """Los nombres de PIX y PIXART que hay en index.plantilla.html (las líneas «  nombre: [ …»)."""
    try: txt = open(plantilla, encoding='utf-8').read()
    except OSError: return None
    return set(re.findall(r'^\s{8,}(\w+): \[', txt, re.M))


def plan(filas, palabras_voz, plantilla=None):
    """filas: las de preparar.py (con 'quesito', 'n', 'bs', 'be', 'vs', 've', 'i0', 'i1', 'voz').
    palabras_voz: lista de textos de cada palabra (índice global). -> dict para datos-reel.js, o None si no hay marcas."""
    marcas = []
    for f in filas:
        if f.get('quesito'): marcas.append((f, lee(f['quesito'], f['n'])))
    if not marcas: return None
    tramos, todo = [], None
    for f, d in marcas:
        if d['tipo'] == 'llena':
            clave = (d['a'], norm(d['nombre']))
            j = next((k for k, t in enumerate(tramos) if (t['a'], norm(t['nombre'])) == clave), None)
            if j is None:
                tramos.append({'a': d['a'], 'b': d['b'], 'pc': d['pc'], 'nombre': d['nombre'], 'cosas': list(d['cosas']), 'fuente': d.get('fuente')})
                j = len(tramos) - 1
            d['tramo'] = j
        if d.get('todo') and not todo: todo = d['todo']
    for f, d in marcas:
        if d['tipo'] in ('mira', 'anade', 'parte') and not 0 <= d['tramo'] < len(tramos):
            sys.exit('QUESITO (fila %d): «%s» habla del tramo %d y solo hay %d (se cuentan en el orden en que se rellenan).' % (f['n'], d['crudo'], d['tramo'] + 1, len(tramos)))
        if d['tipo'] == 'anade': tramos[d['tramo']].setdefault('extra', []).extend(d['cosas'])
    suma = sum(t['a'] for t in tramos)
    if suma > 100.001:
        sys.exit('QUESITO: los tramos suman %g %% (con el número bajo de cada uno). Tiene que ser 100 o menos: lo que falte se queda en gris.' % suma)
    # dibujos que no existen: aviso (en pantalla salen como una etiqueta con su nombre)
    conocidos = nombres_dibujos(plantilla) if plantilla else None
    if conocidos:
        for t in tramos:
            for n, _ in t['cosas'] + t.get('extra', []):
                if n not in conocidos: print('  AVISO QUESITO: no hay dibujo «%s» en PIX ni PIXART; sale como etiqueta. Dibújalo en index.plantilla.html o cambia el nombre.' % n)
    # la palabra en la que se rellena (índice global en las palabras de la voz)
    def busca(f, objetivo, prefijo=False):
        k = norm(objetivo)
        if not k: return None
        for i in range(f['i0'], f['i1'] + 1):
            w = norm(palabras_voz[i])
            if w == k or (prefijo and len(k) >= 4 and w.startswith(k)): return i
        return None
    out = []
    for f, d in marcas:
        m = {'fila': f['n'], 'tipo': d['tipo'], 's': f['bs'], 'e': f['be'], 'vs': f['vs'], 've': f['ve'], 'i0': f['i0'], 'i1': f['i1']}
        for k in ('tramo', 'duda', 'fuente', 'nombre', 'p', 'pc', 'texto'):
            if k in d: m[k] = d[k]
        if d['tipo'] == 'anade': m['cosas'] = d['cosas']
        i = None
        if d.get('ancla'):
            i = busca(f, d['ancla'], True)
            if i is None: print('  AVISO QUESITO fila %d: la palabra @%s no se dice en la fila; uso la de por defecto.' % (f['n'], d['ancla']))
        if i is None and d['tipo'] == 'parte':
            i = busca(f, palabra_numero(d['p']), True)
        if i is None and d['tipo'] == 'llena':
            i = busca(f, palabra_numero(d['a']), True)
            if i is None:   # la primera palabra de la fila que sea del nombre del tramo («básicos» vale por «básico»)
                cand = [x for x in (busca(f, w, True) for w in re.findall(r'\w+', d['nombre']) if len(norm(w)) >= 4) if x is not None]
                if cand: i = min(cand)
        if i is not None: m['ancla'] = i
        # 003 (QA 4-nov): con @palabra explícita, la ventana no se pone grande al empezar la fila sino justo antes de esa
        # palabra (en el hook se ve primero la calculadora con SUELDO NETO × 0,6; en las deudas, la cruz roja)
        if d.get('ancla') and i is not None and d['tipo'] in ('llena', 'anade'): m['espera'] = True
        out.append(m)
    return {'tramos': tramos, 'marcas': out, 'todo': todo}


def informe(Q):
    if not Q: return
    print('quesito: %d tramos (%s) | %d marcas: %s' % (len(Q['tramos']), ', '.join('%s %s' % (t['pc'], t['nombre']) for t in Q['tramos']),
          len(Q['marcas']), ', '.join('fila %d %s' % (m['fila'], m['tipo']) for m in Q['marcas'])))
