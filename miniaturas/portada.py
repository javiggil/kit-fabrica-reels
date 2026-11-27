#!/usr/bin/env python3
"""
MOTOR DE MINIATURAS · portada de un Reel (1080 x 1920, JPG de 10 MB como mucho), con los personajes, el fondo, el aviso
legal y el estilo de la cuenta.

  python3 miniaturas/portada.py --cuenta <nombre | cuenta.yaml> <guion.md | carpeta del proyecto> --salida portada.jpg
                                [--estilo A|B|C] [--texto "..."] [--cara borde] [--dry-run] [--conservar]

- Estilo: --estilo, si no el de la cuenta (cuenta.yaml → portada.estilo) y si no el «elegido» de estilo.json.
- El texto: --texto (lo normal: lo escribe el motor de la fábrica, 3-6 palabras que den ganas de tocar); si no, el TEXTO de
  la fila del HOOK del guion, acortado a 3-6 palabras (acortar()). Va en mayúsculas.
- La palabra resaltada (A y B): la cifra; si no hay, la palabra clave (la de COMENTA) si sale en el texto; y si tampoco,
  la última palabra con contenido.
- Personajes: los de la cuenta, por su papel (explica | contrapunto); con uno solo, ese en todos los papeles (el estilo B
  con un personaje usa su variante «personajes_solo»: el personaje y la pizarra). El centro y el tamaño de su cara salen de
  su rig.json («cara»; ver personajes/CONTRATO.md).
- Monta una obra de HyperFrames en miniaturas/.obra/ con plantilla/portada.html, el fondo de la cuenta (plantillas/fondos/),
  los .js del rig de cada personaje COPIADOS TAL CUAL de su carpeta y las fuentes; saca el fotograma con `hyperframes
  snapshot` y lo pasa a JPG.
- Comprueba: tamaño (<= 10 MB) y medida (1080 x 1920), que el texto y la cara de cada personaje caen en la zona que se ve en
  la cuadrícula del perfil (recorte 4:5), que ninguna cara pisa el texto y el contraste real de cada caja de texto.
- Al final imprime una línea JSON con el resultado (la lee la fábrica). Sale con 1 si algo no pasa.
"""
import argparse, glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)                                   # el repo de la fábrica
MOTOR = os.path.join(RAIZ, 'plantillas', 'dupla', 'motor')    # gsap, dupla.js y fuentes (los mismos de los vídeos)
CONFIG_BASE = os.path.join(RAIZ, 'plantillas', 'dupla', 'config.base.json')
sys.path.insert(0, os.path.join(RAIZ, 'personajes'))
import fabrica_personajes as FP  # noqa: E402
HF = [shutil.which('npx') or 'npx', '--yes', 'hyperframes@0.8.142']
ANCHO, ALTO = 1080, 1920
MAX_BYTES = 10 * 1024 * 1024
# lo del motor que necesita la portada (los rigs vienen de la carpeta de cada personaje, tal cual)
DEL_MOTOR = ['gsap.min.js', 'dupla.js']
FUENTES = ['plexmono-500-latin.woff2', 'plexmono-700-latin.woff2', 'silkscreen-700-latin.woff2', 'vt323-latin.woff2']

# métricas (em) de las fuentes, medidas con fontTools: avance, y dónde caen las mayúsculas (con tildes) con line-height 1
PLEX = {'avance': 0.6, 'arriba': 0.0, 'abajo': 0.875}
VT323 = {'avance': 0.4, 'arriba': 0.1, 'abajo': 0.8}
PASO = 1.12          # salto de línea (em) en Plex
PASO_VT = 0.86       # salto de línea (em) en VT323
CLAVE_EM = 0.3       # relleno de la palabra clave invertida (0,15 em a cada lado)


# ---------------------------------------------------------------------------------------------------- el texto
CORTE = set('CON PARA SIN SEGÚN'.split())
VACIAS = set('A AL CON DE DEL EL EN LA LAS LO LOS O PARA POR QUE SIN SU SUS TU TUS UN UNA Y Y/O SEGÚN'.split())
# palabras sin fuerza para el resaltado (además de las vacías): pronombres átonos, nexos y el verbo ser/estar/haber
PEGADAS = VACIAS | set('ME TE SE NOS OS LE LES MI MIS NI'.split())   # no deben quedarse al final de una línea
SIN_FUERZA = VACIAS | set('ME TE SE NOS OS LE LES MI MIS NI PERO SI NO MÁS MUY YA ES SON ESTÁ ESTÁN HAY HA HE QUÉ CÓMO E U'.split())


def palabras_de(t):
    return [w for w in t.split() if any(c.isalnum() for c in w)]


def normaliza(t):
    return re.sub(r'\s+', ' ', (t or '').replace(' ', ' ')).strip().strip('"“”«»').strip()


def acortar(texto, maxp=6):
    """Deja el texto del gancho en 6 palabras como mucho, siempre igual para la misma entrada.
    1) quita la numeración del principio («1 · BÁSICO…» → «BÁSICO…»); 2) si sobra, se queda con el primer tramo entre
    «·» o «:» que tenga de 2 a 6 palabras; 3) si no, corta en 6 palabras y quita las vacías del final («de», «sin»…).
    Cierra la interrogación si la abrió."""
    t = normaliza(texto)
    t = re.sub(r'^\d+\s*·\s*', '', t)
    if len(palabras_de(t)) > maxp:
        tramos = [s.strip() for s in re.split(r'\s*[·:,]\s+', t) if s.strip()]
        bueno = next((s for s in tramos if 2 <= len(palabras_de(s)) <= maxp), None)
        if bueno:
            t = bueno
        else:
            out, n = [], 0
            for w in t.split():
                if any(c.isalnum() for c in w):
                    if n == maxp:
                        break
                    n += 1
                out.append(w)
            while len(out) > 1 and (out[-1].upper().strip('¿?¡!,.') in VACIAS or not any(c.isalnum() for c in out[-1])):
                out.pop()
            # cortado a medias, no se queda colgando un complemento («… PRONTO SIN ESPERAR»): se corta antes de la
            # última preposición si quedan al menos 3 palabras
            for i in range(len(out) - 1, 2, -1):
                if out[i].upper() in CORTE and len(palabras_de(' '.join(out[:i]))) >= 3:
                    out = out[:i]; break
            t = ' '.join(out)
    t = t.strip(' ·:,;')
    if '¿' in t and not t.endswith('?'):
        t = t.rstrip('.') + '?'
    return t


NUM = re.compile(r'(?:(?<![\w.,])[×+~−-]\s?)?\d[\d.,]*(?:[-–]\d[\d.,]*)?(?:\s?(?:%|€|\$|M€|M\$|k))?')   # con rangos: 300.000-500.000 $


def cifra_de(t):
    """La cifra del texto (la más larga, con su × o su %): la que hace de héroe en el estilo C y se marca en A y B."""
    # una cifra suelta de una letra («1 BELLOTA», «2 COSAS») no hace de héroe: es un número de lista, no el dato
    ms = [m for m in NUM.finditer(t) if len(m.group(0).replace(' ', '')) >= 2]
    if not ms:
        return None
    m = max(ms, key=lambda m: (len(m.group(0).strip()), -m.start()))
    return m.start(), m.start() + len(m.group(0).rstrip())


def sin_tildes(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn').upper()


def unidades(t, palabra=None):
    """Parte el texto en trozos que no se pueden cortar: los símbolos sueltos van con su vecino («×» con la cifra de
    después; «·», «↑», «%», «?» con la palabra de antes). Marca como clave la palabra con más fuerza: la cifra; si no
    hay, la palabra clave (la de COMENTA) si sale en el texto; y si tampoco, la última palabra con contenido."""
    toks, pos = [], 0
    for w in t.split(' '):
        toks.append([w, pos, pos + len(w)]); pos += len(w) + 1
    us = []
    pega = None
    for i, (w, a, b) in enumerate(toks):
        solo_simbolo = not any(c.isalnum() for c in w)
        if pega is not None:
            w2 = pega[0] + ' ' + w; us.append([w2, pega[1], b]); pega = None; continue
        if solo_simbolo and w in ('×', '+', '~', '=', '¿', '¡', '−', '-', '→') and i + 1 < len(toks):
            pega = [w, a]; continue
        if solo_simbolo and us:
            us[-1][0] += ' ' + w; us[-1][2] = b; continue
        us.append([w, a, b])
    if pega is not None:
        us.append([pega[0], pega[1], pega[1] + len(pega[0])])
    c = cifra_de(t)
    if c:
        clave = [c[0] < b and a < c[1] for (w, a, b) in us]
    else:
        clave = [False] * len(us)
        k = None
        if palabra:
            for i, (w, a, b) in enumerate(us):
                if sin_tildes(palabra) in sin_tildes(w):
                    k = i; break
        if k is None and us:
            limpia = lambda w: re.sub(r'[^\wÁÉÍÓÚÜÑáéíóúüñ]', '', w).upper()
            con = [i for i, (w, a, b) in enumerate(us) if limpia(w) and limpia(w) not in SIN_FUERZA and len(limpia(w)) >= 2]
            k = con[-1] if con else len(us) - 1
        if k is not None:
            clave[k] = True
    # juntar claves seguidas en un solo trozo («× 300» ya va junto; «40.641 M€» también)
    out = []
    for (w, a, b), k in zip(us, clave):
        if out and k and out[-1][1]:
            out[-1][0] += ' ' + w
        else:
            out.append([w, k])
    # un rango largo («300.000-500.000 $») se puede partir después del guion
    res = []
    for w, k in out:
        m = re.match(r'^(.*\d[-–])(\d.*)$', w)
        res += [(m.group(1), k), (m.group(2), k)] if m else [(w, k)]
    return res


def ancho_em(linea, met=PLEX):
    letras = sum(len(w) for w, _ in linea) + max(0, len(linea) - 1)
    return letras * met['avance'] + CLAVE_EM * sum(1 for _, k in linea if k)


def particiones(us, n):
    """Todas las formas de partir us en n líneas seguidas (hay pocas palabras: fuerza bruta)."""
    if n == 1:
        yield [us]; return
    for i in range(1, len(us) - n + 2):
        for resto in particiones(us[i:], n - 1):
            yield [us[:i]] + resto


class NoCabe(Exception):
    pass


def maqueta(us, ancho, alto, tam, max_lineas, met=PLEX, paso=PASO):
    """La letra más grande con la que el texto cabe en ancho x alto en max_lineas; con las líneas equilibradas."""
    mejor = None
    for n in range(1, min(max_lineas, len(us)) + 1):
        for part in particiones(us, n):
            em = max(ancho_em(l, met) for l in part)
            alto_em = (n - 1) * paso + (met['abajo'] - met['arriba'] if met is VT323 else 1.0)
            fs = min(tam[1], ancho / em, alto / alto_em)
            # una línea más tiene que ganar algo de letra (3 % por línea), y una línea con una sola palabra de una o dos
            # letras («¿A», «1») se lee mal: se castiga
            huerfana = n > 1 and any(len(l) == 1 and len(l[0][0].replace(' ', '')) <= 2 for l in part)
            # una línea que acaba en una palabra que va pegada a la siguiente («NADIE TE / CUENTA», «DA PARA / ESTO?») corta
            # la frase por donde no se respira: se castiga un 22 % por cada una
            colgando = sum(1 for l in part[:-1] if re.sub(r'[^\wÁÉÍÓÚÜÑ]', '', l[-1][0].upper()) in PEGADAS)
            nota = fs * 0.97 ** (n - 1) * (0.8 if huerfana else 1) * 0.78 ** colgando
            clave = (round(nota, 1), -n, -em)
            if mejor is None or clave > mejor[0]:
                mejor = (clave, fs, part)
    _, fs, part = mejor
    fs = int(fs)
    if fs < tam[0]:
        raise NoCabe('El texto no cabe ni a %d px' % tam[0])
    return fs, part


# ---------------------------------------------------------------------------------------------------- el guion
def lee_guion(ruta):
    """De un guion o de la carpeta de un proyecto: TEXTO, PLANO y CARA de la fila del HOOK y la palabra de COMENTA."""
    proyecto = None
    if os.path.isdir(ruta):
        proyecto = ruta
        ruta = os.path.join(ruta, 'guion', 'guion.md')
    md = open(ruta, encoding='utf-8').read()
    hook = md.split('## HOOK', 1)[1] if '## HOOK' in md else md
    filas = [l for l in hook.splitlines() if l.startswith('|') and not re.match(r'^\|\s*(VOZ\s*\||-)', l)]
    fila = filas[0] if filas else ''
    texto = re.search(r'TEXTO:\s*"([^"]+)"', fila)
    plano = re.search(r'PLANO:\s*(los dos|\w+)', fila)
    cara = re.search(r'CARA:\s*([a-záéíóú]+)', fila)
    # la palabra de COMENTA: la del reel montado (datos-reel.js), si no la de la ficha del guion, y si no la de config.json
    palabra = None
    dr = os.path.join(proyecto, 'datos-reel.js') if proyecto else None
    if dr and os.path.exists(dr):
        m = re.search(r'"keyword":\s*"([^"]+)"', open(dr, encoding='utf-8').read())
        palabra = m.group(1) if m else None
    if not palabra:
        m = re.search(r'Palabra de COMENTA:\**\s*([A-ZÁÉÍÓÚÑÜ]+)', md)
        palabra = m.group(1) if m else None
    if not palabra and proyecto and os.path.exists(os.path.join(proyecto, 'config.json')):
        palabra = json.load(open(os.path.join(proyecto, 'config.json'), encoding='utf-8')).get('keyword')
    return {'guion': ruta, 'texto': texto.group(1) if texto else None, 'plano': plano.group(1) if plano else None,
            'cara': cara.group(1) if cara else None, 'palabra': palabra}


# ---------------------------------------------------------------------------------------------------- la maqueta por estilo
def lineas_en(part, fs, x0, y0, ancho, alinea, met=PLEX, paso=PASO, fuente='plex', color=None):
    out, rects = [], []
    # el «·» que separa dos ideas sobra al final de una línea: el salto ya separa
    part = [l[:-1] + [(re.sub(r'\s*·$', '', l[-1][0]), l[-1][1])] for l in part]
    for i, l in enumerate(part):
        w = ancho_em(l, met) * fs
        x = x0 + (ancho - w) / 2 if alinea == 'centro' else x0
        y = y0 + i * paso * fs
        trozos = []
        for j, (t, k) in enumerate(l):
            if k:   # la caja azul, solo sobre la cifra o la palabra: «¿», «:», «,» y «?» quedan fuera
                m = re.match(r'^([¿¡]?)(.*?)([\s:,;.·?!]*)$', t)
                for parte, kk in ((m.group(1), False), (m.group(2), True), (m.group(3), False)):
                    if parte:
                        trozos.append({'t': parte, 'clave': kk})
            else:
                trozos.append({'t': t, 'clave': k})
            if j < len(l) - 1 and not re.search(r'\d[-–]$', t):   # el rango partido, junto si cabe en la línea
                trozos.append({'t': ' ', 'clave': False})
        d = {'x': round(x, 1), 'y': round(y, 1), 'tam': fs, 'fuente': fuente, 'trozos': trozos}
        if color:
            d['color'] = color
        out.append(d)
        rects.append([x, y + met['arriba'] * fs, w, (met['abajo'] - met['arriba']) * fs])
    return out, rects


def une(rects):
    x0 = min(r[0] for r in rects); y0 = min(r[1] for r in rects)
    x1 = max(r[0] + r[2] for r in rects); y1 = max(r[1] + r[3] for r in rects)
    return [x0, y0, x1 - x0, y1 - y0]


def cabe_vt323(t):
    # los signos que VT323 no tiene (o dibuja mal, como el «×») los pinta la página en Plex a 2/3, con el mismo avance
    return True


def construye(estilo, E, texto, palabra):
    """Devuelve (datos para la página, cajas de texto a comprobar)."""
    T = E['texto']
    datos = {'cajas': [], 'lineas': [], 'heroe': []}
    textos = []                                    # [rect, nombre] de cada zona de texto
    if T['tipo'] == 'cartel':                      # A
        px, py = T['relleno']
        us = unidades(texto, palabra)
        fs, part = maqueta(us, T['ancho_max'] - 2 * px, T['alto_max'] - 2 * py, T['tam'], T['max_lineas'])
        w = max(ancho_em(l) for l in part) * fs + 2 * px
        h = ((len(part) - 1) * PASO + 1.0) * fs + 2 * py
        x = (ANCHO - w) / 2
        caja = [round(x), T['arriba'], round(w), round(h)]
        datos['cajas'].append({'tipo': 'cartel', 'r': caja})
        L, _ = lineas_en(part, fs, x + px, T['arriba'] + py, w - 2 * px, 'izquierda' if T['alinea'] == 'izquierda' else 'centro')
        datos['lineas'] += L
        textos.append([caja, 'cartel'])
    elif T['tipo'] == 'ventana':                   # B
        px, py = T['relleno']
        borde, tit = 12, 76 + 8
        us = unidades(texto, palabra)
        ancho_cuerpo = T['ancho'] - 2 * borde
        fs, part = maqueta(us, ancho_cuerpo - 2 * px, T['alto_max'] - tit - 2 * borde - 2 * py, T['tam'], T['max_lineas'])
        alto_txt = ((len(part) - 1) * PASO + 1.0) * fs
        h_cuerpo = alto_txt + 2 * py
        x = (ANCHO - T['ancho']) / 2
        ventana = [round(x), T['arriba'], T['ancho'], round(h_cuerpo + tit + 2 * borde)]
        cuerpo = [round(x + borde), round(T['arriba'] + borde + tit), round(ancho_cuerpo), round(h_cuerpo)]
        datos['cajas'].append({'tipo': 'ventana', 'r': ventana, 'cuerpo': cuerpo, 'titulo': T.get('titulo', '')})
        L, _ = lineas_en(part, fs, cuerpo[0] + px, cuerpo[1] + py, ancho_cuerpo - 2 * px, 'centro')
        datos['lineas'] += L
        textos.append([cuerpo, 'pizarra'])
    else:                                          # C
        H, Pd = T['heroe'], T['pildora']
        # sacar la cifra de una pregunta la rompe («¿1 MILLÓN A LOS …?»): entonces el héroe es la pregunta entera
        c = cifra_de(texto) if '¿' not in texto else None
        if c:
            heroe = texto[c[0]:c[1]].strip()
            resto = normaliza(texto[:c[0]] + ' ' + texto[c[1]:]).strip(' ·:,;=')
        else:
            heroe, resto = texto, ''
        arriba = T['arriba']
        # la píldora va donde iba el resto en la frase: delante de la cifra, arriba; detrás («300.000 $ AL AÑO»), debajo
        debajo = bool(c) and not texto[:c[0]].strip()
        pild = None
        if resto:
            px, py = Pd['relleno']
            us = [(w, False) for w, _ in unidades(resto)]   # en la píldora no se marca nada: la clave es el héroe
            fs, part = maqueta(us, Pd['ancho_max'] - 2 * px, 400, Pd['tam'], Pd['max_lineas'])
            w = max(ancho_em(l) for l in part) * fs + 2 * px
            h = ((len(part) - 1) * PASO + 1.0) * fs + 2 * py - 0.12 * fs
            pild = (fs, part, w, h, px, py)

        def pon_pildora(y):
            fs, part, w, h, px, py = pild
            x = (ANCHO - w) / 2
            caja = [round(x), round(y), round(w), round(h)]
            datos['cajas'].append({'tipo': 'pildora', 'r': caja})
            L, _ = lineas_en(part, fs, x + px, y + py, w - 2 * px, 'centro')
            datos['lineas'] += L
            textos.append([caja, 'pildora'])
            return caja[1] + caja[3]

        if pild and not debajo:
            arriba = pon_pildora(arriba) + 40
        met = VT323 if cabe_vt323(heroe) else PLEX
        paso = PASO_VT if met is VT323 else PASO
        fuente = 'terminal' if met is VT323 else 'plex'
        heroe = re.sub(r'([×+~−-])\s+(?=\d)', r'\1', heroe)   # «× 300» → «×300»: en gigante, el hueco se come la cifra
        heroe = re.sub(r'(\d)\s+(?=[%€$])', r'\1', heroe)     # «90 %» → «90%»: lo mismo con el signo de detrás
        us = [(w, False) for w, _ in unidades(heroe)]
        tam_max = H['tam_max'] if c else H['tam_max_texto']
        reserva = (pild[3] + 40) if (pild and debajo) else 0
        alto_disp = min(H['alto_max'], 1180 - arriba - reserva)
        fs, part = maqueta(us, H['ancho_max'] - 2 * H['sombra'], alto_disp, [60, tam_max], H['max_lineas'] if not c else 2, met, paso)
        alto = ((len(part) - 1) * paso + (met['abajo'] - met['arriba'])) * fs
        y_tinta = max(arriba, H['centro_y'] - (alto + reserva) / 2)   # arriba de la tinta visible
        y0 = y_tinta - met['arriba'] * fs
        L, rects = lineas_en(part, fs, 0, y0, ANCHO, 'centro', met, paso, fuente)
        # contorno y sombra en proporción a la letra (a 140 px, los 14 de contorno la emborronan)
        trazo, sombra = round(min(H['trazo'], fs * 0.035)), round(min(H['sombra'], fs * 0.04))
        for l in L:
            datos['heroe'].append({'t': ''.join(t['t'] for t in l['trozos']), 'x': l['x'], 'y': l['y'], 'tam': fs, 'fuente': fuente,
                                   'trazo': trazo, 'sombra': sombra})
        r = une(rects)
        textos.append([[r[0] - trazo, r[1] - trazo, r[2] + 2 * trazo + sombra, r[3] + 2 * trazo + sombra], 'heroe'])
        if pild and debajo:
            pon_pildora(r[1] + r[3] + sombra + 40)
    return datos, textos


def personajes(E, pjs, cara=None):
    """Los personajes del estilo, resueltos con los de la cuenta por papel; con uno solo, la variante «personajes_solo»."""
    lista = E.get('personajes_solo') if len(pjs) == 1 and E.get('personajes_solo') else E['personajes']
    out, caras = [], []
    for p in lista:
        pj = FP.por_papel(pjs, p.get('papel', 'explica'))
        expresion = p['expresion']
        if cara and (len(lista) == 1 or p.get('papel') == 'explica'):
            expresion = cara
        c = pj['rig'].get('cara') or FP.RIG_DEFECTO['cara']
        out.append({'quien': pj['hueco'], 'espejo': FP.espejo(pj, p.get('lado', 'derecha')), 'escala': p['escala'], 'ancla': c['centro'],
                    'pantalla': p['cara_en'], 'gesto': p['gesto'], 'expresion': expresion, 'id': pj['id']})
        hw, hh = c['medio'][0] * p['escala'], c['medio'][1] * p['escala']
        caras.append([[p['cara_en'][0] - hw, p['cara_en'][1] - hh, 2 * hw, 2 * hh], 'cara ' + pj['nombre']])
    return out, caras


# ---------------------------------------------------------------------------------------------------- paleta
def paleta(C, fondo_cfg):
    """La de los vídeos de la cuenta: la base, la del fondo y la de cuenta.yaml (estilo.colores), en ese orden."""
    c = {k: v for k, v in json.load(open(CONFIG_BASE, encoding='utf-8'))['colores'].items() if not k.startswith('_')}
    c.update({k: v for k, v in (fondo_cfg.get('colores') or {}).items() if not k.startswith('_')})
    c.update((C.get('estilo') or {}).get('colores') or {})
    hexrgb = lambda h: ', '.join(str(int(h.lstrip('#')[i:i + 2], 16)) for i in (0, 2, 4))
    v = {k: c[k] for k in ('fondo', 'papel', 'tinta', 'acento', 'apoyo1', 'apoyo2', 'apoyo3')}
    v.update({'bisel': '#ffffff', 'gris-claro': '#dfdfdf', 'gris-osc': '#808080', 'gris-sombra': '#404040', 'carpeta': '#f4c430',
              'verde': '#6cc06f', 'verde-osc': '#2f7d3a', 'piel': '#f3cfae', 'celeste': '#8fd3f0', 'traje': '#3a3947', 'acento-2': '#2a6fd6'})
    css = ':root { ' + ' '.join('--%s: %s;' % kv for kv in v.items()) + ' --tinta-rgb: %s; }' % hexrgb(v['tinta'])
    return css


# ---------------------------------------------------------------------------------------------------- render
def obra(datos, C, pjs, fondo_dir):
    os.makedirs(os.path.join(AQUI, '.obra'), exist_ok=True)
    d = tempfile.mkdtemp(prefix='portada-', dir=os.path.join(AQUI, '.obra'))
    fcfg = json.load(open(os.path.join(fondo_dir, 'fondo.json'), encoding='utf-8')) if os.path.exists(os.path.join(fondo_dir, 'fondo.json')) else {}
    datos['fondo'] = dict({k: v for k, v in (fcfg.get('parametros') or {}).items() if not k.startswith('_')}, **((C.get('estilo') or {}).get('fondo_ajustes') or {}))
    datos['aviso'] = C.get('aviso_legal', '')
    salen = {p['quien'] for p in datos['personajes']}
    datos['barra'] = [{'hueco': p['hueco'], 'nombre': p['nombre'], 'on': p['hueco'] in salen} for p in pjs]
    scripts = []
    scripts.append('<script src="dupla.js"></script>')   # el plan de una fila de cada personaje usa Dupla.para
    for p in pjs:
        dd = os.path.join(d, 'pj', p['id']); os.makedirs(dd)
        scripts.append('<script>window.__fabricaAntes();</script>')
        for f in p['rig']['archivos_abs']:
            shutil.copy2(f, os.path.join(dd, os.path.basename(f)))
            scripts.append('<script src="pj/%s/%s"></script>' % (p['id'], os.path.basename(f)))
        scripts.append('<script>window.__fabricaCaptura(%s, %s);</script>' % (json.dumps(p['hueco']), json.dumps(p['rig'].get('global'))))
        if p['rig'].get('pix_abs'):
            shutil.copy2(p['rig']['pix_abs'], os.path.join(dd, 'pix.js'))
            scripts.append('<script src="pj/%s/pix.js"></script><script>window.__fabricaPix(%s);</script>' % (p['id'], json.dumps(p['hueco'])))
    html = open(os.path.join(AQUI, 'plantilla', 'portada.html'), encoding='utf-8').read()
    html = html.replace('/*PALETA*/', paleta(C, fcfg)).replace('<!--RIGS-->', '\n    '.join(scripts)).replace('__LANG__', (C.get('idioma') or 'es')[:2])
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(html)
    open(os.path.join(d, 'datos-portada.js'), 'w', encoding='utf-8').write('window.PORTADA = %s;\n' % json.dumps(datos, ensure_ascii=False))
    for f in DEL_MOTOR:
        shutil.copy2(os.path.join(MOTOR, f), os.path.join(d, f))
    shutil.copy2(os.path.join(fondo_dir, 'fondo.js'), os.path.join(d, 'fondo.js'))
    os.makedirs(os.path.join(d, 'fuentes'))
    for f in FUENTES:
        shutil.copy2(os.path.join(MOTOR, 'fuentes', f), os.path.join(d, 'fuentes', f))
    return d


def foto(d):
    """El fotograma con `hyperframes snapshot` (el de las comprobaciones de los vídeos), en t = 1 s."""
    snap = os.path.join(d, 'snap')
    cmd = HF + ['snapshot', d, '--at', '1', '--no-end', '-o', snap, '--describe', 'false', '--no-browser-gpu', '--timeout', '15000']
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    pngs = sorted(glob.glob(os.path.join(snap, '*.png')))
    if r.returncode != 0 or not pngs:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
        raise SystemExit('hyperframes snapshot no ha dado imagen (obra en %s)' % d)
    return pngs[0]


def a_jpg(png, salida):
    from PIL import Image
    im = Image.open(png).convert('RGB')
    if im.size != (ANCHO, ALTO):
        im = im.resize((ANCHO, ALTO), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(salida)) or '.', exist_ok=True)
    for q in (92, 88, 82, 75, 65):
        im.save(salida, 'JPEG', quality=q, optimize=True, progressive=True, subsampling=0 if q >= 88 else 2)
        if os.path.getsize(salida) <= MAX_BYTES:
            return q
    raise SystemExit('La portada pasa de 10 MB incluso a calidad 65')


# ---------------------------------------------------------------------------------------------------- comprobaciones
def lum(rgb):
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contraste_real(im, r):
    """Contraste WCAG entre el 5 % más oscuro y el 5 % más claro de la caja (texto contra su fondo)."""
    x, y, w, h = [int(round(v)) for v in r]
    caja = im.crop((max(0, x), max(0, y), min(ANCHO, x + w), min(ALTO, y + h))).convert('RGB')
    caja.thumbnail((300, 300))
    ls = sorted(lum(p) for p in caja.getdata())
    if not ls:
        return 0
    n = max(1, len(ls) // 20)
    osc = sum(ls[:n]) / n; cla = sum(ls[-n:]) / n
    return (cla + 0.05) / (osc + 0.05)


def dentro(r, Z):
    return r[0] >= Z['x'][0] and r[0] + r[2] <= Z['x'][1] and r[1] >= Z['y'][0] and r[1] + r[3] <= Z['y'][1]


def pisa(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def comprueba(salida, textos, caras, G):
    from PIL import Image
    fallos, avisos = [], []
    im = Image.open(salida)
    if im.size != (ANCHO, ALTO):
        fallos.append('mide %dx%d' % im.size)
    tam = os.path.getsize(salida)
    if tam > MAX_BYTES:
        fallos.append('pesa %d bytes (> 10 MB)' % tam)
    Z = G['zona_segura']
    for r, n in textos + caras:
        if not dentro(r, Z):
            fallos.append('%s fuera de la zona del recorte 4:5 (%s)' % (n, [round(v) for v in r]))
    for rc, nc in caras:
        for rt, nt in textos:
            if pisa(rc, rt):
                fallos.append('%s pisa el texto (%s)' % (nc, nt))
    contrastes = {}
    for r, n in textos:
        c = contraste_real(im, r)
        contrastes[n] = round(c, 1)
        if c < G.get('contraste_minimo', 3.0):
            fallos.append('poco contraste en %s (%.1f)' % (n, c))
    return {'bytes': tam, 'contraste': contrastes, 'fallos': fallos, 'avisos': avisos}


# ---------------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description='Portada de Reel (1080 x 1920) con los personajes y el estilo de la cuenta')
    ap.add_argument('--cuenta', help='nombre de la cuenta (cuentas/<nombre>/cuenta.yaml) o ruta de su cuenta.yaml; si no, FABRICA_CUENTA')
    ap.add_argument('entrada', help='guion .md o carpeta de un proyecto (proyectos/NNN-slug)')
    ap.add_argument('--estilo', choices=['A', 'B', 'C'], help='por defecto, el de la cuenta (portada.estilo) o el «elegido» de estilo.json')
    ap.add_argument('--texto', help='texto de la portada (si no, el TEXTO de la fila del HOOK, acortado)')
    ap.add_argument('--palabra', help='la palabra de COMENTA del reel (si no, la del proyecto o la del guion)')
    ap.add_argument('--cara', help='expresión del que explica (o del único personaje): borde, listo, asombro…')
    ap.add_argument('--dry-run', action='store_true', help='maqueta y comprueba lo que se pueda sin renderizar (no escribe el JPG)')
    ap.add_argument('--salida', required=True, help='ruta del .jpg')
    ap.add_argument('--conservar', action='store_true', help='no borrar la obra de HyperFrames (para depurar)')
    a = ap.parse_args()

    G = json.load(open(os.path.join(AQUI, 'estilo.json'), encoding='utf-8'))
    try:
        C = FP.carga_cuenta(a.cuenta, RAIZ)
        pjs = FP.personajes_de(C)
    except FP.ErrorCuenta as e:
        raise SystemExit(str(e))
    estilo = a.estilo or (C.get('portada') or {}).get('estilo') or G['elegido']
    fondo = (C.get('estilo') or {}).get('fondo') or 'prado-win98'
    fondo_dir = os.path.join(RAIZ, 'plantillas', 'fondos', fondo)
    if not os.path.isdir(fondo_dir):
        raise SystemExit('El fondo «%s» de la cuenta no existe en plantillas/fondos/' % fondo)
    E = G['estilos'][estilo]
    info = lee_guion(a.entrada)
    if a.palabra:
        info['palabra'] = a.palabra
    texto = normaliza(a.texto) if a.texto else (acortar(info['texto'], G['texto']['max_palabras']) if info['texto'] else None)
    if not texto:
        raise SystemExit('El guion no trae TEXTO en la fila del HOOK: pasa --texto')
    texto = texto.upper()                           # como los rótulos de los vídeos: en mayúsculas

    try:
        datos, textos = construye(estilo, E, texto, info['palabra'])
    except NoCabe:
        corto = acortar(texto, G['texto']['max_palabras'])   # un --texto demasiado largo se acorta como el del guion
        if corto == texto:
            raise SystemExit('El texto no cabe en la portada: acórtalo (--texto).')
        texto = corto
        datos, textos = construye(estilo, E, texto, info['palabra'])
    pjs_e, caras = personajes(E, pjs, a.cara)
    datos['personajes'] = pjs_e
    if a.dry_run:
        print(json.dumps({'ok': True, 'dry_run': True, 'estilo': estilo, 'texto': texto, 'palabra': info['palabra'],
                          'clave': [t['t'] for l in datos['lineas'] for t in l['trozos'] if t.get('clave')],
                          'lineas': [''.join(t['t'] for t in l['trozos']) for l in datos['lineas']] or [h['t'] for h in datos['heroe']],
                          'personajes': [(p['id'], p['expresion'], p['gesto']) for p in pjs_e]}, ensure_ascii=False))
        return
    d = obra(datos, C, pjs, fondo_dir)
    try:
        png = foto(d)
        calidad = a_jpg(png, a.salida)
        r = comprueba(a.salida, textos, caras, G)
    finally:
        if not a.conservar:
            shutil.rmtree(d, ignore_errors=True)
    res = {'ok': not r['fallos'], 'cuenta': C['nombre'], 'salida': os.path.abspath(a.salida), 'estilo': estilo, 'texto': texto, 'palabra': info['palabra'],
           'calidad_jpg': calidad, **r}
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(0 if res['ok'] else 1)


if __name__ == '__main__':
    main()
