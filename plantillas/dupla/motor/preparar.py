#!/usr/bin/env python3
"""PREPARAR EL REEL: guion + nota de voz  ->  datos-reel.js + escenas-plan.json

    python3 motor/preparar.py guion/guion.md voz/voz.wav --keyword TUPALABRA
    (normalmente no se llama solo: lo llama motor/hacer-reel.py)

Lee el guion (tablas VOZ / PANTALLA) y la nota de voz y saca SOLO, sin escribir nada a mano:
  - las palabras con su tiempo (HyperFrames transcribe + Parakeet, corregidas con la columna VOZ),
  - la boca (silabas, tonicas y silencios reales de la onda), los parpadeos y los gestos,
  - los rotulos (columna TEXTO), los trozos de subtitulo y su palabra clave,
  - cuando entra cada escena (en el silencio que separa una frase de la siguiente) y que
    escena de la biblioteca (motor/escenas/) corresponde a cada fila de PANTALLA.
Lo que depende de la marca o del personaje (keyword por defecto, siglas, colores) lo lee de config.json.
Todo determinista: mismas entradas, misma salida. Nada al azar."""
import argparse, array, difflib, json, math, os, re, shutil, subprocess, sys, unicodedata, wave
from collections import Counter
import comun
import quesito

AQUI = comun.AQUI
PROYECTO_DEFECTO = comun.PROYECTO

# ------------------------------------------------------------------ utilidades de texto
def sin_acentos(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')

def norm(s):
    return re.sub(r'[^a-z0-9]', '', sin_acentos(s.lower()))

UNI = 'cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve'.split()
DEC = {3: 'treinta', 4: 'cuarenta', 5: 'cincuenta', 6: 'sesenta', 7: 'setenta', 8: 'ochenta', 9: 'noventa'}
def numero_a_palabras(n):
    if n < 30: return [UNI[n]]
    if n < 100:
        d, u = divmod(n, 10)
        return [DEC[d]] if u == 0 else [DEC[d], 'y', UNI[u]]
    if n == 100: return ['cien']
    return [str(n)]

NUMEROS = set(UNI) | set(DEC.values()) | {'cien'}
VACIAS = set('de la el los las y a en que con un una al del su tu te me se lo le les mi sus tus nos como para por o e u si ni pero sobre cada al es son hay más menos'.split())
VACIAS = {sin_acentos(x) for x in VACIAS}

def trae_voz(voz, P):
    """HyperFrames solo lee archivos de dentro del proyecto: si la voz esta fuera, la copia (con su voz.txt y su transcript.json) a voz/."""
    absv, raiz = os.path.abspath(voz), os.path.abspath(P)
    if not os.path.exists(absv): sys.exit('No encuentro la nota de voz: ' + voz)
    if os.path.commonpath([absv, raiz]) == raiz: return voz
    dest = os.path.join(raiz, 'voz'); os.makedirs(dest, exist_ok=True)
    for nombre in (os.path.basename(absv), 'voz.txt', 'transcript.json'):
        src = os.path.join(os.path.dirname(absv), nombre)
        if os.path.exists(src): shutil.copy2(src, dest)
    print('la voz estaba fuera del proyecto: la copio a voz/' + os.path.basename(absv))
    return os.path.join(dest, os.path.basename(absv))

# ------------------------------------------------------------------ 1. el guion
# FÁBRICA: quién habla y cómo se le nombra salen de config.json (los escribe motor/proyecto.py desde la cuenta):
#   marcas  = {"X": "X", "B": "B", "<ID>": "B", …}: lo que puede ir antes de «:» en VOZ y su hueco (X izquierda, B derecha)
#   nombres = {"X": ["x", …], "B": ["b", "<id>", …]}: palabras que lo nombran en «PLANO: …»
#   hueco_por_defecto = el que habla en una fila sin marca (B; en solo, el único)
MARCAS = {'X': 'X', 'B': 'B'}
NOMBRES = {'X': ['x'], 'B': ['b']}
POR_DEFECTO = 'B'
IDIOMA = 'es'

def carga_personajes(cfg):
    global MARCAS, NOMBRES, POR_DEFECTO, IDIOMA
    MARCAS = {k.upper(): v for k, v in (cfg.get('marcas') or MARCAS).items()}
    NOMBRES = {k: [sin_acentos(n.lower()) for n in v] for k, v in (cfg.get('nombres') or NOMBRES).items()}
    POR_DEFECTO = cfg.get('hueco_por_defecto', 'B')
    IDIOMA = (cfg.get('idioma') or 'es')[:2].lower()

def quien_habla(voz):
    """«X: frase», «<ID>: frase»… → (hueco, frase). Sin marca conocida, el hueco por defecto con la frase entera."""
    m = re.match(r'^([^\s:|]{1,24})\s*:\s*(.*)$', voz, re.S)
    if m and sin_acentos(m.group(1)).upper() in MARCAS:
        return MARCAS[sin_acentos(m.group(1)).upper()], m.group(2).strip()
    return POR_DEFECTO, voz

def lee_guion(ruta):
    filas, bloque = [], ''
    for linea in open(ruta, encoding='utf-8'):
        linea = linea.rstrip('\n')
        if linea.startswith('## '):
            bloque = linea[3:].split('·')[0].strip()
            continue
        if not linea.startswith('|'): continue
        celdas = [c.strip() for c in linea.strip().strip('|').split('|')]
        if len(celdas) != 2 or celdas[0] in ('VOZ', '') or set(celdas[0]) <= set('-: '): continue
        voz, pant = celdas
        pant, marca_quesito = quesito.saca(pant)     # QUESITO (4-nov-2026): la marca va al final de PANTALLA, ver motor/quesito.py
        quien, voz = quien_habla(voz)     # DUPLA: «X: frase» o «B: frase» (o el id del personaje); sin marca, el hueco por defecto
        m = re.match(r'ESCENA:\s*(.*?)\s*TEXTO:\s*(.*?)\s*PERSONAJE:\s*(.*)$', pant, re.S)
        if not m: sys.exit('Fila sin ESCENA / TEXTO / PERSONAJE: ' + pant[:80])
        escena, texto, personaje = m.groups()
        citas = [] if re.match(r'\s*(ninguno|la propia)', texto.lower()) else re.findall(r'["“]([^"”]+)["”]', texto)
        filas.append({'n': len(filas) + 1, 'bloque': bloque, 'voz': voz, 'escena': escena,
                      'texto_crudo': texto, 'citas': citas, 'personaje': personaje, 'quien': quien,
                      'plano': plano_de(personaje, quien), 'caras': caras_de(personaje), 'quesito': marca_quesito})
    if not filas: sys.exit('No encuentro filas VOZ / PANTALLA en ' + ruta)
    return filas

# ------------------------------------------------------------------ 2. palabras con tiempo
def transcribe(wav, destino, forzar=False):
    """Usa transcript.json junto a la voz si es mas nuevo que el audio; si no, llama a HyperFrames."""
    if os.path.exists(destino) and not forzar and os.path.getmtime(destino) >= os.path.getmtime(wav):
        return json.load(open(destino))
    carpeta = os.path.join(os.path.dirname(destino), '_t'); os.makedirs(carpeta, exist_ok=True)
    print('transcribiendo con HyperFrames + Parakeet (la primera vez baja el modelo, ~640 MB)...')
    subprocess.run([shutil.which('npx') or 'npx', '--yes', 'hyperframes@0.8.142', 'transcribe', os.path.abspath(wav), '--engine', 'parakeet', '--language', IDIOMA, '--dir', carpeta], check=True)
    os.replace(os.path.join(carpeta, 'transcript.json'), destino); os.rmdir(carpeta)
    # las cifras pegadas («30%.», «0,6.») se parten en sus palabras (motor/cifras.py, 3-nov-2026)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from cifras import parte
    palabras = parte(json.load(open(destino)))
    json.dump(palabras, open(destino, 'w'), ensure_ascii=False, indent=1)
    return palabras

def alinea(esperadas, oidas):
    """esperadas: palabras de la columna VOZ (texto bueno). oidas: [{text,start,end}] de Parakeet.
    Devuelve [(s, e, oido)] una por palabra esperada. Las cifras ('65.') se expanden a palabras
    ('sesenta y cinco') repartiendo su tiempo; los desajustes se reparten por longitud."""
    # tokens oidos expandidos (un oido puede dar varios tokens)
    H = []   # (token_normalizado, s, e, texto_original)
    for w in oidas:
        crudo = w['text']; parte = re.sub(r'[^\w]', '', crudo)
        if parte.isdigit(): toks = numero_a_palabras(int(parte))
        else: toks = [norm(crudo)] if norm(crudo) else []
        if not toks: continue
        tot = sum(len(t) for t in toks); t = w['start']
        for tk in toks:
            d = (w['end'] - w['start']) * len(tk) / tot
            H.append((norm(tk), t, t + d, crudo)); t += d
    E = [norm(x) for x in esperadas]
    sm = difflib.SequenceMatcher(a=E, b=[h[0] for h in H], autojunk=False)
    res = [None] * len(E)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            for k in range(i2 - i1): res[i1 + k] = [H[j1 + k][1], H[j1 + k][2], H[j1 + k][3]]
        elif op == 'replace':
            s, e = H[j1][1], H[j2 - 1][2]; tot = sum(len(E[i]) for i in range(i1, i2)); t = s
            for i in range(i1, i2):
                d = (e - s) * len(E[i]) / tot; res[i] = [t, t + d, ' '.join(h[3] for h in H[j1:j2])]; t += d
        elif op == 'delete':   # esperada sin oido: se le presta tiempo del hueco
            res[i1:i2] = [None] * (i2 - i1)
    # huecos: reparte entre vecinos
    for i, r in enumerate(res):
        if r is None:
            a = next((res[k][1] for k in range(i - 1, -1, -1) if res[k]), 0.0)
            j = next((k for k in range(i + 1, len(res)) if res[k]), None)
            b = res[j][0] if j is not None else a + 0.3
            n = 1 + sum(1 for k in range(i + 1, j if j is not None else len(res)) if res[k] is None)
            res[i] = [a, a + (b - a) / n, '']
    return res

# ------------------------------------------------------------------ 3. silencios reales de la onda
def silencios_onda(wav):
    """-> (lista de silencios (inicio, fin) en segundos, duracion real del audio). Ventanas de 10 ms medidas en muestras."""
    w = wave.open(wav); sr = w.getframerate(); n = w.getnframes(); ch = w.getnchannels()
    if w.getsampwidth() != 2: sys.exit('La voz tiene que ser un .wav de 16 bits (PCM). Exportalo asi o conviertelo con ffmpeg -i voz.m4a -c:a pcm_s16le voz.wav')
    a = array.array('h'); a.frombytes(w.readframes(n))
    if ch > 1: a = a[::ch]
    win = max(1, int(sr * 0.01)); seg = win / sr             # segundos que dura de verdad cada ventana
    rms = [math.sqrt(sum(x * x for x in a[i:i + win]) / win) for i in range(0, len(a) - win, win)]
    umbral = max(rms) * 0.02
    sil, cur = [], None
    for i, r in enumerate(rms):
        if r < umbral and cur is None: cur = i
        if r >= umbral and cur is not None:
            if i - cur >= 8: sil.append((cur * seg, i * seg))
            cur = None
    voz_fin = len(a) / sr                                     # duracion real del audio, no la suma de ventanas
    if cur is not None and voz_fin - cur * seg >= 0.08: sil.append((cur * seg, voz_fin))
    if sil and sil[-1][1] >= voz_fin - 0.02: sil[-1] = (sil[-1][0], voz_fin)
    return sil, voz_fin

# ------------------------------------------------------------------ 4. silabas del espanol
VOC = 'aeiouáéíóúü'
INSEP = {'pr', 'pl', 'br', 'bl', 'fr', 'fl', 'tr', 'dr', 'cr', 'cl', 'gr', 'gl', 'kr', 'kl'}
DEBIL = 'iuü'
PRONUNCIACION = {}    # siglas que se deletrean: se rellena desde config.json ("siglas"), ver carga_siglas()
def carga_siglas(cfg):
    """config.json -> {'kpi': (['ka','pe','i'], 2)}: silabas como se PRONUNCIAN y cual lleva el acento (cuenta desde 0)."""
    PRONUNCIACION.clear()
    for sigla, d in cfg.get('siglas', {}).items():
        if sigla.startswith('_'): continue
        sils = list(d['silabas']); ton = int(d.get('tonica', len(sils) - 1))
        if not sils or not 0 <= ton < len(sils): sys.exit('config.json: la sigla "%s" tiene una tonica fuera de sus silabas.' % sigla)
        PRONUNCIACION[sin_acentos(sigla.lower())] = (sils, ton)
ATONAS = {sin_acentos(x) for x in 'de la el los las y a en que con un una al del su tu te me se lo le les mi sus tus nos como para o e u si ni pero sobre cada'.split()}

def silabas(palabra):
    """-> (lista de silabas, indice de la tonica)"""
    p = palabra.lower()
    clave = re.sub(r'[^a-z0-9]', '', sin_acentos(p))      # 'I.A.' y 'ia' son la misma sigla
    if clave in PRONUNCIACION: return PRONUNCIACION[clave]
    p = re.sub(r'[^a-zñáéíóúü]', '', p)
    if not p: return ([''], 0)
    # nucleos vocalicos
    L = list(p); n = len(L); nucleos = []; i = 0
    def es_voc(k): return L[k] in VOC or (L[k] == 'y' and k == n - 1 and n > 1)
    def silenciosa(k): return L[k] == 'u' and k > 0 and L[k - 1] in 'qg' and k + 1 < n and L[k + 1] in 'eiéí'
    while i < n:
        if es_voc(i) and not silenciosa(i):
            j = i
            while j + 1 < n and es_voc(j + 1) and not (L[j] in 'aeoáéóíú' and L[j + 1] in 'aeoáéóíú'):
                j += 1
            nucleos.append((i, j)); i = j + 1
        else: i += 1
    if len(nucleos) <= 1:
        return ([p], 0)
    # consonantes entre nucleos -> corte
    cortes = []
    for (a0, a1), (b0, b1) in zip(nucleos, nucleos[1:]):
        c = p[a1 + 1:b0]
        # 'ch', 'll', 'rr' cuentan como una; 'qu'/'gu' tambien
        cc = re.findall(r'ch|ll|rr|qu|gu|.', c)
        k = len(cc)
        if k == 0: corte = b0
        elif k == 1: corte = a1 + 1
        elif k == 2: corte = a1 + 1 if (cc[0] + cc[1]) in INSEP else a1 + 1 + len(cc[0])
        elif k == 3: corte = a1 + 1 + len(cc[0]) if (cc[1] + cc[2]) in INSEP else a1 + 1 + len(cc[0]) + len(cc[1])
        else: corte = a1 + 1 + len(cc[0]) + len(cc[1])
        cortes.append(corte)
    partes, ant = [], 0
    for c in cortes: partes.append(p[ant:c]); ant = c
    partes.append(p[ant:])
    # tonica
    ton = None
    for k, s in enumerate(partes):
        if re.search('[áéíóú]', s): ton = k
    if ton is None:
        fin = p[-1]
        ton = len(partes) - 2 if (fin in 'aeiouns' or fin in VOC) else len(partes) - 1
    return (partes, max(0, ton))

def nucleo_vocal(s):
    t = sin_acentos(s.lower())
    for v in 'aeo':
        if v in t: return v
    for v in 'iu':
        if v in t: return v
    return 'e'

# ------------------------------------------------------------------ 5. el guion -> gestos, rotulos, escenas
def palabra_clave(tokens):
    """Elige la palabra a resaltar: cifra > numero escrito > la mas larga que no sea de relleno."""
    limpio = [(i, re.sub(r'[^\w]', '', t)) for i, t in enumerate(tokens)]
    if re.search(r'[a-záéíóú]{3,}', ' '.join(tokens)):
        for i, w in limpio:
            if len(w) >= 2 and w.isupper() and w.isalpha(): return i
    for i, w in limpio:
        if any(c.isdigit() for c in w): return i
    for i, w in limpio:
        if sin_acentos(w.lower()) in NUMEROS: return i
    util = [(len(w), i) for i, w in limpio if sin_acentos(w.lower()) not in VACIAS and len(w) > 2]
    if not util: return len(tokens) - 1
    mejor = max(l for l, _ in util)
    return [i for l, i in util if l == mejor][-1]

def trocea(palabras_fila, max_pal=5):
    """Parte una frase en trozos de subtitulo: <= max_pal palabras, sin acabar en palabra de relleno."""
    n = len(palabras_fila)
    if n <= max_pal: return [(0, n - 1)]
    k = math.ceil(n / max_pal)
    mejor = None
    import itertools
    for cortes in itertools.combinations(range(1, n), k - 1):
        lim = (0,) + cortes + (n,)
        largos = [lim[i + 1] - lim[i] for i in range(k)]
        if max(largos) > max_pal + 1: continue
        costo = sum((l - n / k) ** 2 for l in largos)
        for i in range(k - 1):                      # no acabar un trozo en palabra de relleno ni en coma suave
            w = sin_acentos(re.sub(r'[^\w]', '', palabras_fila[lim[i + 1] - 1]).lower())
            if w in VACIAS: costo += 6
            if palabras_fila[lim[i + 1] - 1].endswith((',', '.')): costo -= 2   # corte natural en la puntuacion
            # 006 (3-nov): el final de oración pesa un poco más que la coma, para no juntar en una caja «hombre. ¿Y cómo afecta»
            if palabras_fila[lim[i + 1] - 1].endswith(('.', '?', '!')): costo -= 0.5
        # 007 (QA 3-nov): un trozo no junta dos oraciones («del mundo hombre Ojo»). 005 y 006 (QA 4-nov): con 8 aún se colaban
        # («listillo Un negocio», «diciéndolo Aunque», «pesado Y los bancos»): cada final de oración dentro de un trozo pesa 40
        for i in range(k):
            costo += 40 * sum(1 for w in palabras_fila[lim[i]:lim[i + 1] - 1] if w.endswith(('.', '?', '!', ':')))
        if mejor is None or costo < mejor[0]: mejor = (costo, lim)
    lim = mejor[1]
    return [(lim[i], lim[i + 1] - 1) for i in range(k)]

def plano_de(personaje, quien):
    """DUPLA: quien sale en pantalla en esta fila (PLANO: X | B | los dos). Sin PLANO, solo el que habla."""
    p = sin_acentos(personaje.lower())
    m = re.search(r'plano:\s*([^.]*)', p)
    v = m.group(1) if m else ''
    if 'dos' in v or 'ambos' in v: return 'XB'
    for h in ('X', 'B'):
        if any(re.search(r'\b%s\b' % re.escape(n), v) for n in NOMBRES.get(h, [])):
            return h if quien == h else 'XB'
    return quien

def caras_de(personaje):
    """DUPLA: CARA: la del que habla (con «>» cambia a mitad de frase); ESCUCHA: la del otro si sale."""
    p = sin_acentos(personaje.lower())
    h = re.search(r'cara:\s*([a-z >]+)', p); e = re.search(r'escucha:\s*([a-z]+)', p)
    return [x.strip() for x in h.group(1).split('>') if x.strip()] if h else [], (e.group(1).strip() if e else None)

def gestos_de(personaje):
    p = sin_acentos(personaje.lower())
    g = None
    if 'saluda' in p: g = 'saluda'
    elif re.search(r'senala (hacia )?arriba', p): g = 'arriba'
    elif re.search(r'senala', p): g = 'lado'
    return g, ('sonrie' in p or 'sonrisa' in p)

def clase_rotulo(t):
    if t.lower().startswith('fuente'): return 'fuente'
    if len(t) > 26: return 'largo'
    return ''

def repite_la_voz(rotulo, voz):
    """El prompt: el rotulo solo va si anade algo que la voz no dice. Palabras de contenido del rotulo
    que ya estan en la voz (cifras leidas como palabras)."""
    voz_t = set()
    for w in voz.split():
        c = re.sub(r'[^\w]', '', w)
        voz_t.add(norm(c))
    cont = []
    for w in re.split(r'\s+', rotulo):
        c = re.sub(r'[^\w]', '', w)
        if not c: continue
        if c.isdigit(): cont += [norm(x) for x in numero_a_palabras(int(c))]
        elif len(c) > 2 and norm(c) not in VACIAS: cont.append(norm(c))
    cont = [c for c in cont if c not in ('y',)]
    return bool(cont) and all(c in voz_t for c in cont)

def casa_escena(texto, catalogo):
    t = sin_acentos(texto.lower()); mejor = (0, None)
    for eid, info in catalogo.items():
        puntos = sum(len(sin_acentos(f.lower())) for f in info['frases'] if sin_acentos(f.lower()) in t)
        if puntos > mejor[0]: mejor = (puntos, eid)
    return mejor[1]

# ------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('guion'); ap.add_argument('voz')
    ap.add_argument('--keyword', default=None, help='palabra del cierre; si no se da, la de config.json')
    ap.add_argument('--proyecto', default=PROYECTO_DEFECTO)
    ap.add_argument('--cola', type=float, default=1.0, help='segundos tras la voz (prompt: la voz mas un segundo)')
    ap.add_argument('--conservar-rotulos-repetidos', action='store_true')
    ap.add_argument('--rotulos-filas', default='', help='006 (4-nov-2026): filas (1,2,…) cuyo rótulo va aunque repita la voz')
    ap.add_argument('--retranscribir', action='store_true')
    a = ap.parse_args()
    P = a.proyecto
    cfg = comun.carga_config(P); carga_siglas(cfg); carga_personajes(cfg)
    a.keyword = (a.keyword if a.keyword is not None else cfg['keyword']).strip()
    a.voz = trae_voz(a.voz, P)
    filas = lee_guion(a.guion)

    # ---- palabras
    esperadas = []; fila_de = []
    for f in filas:
        pal = f['voz'].split()
        f['i0'] = len(esperadas); esperadas += pal; f['i1'] = len(esperadas) - 1
        fila_de += [f['n'] - 1] * len(pal)
    voz_txt = os.path.join(os.path.dirname(a.voz), 'voz.txt')
    if os.path.exists(voz_txt) and [norm(x) for x in open(voz_txt, encoding='utf-8').read().split()] != [norm(x) for x in esperadas]:
        print('AVISO: voz.txt no coincide con la columna VOZ del guion. Uso la columna VOZ (el texto bueno).')
    oidas = transcribe(a.voz, os.path.join(os.path.dirname(a.voz), 'transcript.json'), a.retranscribir)
    al = alinea(esperadas, oidas)
    sil, voz_fin = silencios_onda(a.voz)
    palabras = []; correcciones = 0
    for i, (w, (s, e, oido)) in enumerate(zip(esperadas, al)):
        if norm(oido) != norm(w) and not (oido == '' ): correcciones += 1
        palabras.append({'i': i, 't': re.sub(r'[.,;:?!¿¡]+$', '', w).rstrip(), 'raw': w, 's': s, 'e': e, 'oido': oido})
    # recorta cada palabra para que no invada un silencio real: si la mayor parte de la palabra queda
    # despues del silencio, la palabra arranca al terminar el silencio; si queda antes, acaba al empezar
    for p in palabras:
        for (ss, se) in sil:
            if p['s'] < se and p['e'] > ss:
                antes, despues = max(0.0, ss - p['s']), max(0.0, p['e'] - se)
                if despues > antes: p['s'] = max(p['s'], se)
                else: p['e'] = min(p['e'], ss)
        if p['e'] < p['s'] + 0.06: p['e'] = p['s'] + 0.06
        p['s'] = round(p['s'], 3); p['e'] = round(p['e'], 3)
    DUR = math.ceil((voz_fin + a.cola) * 30) / 30.0
    DUR = round(DUR, 3)

    # ---- filas: inicio y fin de cada una (la frontera cae en el silencio entre frases)
    for f in filas:
        f['vs'] = palabras[f['i0']]['s']; f['ve'] = palabras[f['i1']]['e']
    for k, f in enumerate(filas):
        f['bs'] = 0.0 if k == 0 else round((filas[k - 1]['ve'] + f['vs']) / 2, 3)
    for k, f in enumerate(filas):
        f['be'] = filas[k + 1]['bs'] if k + 1 < len(filas) else DUR

    # ---- escenas: filas agrupadas (ESCENA que empieza por 'la misma') + escena de la biblioteca
    catalogo = json.load(open(os.path.join(AQUI, 'escenas', 'catalogo.json'), encoding='utf-8'))
    grupos = []
    for f in filas:
        if grupos and re.match(r'\s*(la|el) misma?o?\b', f['escena'].lower()): grupos[-1].append(f)
        else: grupos.append([f])
    usos = Counter(); escenas = []
    for g in grupos:
        base = casa_escena(g[0]['escena'], catalogo)
        if base is None: base = 'escena-nueva-fila%d' % g[0]['n']
        usos[base] += 1; n = usos[base]
        eid = base if n == 1 else '%s-%d' % (base, n)
        escenas.append({'id': eid, 'base': base, 'n': n, 'nueva': base not in catalogo, 's': g[0]['bs'], 'e': g[-1]['be'],
                        'filas': [{'n': f['n'], 's': f['bs'], 'e': f['be'], 'i0': f['i0'], 'i1': f['i1'], 'vs': f['vs'], 've': f['ve']} for f in g],
                        'descripcion': ' || '.join(f['escena'] for f in g)})

    # ---- boca (misma logica que el reel 1, ahora con silabas automaticas)
    seg = []
    ventanas_sonrisa = []
    gestos_fila = []
    for k, f in enumerate(filas):
        g, sonrie = gestos_de(f['personaje'])
        gestos_fila.append((g, sonrie))
        ultima = k == len(filas) - 1
        if ultima: ventanas_sonrisa.append((round(f['vs'] + 0.08, 3), DUR))
        elif sonrie: ventanas_sonrisa.append((round(max(f['vs'], f['ve'] - 0.55), 3), round(min(f['ve'] + 0.10, f['be'] - 0.05), 3)))
    def en_sonrisa(t): return any(x <= t < y for x, y in ventanas_sonrisa)

    def forma_silaba(sil, tonica, t):
        nuc = nucleo_vocal(sil)
        if nuc in 'ou': f = 'redonda' if tonica else 'entreabierta'
        else: f = 'abierta' if tonica else 'entreabierta'
        if en_sonrisa(t) and f == 'abierta': f = 'sonrisa'
        return f
    for p in palabras:
        sils, ton = silabas(p['t'])
        atona = sin_acentos(p['t'].lower()) in ATONAS and len(sils) == 1
        pesos = [1.35 if (k == ton and len(sils) > 1) else 1.0 for k in range(len(sils))]
        tot = sum(pesos); t = p['s']
        for k, (s, pe) in enumerate(zip(sils, pesos)):
            d = (p['e'] - p['s']) * pe / tot
            tonica = (k == ton) and not atona
            seg.append([t, t + d, forma_silaba(s, tonica, t + d / 2), p['i']]); t += d

    DWELL, DWELL_MAX, TRAS_APERTURA, MAXS = 0.27, 0.42, 0.34, 4
    silen_boca = [(x, y) for x, y in sil if y - x >= 0.15]
    eventos = sorted((s_, e_, f) for s_, e_, f, wi in seg)
    tramos, cur = [], []
    for ev in eventos:
        if cur and any(cur[-1][1] - 1e-6 <= x and y <= ev[0] + 1e-6 for x, y in silen_boca):
            tramos.append(cur); cur = []
        cur.append(ev)
    if cur: tramos.append(cur)
    def forma_de(f, t): return 'sonrisa' if (f == 'abierta' and en_sonrisa(t)) else f
    cambios = [{'t': 0.0, 'f': 'cerrada', 'forz': True}]
    for tr_ in tramos:
        ini, fin = tr_[0][0], tr_[-1][1]
        cur_f = forma_de(tr_[0][2], tr_[0][0] + 0.05)
        cambios.append({'t': round(ini, 3), 'f': cur_f, 'forz': True})
        ult = ini; espera = TRAS_APERTURA
        while True:
            cand = [ev for ev in tr_ if ult + espera <= ev[0] <= ult + DWELL_MAX]
            if cand:
                ev = cand[0]; t = ev[0]; f = forma_de(ev[2], t + 0.03)
                fuerte = [e2 for e2 in tr_ if t <= e2[0] < t + DWELL and e2[2] == 'redonda']
                if fuerte and f != 'redonda': f = 'redonda'
            else:
                t = ult + (espera + DWELL_MAX) / 2; f = None
            if t >= fin - 0.12: break
            if f is None or f == cur_f:
                f = 'entreabierta' if cur_f in ('abierta', 'redonda', 'sonrisa') else forma_de('abierta', t)
            cambios.append({'t': round(t, 3), 'f': f, 'forz': f in ('redonda', 'sonrisa')})
            cur_f = f; ult = t; espera = DWELL
        sig = [x for x, y in silen_boca if x >= fin - 0.02]
        if sig: cambios.append({'t': round(sig[0], 3), 'f': 'cerrada', 'forz': True})
    # sonrisa sostenida en las ventanas de las filas que sonrien (silencio incluido)
    for (x, y) in ventanas_sonrisa[:-1]:
        cambios = [c for c in cambios if not (x <= c['t'] < y)]
        cambios.append({'t': x, 'f': 'sonrisa', 'forz': True})
    cambios.sort(key=lambda c: c['t'])
    ult_v = ventanas_sonrisa[-1][0]
    cambios = [c for c in cambios if c['t'] < ult_v or c['f'] != 'cerrada' or c['t'] < voz_fin]
    if cambios[-1]['f'] != 'sonrisa': cambios.append({'t': round(max(voz_fin - 0.02, cambios[-1]['t'] + 0.05), 3), 'f': 'sonrisa', 'forz': True})
    def limpia(cs):
        out = [cs[0]]
        for c in cs[1:]:
            if c['f'] != out[-1]['f']: out.append(c)
        return out
    def violacion(cs):
        for c0 in cs[1:]:
            grupo = [c for c in cs[1:] if c0['t'] <= c['t'] < c0['t'] + 1.0]
            if len(grupo) > MAXS: return grupo
        return None
    if len(cambios) > 1 and cambios[1]['t'] <= 0.001: cambios.pop(0)
    cambios = limpia(cambios)
    while True:
        g = violacion(cambios)
        if not g: break
        cand = [c for c in g if not c['forz']] or [c for c in g if c['f'] != 'cerrada'] or g
        def dwell(c):
            i = cambios.index(c); return c['t'] - cambios[i - 1]['t']
        cambios.remove(min(cand, key=dwell)); cambios = limpia(cambios)
    mps = max((len([c for c in cambios[1:] if c0['t'] <= c['t'] < c0['t'] + 1.0]) for c0 in cambios[1:]), default=0)
    boca = [[c['t'], c['f']] for c in cambios]; boca[0][0] = 0.0

    # ---- parpadeos: cada 3 a 5 s, intervalos que cambian, por tabla fija (nada al azar)
    INTERV = [3.7, 4.15, 3.5, 4.35, 3.55, 3.9, 3.4]; DURS = [0.133, 0.150, 0.120, 0.140]
    parpadeos = []; t = 2.85; k = 0
    while t < DUR - 0.5:
        parpadeos.append([round(t, 3), DURS[k % len(DURS)]]); t += INTERV[k % len(INTERV)]; k += 1

    # ---- gestos: saluda al principio; senala cuando entra algo nuevo; saluda al final
    DUPLA = any(f['quien'] == 'X' for f in filas) or bool(cfg.get('dupla_siempre'))   # solo: el único personaje, en su esquina como en la dupla
    gestos = []
    for k, f in enumerate(filas):
        g, _ = gestos_fila[k]
        if k == 0 and DUPLA and g != 'saluda':
            if g in ('lado', 'arriba'): gestos.append([0.35, 1.55, g, f['quien']])
        elif k == 0:
            gestos.append([0.0, 1.15, 'saluda', f['quien']])
            if g in ('lado', 'arriba'): gestos.append([1.15, 2.35, g, f['quien']])
        elif k == len(filas) - 1:
            gestos.append([round(f['bs'] + 0.12, 3), DUR, 'saluda', f['quien']])
        elif g in ('lado', 'arriba') or (DUPLA and g == 'saluda'):
            ini = round(f['bs'] + 0.12, 3)
            fin = round(min(ini + 1.15, f['be'] - 0.05), 3)
            if fin - ini >= 0.6: gestos.append([ini, fin, g, f['quien']])
    if DUPLA:   # el que habla no se queda quieto: rellena su frase con gestos (explica, señala, encoge), uno cada ~1 s
        CICLO = ['explica', 'lado', 'explica', 'arriba']
        for k, f in enumerate(filas):
            if k == len(filas) - 1: continue
            q = f['quien']; suyos = [x for x in gestos if x[3] == q and x[0] < f['ve'] and x[1] > f['vs']]
            cur = max([f['vs'] + 0.05] + [x[1] + 0.25 for x in suyos]); n = k
            pregunta = '?' in f['voz']
            while cur + 0.6 < f['ve']:
                fin = round(min(cur + 1.05, f['ve'] + 0.1, f['be'] - 0.05), 3)
                pose = 'encoge' if pregunta and fin >= f['ve'] - 0.3 else CICLO[n % len(CICLO)]
                gestos.append([round(cur, 3), fin, pose, q]); cur = fin + 0.22; n += 1
        gestos.sort(key=lambda x: x[0])
    # los gestos no se pisan: dejan >= 0.2 s entre uno y el siguiente del mismo personaje (salvo los encadenados)
    for k in range(1, len(gestos)):
        prev = [j for j in range(k) if (gestos[j][3] if len(gestos[j]) > 3 else 'B') == (gestos[k][3] if len(gestos[k]) > 3 else 'B')]
        if prev and 0.001 < gestos[k][0] - gestos[prev[-1]][1] < 0.2: gestos[prev[-1]][1] = round(gestos[k][0] - 0.2, 3)

    # ---- rotulos (columna TEXTO) y trozos de subtitulo
    rotulos, descartados = [], []
    for k, f in enumerate(filas):
        if not f['citas']: continue
        utiles = []
        for c in f['citas']:
            forzar = str(f['n']) in [x.strip() for x in a.rotulos_filas.split(',') if x.strip()]
            if not a.conservar_rotulos_repetidos and not forzar and repite_la_voz(c, f['voz']): descartados.append((f['n'], c))
            else: utiles.append(c)
        # 010 (QA 3-nov): si el rotulo principal se descarta, lo de «abajo, pequeño» (la fuente) no pasa a ser el titular
        if not utiles or utiles[0] != f['citas'][0]: continue
        principal = utiles[0]; sub = utiles[1:]
        toks = principal.split()
        r = {'t': principal, 'k': toks[palabra_clave(toks)], 's': f['bs'], 'e': f['be'], 'fila': f['n']}
        # Rótulo que no debe pisar el texto gigante del hook (TEXTO_HOOK): rotulos-tiempos.json = {"fila": {"s": segundo de entrada}}
        if os.path.exists('rotulos-tiempos.json'):
            with open('rotulos-tiempos.json', encoding='utf-8') as fh: r.update(json.load(fh).get(str(f['n']), {}))
        c = clase_rotulo(principal)
        if c: r['cls'] = c
        if sub: r['sub'] = ' · '.join(sub)
        rotulos.append(r)
    trozos = []
    kw = a.keyword.strip().lower()
    for f in filas:
        pal = f['voz'].split()
        for (x, y) in trocea(pal):
            idx = list(range(f['i0'] + x, f['i0'] + y + 1))
            toks = [palabras[i]['t'] for i in idx]
            kl = [j for j, tk in enumerate(toks) if kw and tk.lower() == kw]
            j = kl[0] if kl else palabra_clave(toks)
            trozos.append([idx[0], idx[-1], idx[j]])

    datos = {
        'duracion': DUR, 'voz': math.floor(voz_fin * 100) / 100, 'vozArchivo': os.path.relpath(a.voz, P), 'keyword': a.keyword,
        'paleta': cfg['colores'], 'cierre': cfg['cierre'],
        'palabras': [{'i': p['i'], 't': p['t'], 'r': p['raw'], 's': p['s'], 'e': p['e']} for p in palabras],
        'boca': boca, 'parpadeos': parpadeos, 'gestos': gestos,
        'dupla': DUPLA, 'turnos': [[f['bs'], f['be'], f['quien']] for f in filas],
        'planos': [[f['bs'], f['be'], f['plano'], f['quien'], f['caras'][0], f['caras'][1]] for f in filas],
        'trozos': trozos, 'rotulos': rotulos, 'escenas': escenas,
        'silencios': [[round(x, 2), round(y, 2)] for x, y in sil],
    }
    Q = quesito.plan(filas, [p['t'] for p in palabras], os.path.join(AQUI, 'index.plantilla.html'))   # QUESITO (4-nov-2026)
    if Q: datos['quesito'] = Q
    open(os.path.join(P, 'datos-reel.js'), 'w', encoding='utf-8').write('window.REEL = ' + json.dumps(datos, ensure_ascii=False) + ';\n')

    # ---- informe
    print('keyword:', a.keyword, '(de config.json)' if a.keyword == cfg['keyword'] else '(del comando)')
    print('palabras', len(palabras), '| corregidas respecto a lo oido:', correcciones, '| silencios reales:', len(sil))
    print('duracion del video: %.3f s (voz %.2f s + cola)' % (DUR, voz_fin))
    print('boca: %d cambios, maximo %d en una ventana de 1 s |' % (len(boca) - 1, mps), dict(Counter(c[1] for c in boca)))
    print('parpadeos:', len(parpadeos), '| gestos:', len(gestos), '| trozos de subtitulo:', len(trozos), '| rotulos:', len(rotulos))
    for n, t in descartados: print('  rotulo fila %d descartado porque repite la voz: "%s" (usa --conservar-rotulos-repetidos para ponerlo)' % (n, t))
    quesito.informe(Q)
    print('escenas (%d):' % len(escenas))
    for e in escenas:
        print('  %-24s %7.3f -> %7.3f  filas %s  %s' % (e['id'], e['s'], e['e'], [x['n'] for x in e['filas']], 'HAY QUE DIBUJAR: ' + e['descripcion'][:90] if e['nueva'] else 'de la biblioteca'))
    json.dump({'escenas': escenas}, open(os.path.join(P, 'escenas-plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
