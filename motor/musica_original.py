#!/usr/bin/env python3
"""LA MÚSICA DEL ORIGINAL (decisión 22-nov-2026).

Se separa la voz de la música del reel original con demucs, se mide a qué distancia suena su música de su voz y se pone la música
debajo de NUESTRA voz a esa misma distancia. Si el original no lleva música, el nuestro tampoco. Solo si falta el
original o falla la separación vuelve la música de la cuenta (estilo.musica de cuenta.yaml).

    python3 -m motor.musica_original ORIGINAL.mp4 REEL.mp4 --out DIR      # imprime el JSON del resultado

Interfaz para video.py: preparar(original, reel, out) -> {'musica': ruta|None, 'volumen_db': float, 'sin_musica': bool,
'medidas': {...}} o None si no se puede (sin original, sin demucs o demucs falla).
demucs (opcional): FABRICA_DEMUCS, o `demucs` en el PATH (licencia MIT). Instalarlo: python3 -m venv <venv> &&
<venv>/bin/pip install demucs.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

FF = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
DEMUCS = Path(os.environ.get('FABRICA_DEMUCS') or shutil.which('demucs') or '~/.venv-demucs/bin/demucs').expanduser()
SIN_MUSICA = -45.0    # LUFS de la pista sin voz por debajo de los cuales el original no lleva música (ruido de separar)
TOPE = (-40.0, -6.0)  # la música nunca por debajo ni por encima de esto (LUFS), por si una medida sale rara


def _sh(cmd, **kw):
    return subprocess.run([str(x) for x in cmd], capture_output=True, text=True, **kw)


def lufs(f):
    r = _sh([FF, '-v', 'info', '-i', f, '-vn', '-af', 'ebur128', '-f', 'null', '-'])
    m = re.findall(r'^\s+I:\s+(-?[\d.]+) LUFS', r.stderr, re.M)
    if not m:
        raise RuntimeError(f'ebur128 no midió {f}: {r.stderr[-300:]}')
    return float(m[-1])


def preparar(original, reel, out, log=print):
    original, reel, out = Path(original), Path(reel), Path(out)
    if not original.exists():
        log(f'música del original: no está {original}')
        return None
    if not DEMUCS.exists():
        log(f'música del original: no está demucs en {DEMUCS}')
        return None
    out.mkdir(parents=True, exist_ok=True)
    wav = out / 'original.wav'
    r = _sh([FF, '-v', 'error', '-y', '-i', original, '-vn', '-ac', '2', '-ar', '44100', wav])
    if r.returncode:
        log(f'música del original: ffmpeg no sacó el audio ({r.stderr[-200:]})')
        return None
    dd = out / 'demucs'
    r = _sh([DEMUCS, '-n', 'htdemucs', '--two-stems=vocals', '-d', 'cpu', '-o', dd, wav], timeout=1800)
    voc, mus = dd / 'htdemucs' / 'original' / 'vocals.wav', dd / 'htdemucs' / 'original' / 'no_vocals.wav'
    if r.returncode or not mus.exists():
        log(f'música del original: demucs falló ({(r.stderr or r.stdout)[-300:]})')
        return None
    V_o, M_o, V_n = lufs(voc), lufs(mus), lufs(reel)
    medidas = {'voz_original': V_o, 'musica_original': M_o, 'voz_nuestra': V_n, 'distancia_db': round(V_o - M_o, 1)}
    if M_o < SIN_MUSICA:
        res = {'musica': None, 'volumen_db': 0.0, 'sin_musica': True, 'medidas': medidas}
    else:
        objetivo = max(TOPE[0], min(TOPE[1], V_n - (V_o - M_o)))   # la misma distancia con nuestra voz
        salida = out / 'musica-original.wav'
        r = _sh([FF, '-v', 'error', '-y', '-i', mus, '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', salida])
        if r.returncode:
            log(f'música del original: ffmpeg no escribió la música ({r.stderr[-200:]})')
            return None
        medidas['musica_objetivo'] = round(objetivo, 1)
        res = {'musica': str(salida), 'volumen_db': round(objetivo - M_o, 1), 'sin_musica': False, 'medidas': medidas}
    (out / 'musica-original.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    log('música del original: ' + ('el original no lleva música: el nuestro va sin música' if res['sin_musica'] else
        f'voz {V_o:.1f} / música {M_o:.1f} LUFS en el original ({V_o - M_o:.1f} dB de distancia); nuestra voz '
        f'{V_n:.1f} → música a {res["volumen_db"]:+.1f} dB'))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('original')
    ap.add_argument('reel', help='nuestro render con la voz sola (reel.mp4, antes de exportar)')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    res = preparar(a.original, a.reel, a.out, log=lambda s: print(s, file=sys.stderr))
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(0 if res else 2)


if __name__ == '__main__':
    main()
