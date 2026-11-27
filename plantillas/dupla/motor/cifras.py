"""Parte las cifras que el transcriptor junta en una palabra («30%.», «0,6.», «4%», «1.200€») en las palabras que se dicen
(«treinta por ciento.»), repartiendo su tiempo por letras. Sin esto, «por ciento» dura 0,06 s o se queda colgado en el
subtítulo hasta el final (vídeos 003 y 004, 3-nov-2026). Lo llama preparar.py justo después de transcribir."""
import re

U = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez', 'once', 'doce', 'trece',
     'catorce', 'quince', 'dieciséis', 'diecisiete', 'dieciocho', 'diecinueve', 'veinte', 'veintiuno', 'veintidós',
     'veintitrés', 'veinticuatro', 'veinticinco', 'veintiséis', 'veintisiete', 'veintiocho', 'veintinueve']
D = {3: 'treinta', 4: 'cuarenta', 5: 'cincuenta', 6: 'sesenta', 7: 'setenta', 8: 'ochenta', 9: 'noventa'}
C = {1: 'ciento', 2: 'doscientos', 3: 'trescientos', 4: 'cuatrocientos', 5: 'quinientos', 6: 'seiscientos',
     7: 'setecientos', 8: 'ochocientos', 9: 'novecientos'}


def entero(n):
    if n < 30: return U[n].split()
    if n < 100: return [D[n // 10]] + (['y'] + entero(n % 10) if n % 10 else [])
    if n == 100: return ['cien']
    if n < 1000: return [C[n // 100]] + (entero(n % 100) if n % 100 else [])
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        return (['mil'] if m == 1 else entero(m) + ['mil']) + (entero(r) if r else [])
    m, r = divmod(n, 1_000_000)
    return (['un', 'millón'] if m == 1 else entero(m) + ['millones']) + (entero(r) if r else [])


def dicho(cifra):
    """«0,35%» → cero coma treinta y cinco por ciento; «1.200€» → mil doscientos euros. None si no es una cifra."""
    m = re.fullmatch(r'(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?\s*(%|€|\$)?', cifra)
    if not m: return None
    ent, dec, sim = m.groups()
    pal = entero(int(ent.replace('.', '')))
    if dec:
        pal += ['coma'] + (['cero'] * (len(dec) - len(dec.lstrip('0'))) + entero(int(dec)) if dec.strip('0') else ['cero'])
    pal += {'%': ['por', 'ciento'], '€': ['euros'], '$': ['dólares'], None: []}[sim]
    return pal


def parte(palabras):
    out = []
    for w in palabras:
        m = re.fullmatch(r'([¿¡]?)([\d.,]*\d\s*[%€$]?)([.,;:!?]*)', w['text'])
        pal = dicho(m.group(2)) if m else None
        if not pal or len(pal) < 2:
            out.append(w); continue
        pal = [m.group(1) + pal[0]] + pal[1:-1] + [pal[-1] + m.group(3)] if len(pal) > 1 else [m.group(1) + pal[0] + m.group(3)]
        L = [len(p) for p in pal]; tot = sum(L); t = w['start']; dur = w['end'] - w['start']
        for p, l in zip(pal, L):
            e = t + dur * l / tot
            out.append({'id': '', 'text': p, 'start': round(t, 3), 'end': round(e, 3)}); t = e
    for i, w in enumerate(out): w['id'] = f'w{i}'
    return out


if __name__ == '__main__':
    for c in ['30%.', '0,6.', '4%', '0,35', '0,05', '1.200€', '25', '300', '1994', '¿0,6?']:
        print(c, '→', ' '.join(x['text'] for x in parte([{'text': c, 'start': 0, 'end': 1}])))
