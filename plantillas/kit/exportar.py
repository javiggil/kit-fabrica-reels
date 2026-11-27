#!/usr/bin/env python3
"""Deja un render listo para Instagram y el móvil.

    python kit/exportar.py reel.mp4 [musica.mp3] [volumen_db=-3]   →   reel-final.mp4 (imprime su ruta)

- Con música: la mete debajo de la voz, más baja (volumen_db) y bajando sola cuando hay voz (sidechain), entrando
  fuerte, tal cual empieza la pista, y con salida de 1,5 s al final del vídeo.
- Volumen (8-nov-2026): todo a NIVEL_LUFS (-9 por defecto) con ganancia lineal y un limitador a -1,2 dBFS, en
  varias pasadas: se mide, se sube y se vuelve a medir. Sin loudnorm: al subir tanto, su modo dinámico hace que el
  volumen respire.
- Con DUCK=0 la música no baja cuando hay voz: es la música del original, ya medida a su distancia de la voz
  (motor/musica_original.py).
- Siempre: AAC 48 kHz y +faststart (el índice del MP4 va delante: el móvil lo reproduce mientras baja).
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_comun import orden  # noqa: E402


def ff(*args, capturar=False):
    p = subprocess.run(orden(['ffmpeg', *args]), capture_output=capturar, text=True)
    if p.returncode and not capturar:
        sys.exit(f'ffmpeg falló (código {p.returncode})')
    return p


def duracion(f):
    p = subprocess.run(orden(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)]),
                       capture_output=True, text=True, check=True)
    return float(p.stdout.strip())


def mide(f):
    p = ff('-hide_banner', '-nostats', '-i', str(f), '-af', 'ebur128', '-f', 'null', '-', capturar=True)
    v = re.findall(r'^\s+I:\s+(-?[\d.]+)', p.stderr or '', re.M)
    return float(v[-1]) if v else -70.0


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ent = Path(sys.argv[1])
    sal = ent.with_name(ent.stem + '-final.mp4')
    mus = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else None
    vol = sys.argv[3] if len(sys.argv) > 3 else '-3'
    nivel = float(os.environ.get('NIVEL_LUFS') or -9)
    duck = os.environ.get('DUCK', '1')
    with tempfile.TemporaryDirectory() as tmp:
        mezcla, sube = Path(tmp) / 'mezcla.wav', Path(tmp) / 'sube.wav'
        if mus:
            dur = duracion(ent)
            fin = dur - 1.5
            ratio = 1 if duck == '0' else 2
            filtro = (f'[1:a]atrim=0:{dur},asetpts=N/SR/TB,volume={vol}dB,afade=t=out:st={fin}:d=1.5,'
                      f'aformat=sample_rates=48000:channel_layouts=stereo[m];'
                      f'[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[v1][v2];'
                      f'[m][v1]sidechaincompress=threshold=0.08:ratio={ratio}:attack=20:release=300[md];'
                      f'[v2][md]amix=inputs=2:normalize=0:duration=first[a]')
            ff('-y', '-v', 'error', '-i', str(ent), '-stream_loop', '-1', '-i', mus, '-filter_complex', filtro,
               '-map', '[a]', '-c:a', 'pcm_f32le', '-ar', '48000', str(mezcla))
        else:
            ff('-y', '-v', 'error', '-i', str(ent), '-vn', '-af', 'aformat=sample_rates=48000:channel_layouts=stereo',
               '-c:a', 'pcm_f32le', str(mezcla))
        sube.write_bytes(mezcla.read_bytes())
        gan = 0.0
        for _ in range(3):
            d = nivel - mide(sube)
            if -0.3 < d < 0.3:          # dentro de 0,3 LU vale
                break
            gan += d
            ff('-y', '-v', 'error', '-i', str(mezcla), '-af', f'volume={gan}dB,alimiter=limit=0.87:attack=3:release=60:level=0',
               '-c:a', 'pcm_f32le', str(sube))
        ff('-y', '-v', 'error', '-i', str(ent), '-i', str(sube), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac',
           '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest', str(sal))
    print(f'nivel: {mide(sal):.1f} LUFS (objetivo {nivel:g})', file=sys.stderr)
    print(sal)


if __name__ == '__main__':
    main()
