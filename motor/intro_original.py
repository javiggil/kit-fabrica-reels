#!/usr/bin/env python3
"""LA INTRO CON EL CLIP ORIGINAL (decisión 23-nov-2026).

Cuando lo que hace fuerte la noticia es que lo dice alguien famoso con su voz, el vídeo arranca con ese trozo del
original (su imagen y su audio), recortado a vertical sobre un fondo desenfocado del mismo vídeo, con subtítulos en
español en Montserrat Black y la cita «vídeo: …». Después entra X. La pide la ficha del guion con una línea:

    - **Intro original:** {"fuente": URL o ruta, "desde": 0, "hasta": 10.1, "recorte": [x, y, ancho, alto],
                           "cita": "vídeo: CNBC", "titular": "…", "subtitulos": [[t0, t1, "texto"], ...]}

(`recorte` en píxeles del vídeo fuente; sin él, el vídeo entero; los tiempos de los subtítulos, desde el inicio del trozo).
video.py la monta en la fase de exportar y la pega delante de reel-final.mp4.

    python3 -m motor.intro_original GUION.md --reel reel-final.mp4 --dir <carpeta>   # monta y pega (prueba a mano)
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FF = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
FUENTE = RAIZ / 'plantillas' / 'dupla' / 'motor' / 'fuentes' / 'montserrat-latin.woff2'
PLEX = RAIZ / 'plantillas' / 'dupla' / 'motor' / 'fuentes' / 'plexmono-700-latin.woff2'
W, H, FPS, NIVEL = 1080, 1920, 60, -9.0
INTRO_RE = re.compile(r'^- \*\*Intro original:\*\*\s*(\{.*\})\s*$', re.M)


def spec_de(guion_texto):
    m = INTRO_RE.search(guion_texto)
    return json.loads(m.group(1)) if m else None


def _sh(cmd, **kw):
    r = subprocess.run([str(x) for x in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(f'{Path(str(cmd[0])).name} falló: {(r.stderr or r.stdout)[-400:]}')
    return r


def bajar(fuente, dir_):
    if Path(fuente).exists():
        return Path(fuente)
    out = dir_ / 'fuente.mp4'
    if out.exists():
        return out
    if 'instagram.com' in fuente:
        from motor.chrome_radar import asegurar_chrome   # la sesión de Instagram vive en el Chrome del radar (9222)
        if not asegurar_chrome():
            raise RuntimeError('no se puede abrir el Chrome del radar (9222) para bajar el reel')
        _sh(['node', RAIZ / 'radar' / 'baja.mjs', fuente, out, dir_ / '.cookies.txt'], timeout=600)
    else:
        _sh(['yt-dlp', '--no-warnings', '--no-playlist', '-f', 'bv*[height<=1080]+ba/b', '--merge-output-format', 'mp4',
             '-o', out, fuente], timeout=900)
    return out


def tarjeta(texto, salida, tam=62, fuente=FUENTE, peso=900, caja=True, fondo=(255, 255, 255, 255), tinta=(20, 20, 40, 255)):
    """Un PNG con el texto (Montserrat Black) en una caja blanca con borde, como los rótulos de la plantilla."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(str(fuente), tam)
    try:
        f.set_variation_by_axes([peso])
    except Exception:  # noqa: BLE001 · la de Plex no es variable
        pass
    lineas, actual = [], ''
    for w in texto.split():
        prueba = (actual + ' ' + w).strip()
        if f.getlength(prueba) > W - 200 and actual:
            lineas.append(actual); actual = w
        else:
            actual = prueba
    lineas.append(actual)
    alto_l = int(tam * 1.18)
    ancho = int(max(f.getlength(l) for l in lineas)) + 56
    alto = alto_l * len(lineas) + 34
    im = Image.new('RGBA', (ancho + 10, alto + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if caja:
        d.rectangle([8, 8, ancho + 8, alto + 8], fill=(20, 20, 40, 115))          # sombra
        d.rectangle([0, 0, ancho, alto], fill=fondo, outline=(20, 20, 40, 255), width=5)
    for i, l in enumerate(lineas):
        x = (ancho - f.getlength(l)) / 2
        d.text((x, 14 + i * alto_l), l, font=f, fill=tinta)
    im.save(salida)
    return im.size


def lufs(f):
    r = subprocess.run([FF, '-hide_banner', '-nostats', '-i', str(f), '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'^\s+I:\s+(-?[\d.]+) LUFS', r.stderr, re.M)
    return float(m[-1]) if m else None


def construir(spec, dir_, log=print, aviso=None):
    dir_ = Path(dir_); dir_.mkdir(parents=True, exist_ok=True)
    src = bajar(spec['fuente'], dir_)
    t0, t1 = float(spec.get('desde', 0)), float(spec['hasta'])
    dur = t1 - t0
    x, y, w, h = spec.get('recorte') or [0, 0, 0, 0]
    crop = f'crop={w}:{h}:{x}:{y},' if w and h else ''
    # las tarjetas: la cita y los subtítulos
    entradas, filtros = [], []
    cita = dir_ / 'cita.png'
    tarjeta(spec.get('cita', ''), cita, tam=30, fuente=PLEX, caja=True)
    fg_y = 705                    # titular (300-600), cinta (612-695), clip, subtítulos (1170)
    fg_y_banda = 612
    # el titular traducido, grande y arriba, todo el clip (que se entienda sin voz; QA del 23-nov-2026)
    extras = []
    if spec.get('titular'):
        tit = dir_ / 'titular.png'; tarjeta(spec['titular'].upper(), tit, tam=60); extras.append((tit, '(W-w)/2', 300))
    # la cinta de última hora del medio, traducida, bajo el clip (QA del 23-nov-2026)
    if spec.get('banda'):
        ba = dir_ / 'banda.png'; tarjeta(spec['banda'].upper(), ba, tam=40, fondo=(204, 20, 30, 255), tinta=(255, 255, 255, 255))
        extras.append((ba, '(W-w)/2', fg_y_banda))
    if aviso:
        av = dir_ / 'aviso.png'; tarjeta(aviso, av, tam=24, fuente=PLEX, caja=True); extras.append((av, '(W-w)/2', 1790))
    subs = []
    for i, (a, b, texto) in enumerate(spec.get('subtitulos') or []):
        png = dir_ / f'sub-{i:02d}.png'
        subs.append((png, float(a), float(b), tarjeta(texto, png)))
    # vídeo: fondo desenfocado del mismo trozo + el recorte nítido en el centro
    v = (f'[0:v]trim={t0}:{t1},setpts=PTS-STARTPTS,{crop}split=2[a][b];'
         f'[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,eq=brightness=-0.18[fondo];'
         f'[b]scale={W}:-2[nitido];[fondo][nitido]overlay=0:{fg_y}[v0];'
         f'[v0][1:v]overlay=50:236[v1]')
    ultimo = 'v1'
    for j, (png, ox, oy) in enumerate(extras):
        v += f';[{ultimo}][{j + 2}:v]overlay={ox}:{oy}[e{j}]'
        ultimo = f'e{j}'
    for i, (png, a, b, (sw, sh)) in enumerate(subs):
        v += f';[{ultimo}][{i + 2 + len(extras)}:v]overlay=(W-w)/2:1170:enable=\'between(t,{a:.2f},{b:.2f})\'[s{i}]'
        ultimo = f's{i}'
    v += f';[{ultimo}]fps={FPS},format=yuv420p[vout]'
    a = f'[0:a]atrim={t0}:{t1},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo[aout]'
    crudo = dir_ / 'intro-crudo.mp4'
    cmd = [FF, '-v', 'error', '-y', '-i', src, '-loop', '1', '-i', cita]
    for png, *_ in extras:
        cmd += ['-loop', '1', '-i', png]
    for png, *_ in subs:
        cmd += ['-loop', '1', '-i', png]
    cmd += ['-filter_complex', v + ';' + a, '-map', '[vout]', '-map', '[aout]', '-t', f'{dur:.3f}',
            '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', crudo]
    _sh(cmd, timeout=900)
    # el audio, al mismo nivel que el reel (exportar.sh deja -9 LUFS)
    medido = lufs(crudo)
    intro = dir_ / 'intro.mp4'
    gan = (NIVEL - medido) if medido is not None else 0
    _sh([FF, '-v', 'error', '-y', '-i', crudo, '-c:v', 'copy', '-af', f'volume={gan:.1f}dB,alimiter=limit=0.87',
         '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', intro], timeout=600)
    log(f'intro original: {dur:.1f} s de {spec["fuente"]} ({len(subs)} subtítulos, audio {medido} → {NIVEL} LUFS)')
    return intro


def pegar(intro, reel, salida):
    """intro + reel en un solo MP4 (1080×1920, 60 fps, audio 48 kHz estéreo)."""
    tmp = Path(str(salida) + '.tmp.mp4')
    _sh([FF, '-v', 'error', '-y', '-i', intro, '-i', reel, '-filter_complex',
         f'[0:v]fps={FPS},scale={W}:{H},setsar=1[v0];[1:v]fps={FPS},scale={W}:{H},setsar=1[v1];'
         '[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a0];[1:a]aformat=sample_rates=48000:channel_layouts=stereo[a1];'
         '[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]',
         '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
         '-movflags', '+faststart', tmp], timeout=1800)
    tmp.replace(salida)
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('guion')
    ap.add_argument('--reel', help='reel-final.mp4 al que pegarla (sin él, solo monta intro.mp4)')
    ap.add_argument('--dir', required=True)
    ap.add_argument('--salida', help='por defecto, encima de --reel')
    a = ap.parse_args()
    spec = spec_de(Path(a.guion).read_text(encoding='utf-8'))
    if not spec:
        sys.exit('la ficha no lleva «Intro original»')
    intro = construir(spec, a.dir)
    if a.reel:
        print(pegar(intro, a.reel, a.salida or a.reel))
    else:
        print(intro)


if __name__ == '__main__':
    main()
