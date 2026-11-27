#!/usr/bin/env python3
"""EL MOVIMIENTO DEL ORIGINAL (decisión 19-nov-2026): un calco copia las
animaciones del original tal cual y solo cambia el estilo. Ningún golpe ni movimiento de cámara donde el original no lo
tiene: si el original apenas se mueve, el nuestro apenas se mueve.

    python3 -m motor.movimiento medir <original.mp4>                         (los eventos, para mirar a mano)
    python3 -m motor.movimiento analizar <original.mp4> <guion.md> --dir <carpeta> [--hook-hasta 3.2]
    python3 -m motor.movimiento lado <proyecto> --original <original.mp4> --dir <carpeta>

1. MEDIR. La diferencia de cada fotograma con el anterior (media de |fotograma − anterior|, en gris a 90×160 y a 30 fps).
   Los picos de 10 o más, separados al menos 6 fotogramas, son los momentos en que pasa algo en la pantalla del original.
   Cada pico se estira a los fotogramas vecinos que también se mueven (> 4) y se clasifica:
     - «movimiento»: 3 fotogramas o más (un zoom, un barrido, una transición, algo que entra);
     - «zoom»: un corte de un fotograma que es el mismo plano más cerca o más lejos (el «punch-in» de los podcasts);
     - «corte»: un corte seco a otro plano.
2. ALINEAR POR FRASE. Whisper transcribe el original con tiempos y un claude (sonnet, solo texto) dice qué frase del
   original es qué fila de nuestro guion (prompts/alinear-original.md). Sin voz en el original, o si claude falla, se
   alinea en proporción: el hook con el hook y el resto del original con nuestro cuerpo hasta el COMENTA.
   Queda en <carpeta>/movimiento.json. La plantilla (motor/calco.py del proyecto) lo convierte en golpes con los
   tiempos de la voz buena y escribe original/mapa.json.
3. LADO A LADO (para el QA): el original se estira por tramos a nuestra línea de tiempo con las anclas de mapa.json y se
   pega a la derecha del nuestro (ffmpeg hstack, con nuestro sonido): lado-a-lado.mp4. Y hojas de pares nuestro|original
   cada 0,5 s, con un marco naranja donde el nuestro lleva golpe y uno azul donde el original se mueve.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

FPS = 30
ANCHO, ALTO = 90, 160
UMBRAL = 10.0          # media de |fotograma − anterior| (0-255) para contar como pico
SEPARACION = 6         # fotogramas entre picos
VECINO = 4.0           # lo que sigue moviéndose alrededor de un pico es parte del mismo evento
CADA = 0.5             # segundos entre pares de las hojas del lado a lado
PARES_POR_HOJA = 20    # 5 × 4: diez segundos por hoja
WHISPER = Path.home() / '.cache/hyperframes/whisper/models/ggml-medium.bin'
PROMPT_ALINEAR = RAIZ / 'motor' / 'prompts' / 'alinear-original.md'
# una negrita del sistema (Arial Bold en Mac y Windows); sin ninguna, la de Pillow
FUENTE = None


def _letra(n):
    from PIL import ImageFont
    global FUENTE
    if FUENTE is None:
        sys.path.insert(0, str(RAIZ)) if str(RAIZ) not in sys.path else None
        from motor import plataforma
        FUENTE = plataforma.fuente_negrita() or ''
    try:
        return ImageFont.truetype(FUENTE, n) if FUENTE else ImageFont.load_default(n)
    except (OSError, TypeError):
        return ImageFont.load_default()


def corre(orden, timeout=1800, **kw):
    return subprocess.run([str(x) for x in orden], capture_output=True, timeout=timeout, **kw)


def duracion(video):
    r = corre(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video], text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


# ── 1. medir ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def fotogramas_gris(video):
    r = corre(['ffmpeg', '-v', 'error', '-i', video, '-vf', f'fps={FPS},scale={ANCHO}:{ALTO},format=gray',
               '-f', 'rawvideo', '-'])
    if r.returncode or not r.stdout:
        raise RuntimeError(f'ffmpeg no ha podido leer {video}: {r.stderr.decode(errors="replace")[-300:]}')
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, ALTO, ANCHO).astype(np.float32)


def es_zoom(a, b):
    """¿b es a más cerca (o más lejos), sin moverse? Devuelve (dirección, escala) o None."""
    from PIL import Image

    def corr(x, y):
        x, y = x - x.mean(), y - y.mean()
        n = float(np.sqrt((x * x).sum() * (y * y).sum()))
        return float((x * y).sum() / n) if n else 0.0

    def recortes(img, s):
        """El recorte de 1/s del plano, centrado o desplazado (el punch-in no siempre va al centro)."""
        h, w = int(round(ALTO / s)), int(round(ANCHO / s))
        for dy in range(-((ALTO - h) // 2), (ALTO - h) // 2 + 1, 3):
            for dx in range(-((ANCHO - w) // 2), (ANCHO - w) // 2 + 1, 3):
                y0, x0 = (ALTO - h) // 2 + dy, (ANCHO - w) // 2 + dx
                im = Image.fromarray(img[y0:y0 + h, x0:x0 + w].astype(np.uint8)).resize((ANCHO, ALTO), Image.BILINEAR)
                yield np.asarray(im, np.float32)

    base = corr(a, b)
    mejor = (base, None, 1.0)
    for s in np.arange(1.05, 1.9, 0.05):
        for dire, x, y in (('dentro', a, b), ('fuera', b, a)):
            for r in recortes(x, s):
                c = corr(r, y)
                if c > mejor[0]:
                    mejor = (c, dire, round(float(s), 2))
    c, dire, s = mejor
    return (dire, s) if dire and c >= 0.8 and c - base >= 0.12 else None


def eventos(video):
    """Lo que pasa en la pantalla del original: [{t, t0, t1, frames, fuerza, tipo, escala?}] en segundos del original."""
    fr = fotogramas_gris(video)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))   # d[i]: del fotograma i al i+1 (el i+1 sale en (i+1)/FPS)
    picos = []
    for i in np.argsort(-d):
        if d[i] < UMBRAL:
            break
        if all(abs(int(i) - j) >= SEPARACION for j in picos):
            picos.append(int(i))
    picos.sort()
    tramos = []
    for i in picos:
        a = i
        while a > 0 and i - a < 15 and d[a - 1] > VECINO:
            a -= 1
        b = i
        while b < len(d) - 1 and b - i < 15 and d[b + 1] > VECINO:
            b += 1
        if tramos and a <= tramos[-1]['b'] + 2:          # se toca con el anterior: es el mismo movimiento
            t = tramos[-1]
            t['b'] = max(t['b'], b)
            if d[i] > d[t['i']]:
                t['i'] = i
        else:
            tramos.append({'a': a, 'b': b, 'i': i})
    out = []
    for t in tramos:
        n = t['b'] - t['a'] + 1
        e = {'t': round((t['i'] + 1) / FPS, 3), 't0': round(t['a'] / FPS, 3), 't1': round((t['b'] + 1) / FPS, 3),
             'frames': n, 'fuerza': round(float(d[t['i']]), 1)}
        if n >= 3:
            e['tipo'] = 'movimiento'
        else:
            z = es_zoom(fr[t['a']], fr[t['b'] + 1])
            e['tipo'] = 'zoom' if z else 'corte'
            if z:
                e['direccion'], e['escala'] = z
        out.append(e)
    return out, round(float(np.median(d)), 2) if len(d) else 0.0


# ── 2. alinear por frase ─────────────────────────────────────────────────────────────────────────────────────────────
def frases(video, carpeta):
    """Whisper con tiempos: [{s, e, texto}]. Vacío si el original no tiene voz."""
    if not WHISPER.exists():
        return []
    wav = Path(carpeta) / 'original-entero.wav'
    corre(['ffmpeg', '-v', 'error', '-y', '-i', video, '-ar', 16000, '-ac', 1, wav])
    if not wav.exists():
        return []
    r = corre(['whisper-cli', '-m', WHISPER, '-l', 'auto', '-np', '-f', wav], text=True, timeout=3600)
    hms = lambda x: sum(float(p) * 60 ** k for k, p in enumerate(reversed(x.split(':'))))
    out = []
    for m in re.finditer(r'\[(\d+:\d+:[\d.]+) --> (\d+:\d+:[\d.]+)\]\s*(.+)', r.stdout or ''):
        texto = m.group(3).strip()
        if texto and not re.fullmatch(r'[\[(♪].*[\])♪]|\W*', texto):     # [Música], (aplausos), ♪
            out.append({'s': round(hms(m.group(1)), 2), 'e': round(hms(m.group(2)), 2), 'texto': texto})
    return out


def filas_guion(guion):
    """Las filas VOZ | PANTALLA del guion con su número (el mismo que les da preparar.py) y su bloque."""
    filas, bloque = [], ''
    for linea in Path(guion).read_text(encoding='utf-8').splitlines():
        if linea.startswith('## '):
            bloque = linea[3:].split('·')[0].strip()
            continue
        if not linea.startswith('|'):
            continue
        c = [x.strip() for x in linea.strip().strip('|').split('|')]
        if len(c) != 2 or c[0] in ('VOZ', '') or set(c[0]) <= set('-: '):
            continue
        filas.append({'n': len(filas) + 1, 'bloque': bloque, 'voz': c[0]})
    return filas


def alinear(fr, filas, carpeta, modelo='sonnet'):
    """[[frase, fila]] en orden, o [] si no se puede. Cada frase del original, con la fila nuestra que dice lo mismo."""
    if not fr or not filas:
        return []
    from motor import claude_headless
    salida = Path(carpeta) / 'alineado.json'
    if not salida.exists():
        r = claude_headless.ejecutar(
            PROMPT_ALINEAR,
            {'FRASES': '\n'.join(f'{i}. [{f["s"]:.1f}-{f["e"]:.1f} s] {f["texto"]}' for i, f in enumerate(fr)),
             'FILAS': '\n'.join(f'{f["n"]}. ({f["bloque"]}) {f["voz"]}' for f in filas), 'SALIDA': salida},
            cwd=carpeta, add_dirs=[carpeta], modelo=modelo, permisos='acceptEdits', salida_esperada=salida,
            timeout=900, herramientas=['Write'], traza=Path(carpeta) / 'alinear.jsonl')
        if not isinstance(r.datos, dict):
            return []
    try:
        pares = json.loads(salida.read_text(encoding='utf-8')).get('parejas') or []
    except (OSError, ValueError):
        return []
    nums = {f['n'] for f in filas}
    out, ultima = [], 0
    for p in sorted((p for p in pares if isinstance(p, list) and len(p) == 2), key=lambda p: p[0]):
        j, n = p
        if not (isinstance(j, int) and isinstance(n, int)) or not 0 <= j < len(fr) or n not in nums or n < ultima:
            continue                                     # fuera de rango o hacia atrás: no sirve de ancla
        out.append([j, n])
        ultima = n
    return out


def hojas_original(video, carpeta, dur):
    """Hojas del original entero, un fotograma cada 0,5 s con su segundo (para las escenas: qué enseña cada tramo)."""
    from PIL import Image, ImageDraw, ImageFont
    carpeta = Path(carpeta)
    tmp = carpeta / 'fotos-original'
    tmp.mkdir(parents=True, exist_ok=True)
    for f in tmp.glob('*.png'):
        f.unlink()
    corre(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', f'fps={1 / CADA:g},scale=180:320', tmp / 'f%04d.png'])
    fotos = sorted(tmp.glob('f*.png'))
    letra = _letra(20)
    hojas = []
    for k in range(0, len(fotos), PARES_POR_HOJA):
        grupo = fotos[k:k + PARES_POR_HOJA]
        hoja = Image.new('RGB', (5 * 184, 4 * 350), (20, 20, 20))
        dib = ImageDraw.Draw(hoja)
        for n, f in enumerate(grupo):
            x, y = (n % 5) * 184 + 2, (n // 5) * 350 + 28
            hoja.paste(Image.open(f).convert('RGB'), (x, y))
            dib.text((x + 4, y - 26), f'{(k + n) * CADA:.1f} s', font=letra, fill=(255, 255, 255))
        ruta = carpeta / f'hoja-original-{k // PARES_POR_HOJA + 1}.png'
        hoja.save(ruta)
        hojas.append(str(ruta))
    return hojas


def analizar(original, guion, carpeta, hook_hasta_s=None, modelo='sonnet'):
    """Deja <carpeta>/movimiento.json (si ya está, lo devuelve)."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / 'movimiento.json'
    if salida.exists():
        return json.loads(salida.read_text(encoding='utf-8'))
    original = Path(original)
    if not original.exists() or not original.stat().st_size:
        d = {'sin_original': f'no está el vídeo original ({original})'}
        salida.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        return d
    dur = duracion(original)
    ev, mediana = eventos(original)
    fr = frases(original, carpeta)
    filas = filas_guion(guion)
    pares = alinear(fr, filas, carpeta, modelo=modelo)
    d = {'original': str(original), 'duracion': round(dur, 3), 'umbral': UMBRAL, 'separacion_frames': SEPARACION,
         'mediana_diferencia': mediana, 'hook_hasta_s': hook_hasta_s, 'eventos': ev, 'frases': fr,
         'filas': [{'n': f['n'], 'bloque': f['bloque']} for f in filas], 'parejas': pares,
         'alineado': 'frases' if pares else 'proporcional', 'hojas': hojas_original(original, carpeta, dur)}
    salida.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    return d


def resumen(d):
    """Una línea para los avisos y el QA."""
    if not d or d.get('sin_original'):
        return f'sin original: {(d or {}).get("sin_original", "no se ha analizado")}'
    ev = d.get('eventos') or []
    cuenta = {k: sum(1 for e in ev if e['tipo'] == k) for k in ('movimiento', 'zoom', 'corte')}
    return (f'original de {d["duracion"]:.1f} s: {cuenta["movimiento"]} movimientos, {cuenta["zoom"]} zooms de corte y '
            f'{cuenta["corte"]} cortes (mediana {d.get("mediana_diferencia")}); alineado por {d.get("alineado")}')


def bloque_escenas(d):
    """Lo que se le cuenta a prompts/escenas.md: qué fila nuestra corresponde a qué segundos del original."""
    if not d or d.get('sin_original'):
        return f'(sin datos del original: {(d or {}).get("sin_original", "no se ha analizado")}. Esta regla no aplica.)'
    fr, L = d.get('frases') or [], [resumen(d)]
    L.append('Hojas del original entero (un fotograma cada 0,5 s, con su segundo): ' + ', '.join(d.get('hojas') or []))
    if d.get('parejas'):
        por_fila = {}
        for j, n in d['parejas']:
            por_fila.setdefault(n, []).append(fr[j])
        for n in sorted(por_fila):
            s, e = min(f['s'] for f in por_fila[n]), max(f['e'] for f in por_fila[n])
            dentro = [x for x in d['eventos'] if s - 0.2 <= x['t'] <= e + 0.2 and x['tipo'] != 'corte']
            mov = '; '.join(f'{x["tipo"]} en {x["t"]:.1f} s' for x in dentro) or 'sin movimiento de cámara'
            L.append(f'- fila {n}: original del {s:.1f} al {e:.1f} s ({mov})')
    else:
        L.append('No se ha podido alinear frase a frase (el original no tiene voz o no se ha entendido): el hook del '
                 'original va con nuestro hook y el resto, en el mismo orden, con nuestro cuerpo.')
    return '\n'.join(L)


# ── 3. lado a lado ───────────────────────────────────────────────────────────────────────────────────────────────────
def _anclas_limpias(anclas, dur_o):
    out = []
    for o, u in anclas:
        o = min(max(0.0, float(o)), dur_o)
        if not out or (o - out[-1][0] >= 0.1 and u - out[-1][1] >= 0.05):
            out.append((o, float(u)))
    return out


def estira_original(original, anclas, dur_u, destino, ancho=540, alto=960):
    """El original estirado por tramos a nuestra línea de tiempo (cada tramo entre anclas a su velocidad)."""
    dur_o = duracion(original)
    A = _anclas_limpias(anclas, dur_o)
    if len(A) < 2:
        A = [(0.0, 0.0), (dur_o, min(dur_o, dur_u))]
    tramos = list(zip(A, A[1:]))
    partes, etiquetas = [], []
    for k, ((o0, u0), (o1, u1)) in enumerate(tramos):
        f = (u1 - u0) / (o1 - o0)
        partes.append(f'[s{k}]trim=start={o0:.3f}:end={o1:.3f},setpts=(PTS-STARTPTS)*{f:.5f},'
                      f'scale={ancho}:{alto}:force_original_aspect_ratio=decrease,pad={ancho}:{alto}:(ow-iw)/2:(oh-ih)/2,'
                      f'setsar=1,fps={FPS}[p{k}]')
        etiquetas.append(f'[p{k}]')
    fc = (f'[0:v]split={len(tramos)}' + ''.join(f'[s{k}]' for k in range(len(tramos))) + ';' + ';'.join(partes) + ';'
          + ''.join(etiquetas) + f'concat=n={len(tramos)}:v=1:a=0,'
          + f'tpad=stop_mode=clone:stop_duration={max(0.0, dur_u - A[-1][1]) + 1:.2f},trim=duration={dur_u:.3f}[v]')
    r = corre(['ffmpeg', '-v', 'error', '-y', '-i', original, '-filter_complex', fc, '-map', '[v]', '-an',
               '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', destino], text=True)
    if r.returncode:
        raise RuntimeError(f'no he podido estirar el original: {r.stderr[-400:]}')
    return destino


def lado_a_lado(proyecto, original, carpeta, mp4=None):
    """lado-a-lado.mp4 (nuestro | original alineado) y hojas de pares cada 0,5 s. Devuelve {mp4, hojas, texto}."""
    from PIL import Image, ImageDraw, ImageFont
    proyecto, carpeta = Path(proyecto), Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    mp4 = Path(mp4 or proyecto / 'reel-final.mp4')
    mapa = json.loads((proyecto / 'original' / 'mapa.json').read_text(encoding='utf-8'))
    dur_u = duracion(mp4)
    estirado = estira_original(original, mapa['anclas'], dur_u, carpeta / 'original-alineado.mp4')
    W, H, BANDA = 540, 960, 84
    banda = Image.new('RGB', (2 * W, BANDA), (18, 14, 12))
    db = ImageDraw.Draw(banda)
    for i, t in enumerate(('NUESTRO', 'ORIGINAL (alineado por frase)')):
        db.text((i * W + W / 2, BANDA / 2), t, font=_letra(34), fill=(255, 255, 255), anchor='mm')
    banda.save(carpeta / 'banda.png')
    lado = carpeta / 'lado-a-lado.mp4'
    fc = (f'[0:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1[a];'
          f'[1:v]fps={FPS},setsar=1[b];[a][b]hstack,pad={2 * W}:{H + BANDA}:0:{BANDA}[c];[c][2:v]overlay=0:0,format=yuv420p[v]')
    r = corre(['ffmpeg', '-v', 'error', '-y', '-i', mp4, '-i', estirado, '-loop', 1, '-i', carpeta / 'banda.png',
               '-filter_complex', fc, '-map', '[v]', '-map', '0:a?', '-t', f'{dur_u:.3f}', '-c:v', 'libx264',
               '-preset', 'medium', '-crf', '24', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', lado], text=True)
    if r.returncode:
        raise RuntimeError(f'no he podido hacer el lado a lado: {r.stderr[-400:]}')
    # las hojas de pares
    fotos = carpeta / 'pares'
    fotos.mkdir(exist_ok=True)
    for f in fotos.glob('*.png'):
        f.unlink()
    corre(['ffmpeg', '-v', 'error', '-y', '-i', lado, '-vf', f'fps={1 / CADA:g},crop={2 * W}:{H}:0:{BANDA},scale=360:320',
           fotos / 'p%04d.png'])
    golpes = [g['t'] for g in mapa.get('golpes') or []]
    suyos = [e['u'] for e in mapa.get('eventos') or [] if e.get('u') is not None and e['tipo'] != 'corte']
    letra = _letra(20)
    hojas, lista = [], sorted(fotos.glob('p*.png'))
    for k in range(0, len(lista), PARES_POR_HOJA):
        hoja = Image.new('RGB', (5 * 372, 4 * 360), (20, 20, 20))
        dib = ImageDraw.Draw(hoja)
        for n, f in enumerate(lista[k:k + PARES_POR_HOJA]):
            t = (k + n) * CADA
            x, y = (n % 5) * 372 + 6, (n // 5) * 360 + 34
            hoja.paste(Image.open(f).convert('RGB'), (x, y))
            if any(abs(t - g) <= CADA / 2 for g in golpes):
                dib.rectangle((x - 4, y - 4, x + 183, y + 323), outline=(254, 120, 30), width=4)
            if any(abs(t - s) <= CADA / 2 for s in suyos):
                dib.rectangle((x + 177, y - 4, x + 363, y + 323), outline=(40, 140, 255), width=4)
            dib.text((x + 2, y - 30), f'{t:.1f} s', font=letra, fill=(255, 255, 255))
        ruta = carpeta / f'lado-{k // PARES_POR_HOJA + 1}.png'
        hoja.save(ruta)
        hojas.append(str(ruta))
    # lo que se mueve en el nuestro sin pareja en el original (informativo: el QA lo mira en las hojas)
    nuestros, _ = eventos(mp4)
    inicios = mapa.get('inicios_escena') or []
    sin_pareja = [e for e in nuestros if e['tipo'] != 'corte'
                  and not any(abs(e['t'] - s) <= 0.4 for s in suyos)
                  and not any(-0.1 <= e['t'] - s <= 0.4 for s in inicios)]
    L = [f'Vídeo lado a lado (nuestro a la izquierda, el original a la derecha estirado a nuestra línea de tiempo '
         f'frase a frase, con nuestro sonido): {lado}',
         f'Hojas de pares nuestro|original, uno cada {CADA:g} s ({PARES_POR_HOJA} por hoja; marco NARANJA a la izquierda = '
         f'el nuestro lleva un golpe ahí; marco AZUL a la derecha = el original se mueve ahí): ' + ', '.join(hojas),
         f'Alineado: {mapa.get("alineado")} · {mapa.get("resumen", "")}',
         'Golpes del nuestro (todos copiados de un movimiento del original): '
         + ('; '.join(f'{g["tipo"]} {g["t"]:.2f} s ← original {g["o"]:.2f} s ({g["de"]})' for g in mapa.get('golpes') or [])
            or 'ninguno (el original no se mueve en lo dibujado)'),
         'Movimientos del original en nuestra línea de tiempo: '
         + ('; '.join(f'{e["tipo"]} {e["u"]:.2f} s (original {e["t"]:.2f} s)' for e in mapa.get('eventos') or []
                      if e.get('u') is not None) or 'ninguno'),
         'Movimientos fuertes del nuestro que no tienen pareja en el original ni son un cambio de escena (míralos): '
         + ('; '.join(f'{e["tipo"]} {e["t"]:.2f} s (fuerza {e["fuerza"]})' for e in sin_pareja) or 'ninguno')]
    return {'mp4': str(lado), 'hojas': hojas, 'texto': '\n'.join(L), 'sin_pareja': len(sin_pareja)}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    s = ap.add_subparsers(dest='orden', required=True)
    x = s.add_parser('medir'); x.add_argument('video')
    x = s.add_parser('analizar'); x.add_argument('original'); x.add_argument('guion'); x.add_argument('--dir', required=True)
    x.add_argument('--hook-hasta', type=float); x.add_argument('--modelo', default='sonnet')
    x = s.add_parser('lado'); x.add_argument('proyecto'); x.add_argument('--original', required=True)
    x.add_argument('--dir', required=True); x.add_argument('--mp4')
    a = ap.parse_args()
    if a.orden == 'medir':
        ev, med = eventos(a.video)
        print(f'mediana {med} · {len(ev)} eventos')
        for e in ev:
            print(f'  {e["t"]:7.2f} s  {e["tipo"]:<10} {e["frames"]:>2} fotogramas  fuerza {e["fuerza"]}'
                  + (f'  {e["direccion"]} ×{e["escala"]}' if e.get('escala') else ''))
    elif a.orden == 'analizar':
        d = analizar(a.original, a.guion, a.dir, a.hook_hasta, a.modelo)
        print(resumen(d)); print(bloque_escenas(d))
    else:
        print(lado_a_lado(a.proyecto, a.original, a.dir, a.mp4)['texto'])
