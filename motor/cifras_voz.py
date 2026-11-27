#!/usr/bin/env python3
"""CHECK DE CIFRAS VOZ ↔ GUION (común a todas las cuentas; 4-nov-2026). Desde cualquier sitio:

    python3 motor/cifras_voz.py proyectos/NNN-slug/guion/guion.md proyectos/NNN-slug/voz/transcript.json \
        [--config proyectos/NNN-slug/config.json] [--json salida.json]

Compara, fila a fila, lo que dice la columna VOZ del guion con lo que se oye en voz/transcript.json (la transcripción de
Parakeet de la voz entera que deja `motor/hacer-reel.py … --retranscribir`). Nace porque `motor/revisa_voz.py` mide el
parecido de la frase entera y dejó pasar en el 010 «más de un millón» por «más de un billón» (0,95, «ok»): una palabra
de veinte no baja el parecido, pero cambia la cifra por mil.

Lo que mira en cada fila:
- CIFRAS: las palabras de número (siete, trescientos, mil, millón, billón, coma, por ciento…) tienen que ser las mismas.
  El transcriptor las escribe en número («7», «389», «0,05%») y el guion en letra: las dos se pasan a letra antes.
- NEGACIONES: los «no» y «nunca» tienen que estar todos (un «no» comido da la vuelta a la frase).
- NOMBRES: las palabras con mayúscula que no van al principio de oración (Leeds, España, Bajito…) y las que van en
  MAYÚSCULAS (la palabra de COMENTA) tienen que oírse. Se aceptan parecidas (≥ 0,75), o como las dice el diccionario
  voz.pronunciacion del config («Warren Buffett» se oye «Guórren Báfet»).
- Que la fila se oiga (una fila sin nada casado es una frase que falta).

Las filas se numeran como en motor/voz.py (1 = la primera fila con VOZ), así que la lista de malas va tal cual a
`motor/voz.py guion/guion.md --solo N,M`. Sale con código 0 si todo casa y 1 si hay alguna fila mala.
Sin dependencias: solo la biblioteca estándar (lo llama la fábrica con el python3 del sistema)."""
import argparse
import difflib
import json
import os
import re
import sys
import unicodedata
from collections import Counter

# ------------------------------------------------------------------ las filas del guion (igual que motor/voz.py)


def frases(guion):
    """[(quien, frase)] de la columna VOZ, en orden: «X: frase», «B: frase»… (la marca de cada personaje es una letra
    mayúscula, la de cuenta.yaml); sin marca, «-» (el personaje por defecto de la plantilla, como motor/voz.py)."""
    out = []
    for linea in open(guion, encoding='utf-8'):
        if not linea.startswith('|') or re.match(r'\|\s*-', linea) or re.match(r'\|\s*VOZ\s*\|', linea):
            continue
        celdas = [c.strip() for c in linea.strip().strip('|').split('|')]
        if celdas and celdas[0]:
            m = re.match(r'^([A-Z])\s*:\s*(.*)$', celdas[0], re.S)
            out.append((m.group(1), m.group(2).strip()) if m else ('-', celdas[0]))
    return out


# ------------------------------------------------------------------ números en letra (como motor/cifras.py)

U = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez', 'once', 'doce', 'trece',
     'catorce', 'quince', 'dieciseis', 'diecisiete', 'dieciocho', 'diecinueve', 'veinte', 'veintiuno', 'veintidos',
     'veintitres', 'veinticuatro', 'veinticinco', 'veintiseis', 'veintisiete', 'veintiocho', 'veintinueve']
D = {3: 'treinta', 4: 'cuarenta', 5: 'cincuenta', 6: 'sesenta', 7: 'setenta', 8: 'ochenta', 9: 'noventa'}
C = {1: 'ciento', 2: 'doscientos', 3: 'trescientos', 4: 'cuatrocientos', 5: 'quinientos', 6: 'seiscientos',
     7: 'setecientos', 8: 'ochocientos', 9: 'novecientos'}


def entero(n):
    if n < 30: return [U[n]]
    if n < 100: return [D[n // 10]] + (['y'] + entero(n % 10) if n % 10 else [])
    if n == 100: return ['cien']
    if n < 1000: return [C[n // 100]] + (entero(n % 100) if n % 100 else [])
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        return (['mil'] if m == 1 else entero(m) + ['mil']) + (entero(r) if r else [])
    if n < 1_000_000_000_000:
        m, r = divmod(n, 1_000_000)
        return (['un', 'millon'] if m == 1 else entero(m) + ['millones']) + (entero(r) if r else [])
    m, r = divmod(n, 1_000_000_000_000)
    return (['un', 'billon'] if m == 1 else entero(m) + ['billones']) + (entero(r) if r else [])


CIFRA = re.compile(r'(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?\s*(%|€|\$|£)?')


def dicho(m):
    """«0,05%» → cero coma cero cinco por ciento; «1.200€» → mil doscientos euros; «7» → siete."""
    ent, dec, sim = m.group(1), m.group(2), m.group(3)
    pal = entero(int(ent.replace('.', '')))
    if dec:
        pal += ['coma'] + (['cero'] * (len(dec) - len(dec.lstrip('0'))) + entero(int(dec)) if dec.strip('0') else ['cero'])
    pal += {'%': ['por', 'ciento'], '€': ['euros'], '$': ['dolares'], '£': ['libras'], None: []}[sim]
    return ' ' + ' '.join(pal) + ' '


def sin_acentos(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def fichas(texto):
    """Texto → palabras normalizadas (minúsculas, sin acentos, cifras en letra). Cada ficha guarda la original."""
    texto = CIFRA.sub(dicho, texto)
    out = []
    for w in re.findall(r"[^\W_]+", texto):
        w = sin_acentos(w.lower())
        # «milmillonarios» (guion) = «mil millonarios» (transcriptor): 16, 11-nov-2026
        if w.startswith('milmillon'):
            out += ['mil', w[3:]]; continue
        out.append(w)
    return out


# ------------------------------------------------------------------ lo que se compara

NUMEROS = set(U) | set(D.values()) | set(C.values()) | {
    'cien', 'mil', 'millon', 'millones', 'billon', 'billones', 'coma', 'ciento', 'quinientas', 'doscientas', 'trescientas',
    'cuatrocientas', 'seiscientas', 'setecientas', 'ochocientas', 'novecientas', 'veintiun', 'medio', 'media'}
# «un/una/uno» no cuentan: son artículo casi siempre y el transcriptor los escribe a veces «1». Al pasar ese «1» (o
# «31», «21.600») a letra sale «uno»/«veintiuno» aunque se diga «treinta y un años» o «veintiún mil»: es la misma cifra
# (16 y 19, cuarentena falsa del 11-nov-2026)
NUMEROS.discard('uno')
NEGACIONES = {'no', 'nunca'}
def genero(w):
    """«trescientas» y «trescientos» son la misma cifra (el transcriptor no siempre acierta el género); «veintiuno» y
    «veintiún», también."""
    if w == 'veintiuno': return 'veintiun'
    return w[:-2] + 'os' if w.endswith('ientas') else w


INICIO = re.compile(r'(^|[.?!…:;]\s+|[¿¡«"(]\s*)$')


def claves(frase):
    """Nombres propios y palabras en MAYÚSCULAS de la frase (normalizados), sin las del principio de oración."""
    out = []
    for m in re.finditer(r"[^\W\d_]+", frase):
        w = m.group(0)
        if len(w) < 3 or not w[0].isupper(): continue
        if w.isupper() and len(w) >= 3:          # BARATO, INTERESES: la palabra de COMENTA
            out.append(sin_acentos(w.lower())); continue
        if INICIO.search(frase[:m.start()]): continue   # mayúscula de principio de oración: no dice nada
        out.append(sin_acentos(w.lower()))
    return out


def se_oye(clave, oidas, alternativas):
    """La clave se oye si casa (≥ 0,75) con una palabra oída, con su principio («ramit» en «ramisetti», que el
    transcriptor junta nombre y apellido) o con dos oídas juntas («estados» + «unidos»)."""
    juntas = [a + b for a, b in zip(oidas, oidas[1:])]
    for c in [clave] + alternativas:
        for o in oidas + juntas:
            for x in (o, o[:len(c)]):
                if c == x or difflib.SequenceMatcher(None, c, x).ratio() >= 0.75:
                    return True
    # una sigla deletreada (su alternativa del diccionario, «ceenemeuve» por «CNMV»): de tres o cuatro oídas juntas, y
    # solo contra la alternativa entera (con la clave corta, tantas juntas casarían con cualquier cosa)
    for c in alternativas:
        if len(c) < 5: continue
        for k in (3, 4):
            for i in range(len(oidas) - k + 1):
                if difflib.SequenceMatcher(None, c, ''.join(oidas[i:i + k])).ratio() >= 0.85:
                    return True
    return False


def reparte(esperadas, oidas):
    """Alinea la secuencia entera (todas las filas) con lo oído y devuelve, para cada palabra oída, la fila a la que va.
    esperadas: [(fila, ficha)]; oidas: [ficha]. Las palabras de más se pegan a la fila de la palabra de antes."""
    a = [f for _, f in esperadas]
    sm = difflib.SequenceMatcher(None, a, oidas, autojunk=False)
    fila_de = [None] * len(oidas)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ('equal', 'replace'):
            n_i, n_j = i2 - i1, j2 - j1
            for k in range(n_j):
                i = i1 + min(n_i - 1, int(k * n_i / max(1, n_j))) if n_i else max(0, i1 - 1)
                fila_de[j1 + k] = esperadas[i][0]
        elif op == 'insert' and a:
            fila = esperadas[max(0, i1 - 1)][0]
            for k in range(j1, j2): fila_de[k] = fila
    return fila_de


def comprobar(guion, transcript, pronunciacion=None):
    pronunciacion = pronunciacion or {}
    filas = frases(guion)
    palabras = json.load(open(transcript, encoding='utf-8'))
    oido_txt = ' '.join(w.get('text', '') for w in palabras)
    esperadas = []
    for n, (_, f) in enumerate(filas, 1):
        esperadas += [(n, x) for x in fichas(f)]
    oidas = fichas(oido_txt)
    fila_de = reparte(esperadas, oidas)
    por_fila = {n: [] for n in range(1, len(filas) + 1)}
    for f, w in zip(fila_de, oidas):
        if f: por_fila[f].append(w)
    # alternativas de pronunciación: «Warren Buffett» → «Guórren Báfet» (palabra a palabra)
    alt = {}
    for k, v in pronunciacion.items():
        fk, fv = fichas(k), fichas(v)
        if len(fk) == 1 and len(fv) > 1:       # una sigla que se deletrea: «CNMV» → «ce ene eme uve», junta
            alt.setdefault(fk[0], []).append(''.join(fv)); continue
        for a, b in zip(fk, fv):
            if a != b: alt.setdefault(a, []).append(b)
    malas = []
    for n, (quien, f) in enumerate(filas, 1):
        esp, oi = fichas(f), por_fila[n]
        motivos = []
        if not oi:
            motivos.append('no se oye la fila')
        else:
            ce = Counter(genero(w) for w in esp if w in NUMEROS)
            co = Counter(genero(w) for w in oi if w in NUMEROS)
            if ce != co:
                faltan = list((ce - co).elements()); sobran = list((co - ce).elements())
                motivos.append('cifra: ' + ' / '.join(x for x in (
                    ('falta «' + ' '.join(faltan) + '»') if faltan else '', ('sobra «' + ' '.join(sobran) + '»') if sobran else '') if x))
            # solo las que faltan: un «no» de más casi siempre es el transcriptor partiendo una palabra
            # («síguenos» → «sigue no se», 003); uno comido sí da la vuelta a la frase
            ne = sum(1 for w in esp if w in NEGACIONES); no = sum(1 for w in oi if w in NEGACIONES)
            if no < ne:
                motivos.append(f'negación: el guion dice {ne} «no/nunca» y se oyen {no}')
            # el margen: dos palabras de la fila de al lado, por si la alineación se ha corrido una palabra
            vecinas = oi + por_fila.get(n - 1, [])[-2:] + por_fila.get(n + 1, [])[:2]
            for c in claves(f):
                if not se_oye(c, vecinas, alt.get(c, [])):
                    motivos.append(f'nombre: no se oye «{c}»')
        if motivos:
            malas.append({'fila': n, 'quien': quien, 'texto': f, 'oido': ' '.join(oi), 'motivos': motivos})
    return {'ok': not malas, 'filas': len(filas), 'malas': malas, 'solo': ','.join(str(m['fila']) for m in malas)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('guion'); ap.add_argument('transcript')
    ap.add_argument('--config', help='config.json del proyecto (para voz.pronunciacion); por defecto, el de al lado del guion')
    ap.add_argument('--json', help='deja el resultado en este archivo')
    a = ap.parse_args()
    cfg = a.config or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(a.guion))), 'config.json')
    pron = {}
    if os.path.exists(cfg):
        pron = json.load(open(cfg, encoding='utf-8')).get('voz', {}).get('pronunciacion', {})
    r = comprobar(a.guion, a.transcript, pron)
    for m in r['malas']:
        print(f"{m['fila']:02d} {m['quien']} MAL: {'; '.join(m['motivos'])} | {m['texto']} | oído: {m['oido']}")
    print(f"\n{r['filas']} filas · {'todo casa' if r['ok'] else 'filas malas: ' + r['solo']}")
    if a.json:
        json.dump(r, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(0 if r['ok'] else 1)


if __name__ == '__main__':
    main()
