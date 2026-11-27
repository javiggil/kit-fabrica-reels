#!/usr/bin/env python3
"""Rehace el audio de un reel YA renderizado sin volver a renderizar (8-nov-2026).

Uso:  python3 kit/remezcla.py <proyecto> [--realce-db 5] [--comprobar]
      → <proyecto>/reel-remezcla.mp4 (vídeo de reel.mp4 tal cual, audio nuevo); después python kit/exportar.py sobre él.

- Reconstruye la mezcla del render con las mismas <audio> del index.html (voz/voz.wav y los sonidos, con su inicio, su
  duración y su volumen), igual que la hace HyperFrames.
- Sube la voz de B en sus turnos (datos-reel.js → turnos) con lo mismo que el motor hace ahora al juntar
  (voz.realce_db y su voz.filtro de la cuenta): el filtro y realce_db dB por encima de su nivel, con rampas de 15 ms.
- --comprobar: mezcla con la voz original y mide cuánto se parece al audio de reel.mp4 (tiene que ser casi idéntico).
Para los vídeos ya programados: mismo vídeo, misma duración, solo cambia el audio.
"""
import json, os, re, shutil, subprocess, sys, tempfile
import numpy as np, soundfile as sf

FILTRO_B = 'highpass=f=80,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=4,acompressor=threshold=-22dB:ratio=3:attack=4:release=90:makeup=1'


def ff(*a):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *a], check=True)


def lufs(wav):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', wav, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.findall(r'^\s+I:\s+(-?[\d.]+) LUFS', r, re.M)
    return float(m[-1])


def datos(P):
    s = open(os.path.join(P, 'datos-reel.js')).read()
    return json.loads(s[s.index('{'):s.rindex('}') + 1])


def audios(P):
    html = open(os.path.join(P, 'index.html')).read()
    out = []
    for tag in re.findall(r'<audio\b[^>]*>', html):
        at = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        out.append({'id': at.get('id'), 'src': at['src'], 'start': float(at.get('data-start', 0)),
                    'dur': float(at['data-duration']) if at.get('data-duration') else None, 'vol': float(at.get('data-volume', 1))})
    return out


def realza(voz, turnos, sal, realce_db, filtro, tmp):
    a, sr = sf.read(voz, always_2d=False)
    if a.ndim > 1: a = a.mean(axis=1)
    m = np.zeros(len(a))
    rampa = int(sr * 0.015)
    for s, e, q in turnos:
        if q != 'B': continue
        i0, i1 = max(0, int(s * sr)), min(len(a), int(e * sr))
        m[i0:i1] = 1
    m = np.convolve(m, np.ones(rampa) / rampa, mode='same')       # rampas suaves en los cambios de turno
    solo_b = os.path.join(tmp, 'b.wav'); sf.write(solo_b, a[m > 0.99], sr, subtype='FLOAT')
    antes = lufs(solo_b)
    filt = os.path.join(tmp, 'filt.wav'); ff('-i', voz, '-af', filtro, '-ac', '1', '-c:a', 'pcm_f32le', filt)
    f, _ = sf.read(filt)
    sf.write(solo_b, f[:len(a)][m[:len(f)] > 0.99], sr, subtype='FLOAT')
    g = (antes + realce_db) - lufs(solo_b)
    sub = os.path.join(tmp, 'sub.wav'); ff('-i', filt, '-af', f'volume={g:.2f}dB,alimiter=limit=0.95:level=0', '-c:a', 'pcm_f32le', sub)
    b, _ = sf.read(sub)
    n = min(len(a), len(b)); b = np.pad(b[:n], (0, len(a) - n))
    sf.write(sal, a * (1 - m) + b * m, sr, subtype='PCM_16')
    print(f'B: {antes:.1f} → {antes + realce_db:.1f} LUFS en sus turnos (ganancia {g:+.1f} dB tras el filtro)')


def mezcla(P, voz, sal, dur):
    ins, fil = [], []
    for k, x in enumerate(audios(P)):
        src = voz if x['id'] == 'voz' else os.path.join(P, x['src'])
        ins += ['-i', src]
        tr = f'atrim=0:{x["dur"]},' if x['dur'] else ''
        ms = int(round(x['start'] * 1000))
        fil.append(f'[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,{tr}asetpts=N/SR/TB,volume={x["vol"]},adelay={ms}:all=1[a{k}]')
    n = len(fil)
    fil.append(''.join(f'[a{k}]' for k in range(n)) + f'amix=inputs={n}:normalize=0:duration=longest,apad,atrim=0:{dur}[o]')
    ff(*ins, '-filter_complex', ';'.join(fil), '-map', '[o]', '-c:a', 'pcm_f32le', sal)


def main():
    a = sys.argv[1:]
    P = os.path.abspath(a[0])
    realce = float(a[a.index('--realce-db') + 1]) if '--realce-db' in a else 5.0
    reel = os.path.join(P, 'reel.mp4')
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', reel], capture_output=True, text=True).stdout)
    with tempfile.TemporaryDirectory() as tmp:
        voz = os.path.join(P, 'voz', 'voz.wav')
        if '--comprobar' in a:
            mio, ori = os.path.join(tmp, 'mio.wav'), os.path.join(tmp, 'ori.wav')
            mezcla(P, voz, mio, dur)
            ff('-i', reel, '-vn', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_f32le', ori)
            x, _ = sf.read(mio); y, _ = sf.read(ori)
            n = min(len(x), len(y)); x, y = x[:n].mean(axis=1), y[:n].mean(axis=1)
            # el mejor desfase en ±50 ms (el AAC mete retardo)
            mejor = max(range(-2400, 2401, 24), key=lambda d: abs(np.dot(x[max(0, d):n + min(0, d)], y[max(0, -d):n - max(0, d)])))
            xs, ys = x[max(0, mejor):n + min(0, mejor)], y[max(0, -mejor):n - max(0, mejor)]
            k = np.dot(xs, ys) / np.dot(xs, xs)
            res = 20 * np.log10(np.sqrt(np.mean((ys - k * xs) ** 2)) / np.sqrt(np.mean(ys ** 2)))
            corr = np.corrcoef(xs, ys)[0, 1]
            print(f'comprobar: correlación {corr:.4f} · escala {k:.3f} · residuo {res:.1f} dB · desfase {mejor / 48:.1f} ms')
            return
        nueva = os.path.join(tmp, 'voz.wav')
        realza(voz, datos(P)['turnos'], nueva, realce, FILTRO_B, tmp)
        mix = os.path.join(tmp, 'mix.wav')
        mezcla(P, nueva, mix, dur)
        sal = os.path.join(P, 'reel-remezcla.mp4')
        ff('-i', reel, '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-shortest', sal)
        shutil.copy(nueva, os.path.join(P, 'voz', 'voz-realce.wav'))     # la voz.wav nueva, por si hay que volver a renderizar
        print(sal)


if __name__ == '__main__':
    main()
