#!/usr/bin/env python3
"""Comprueba el MP4: que se mueve de verdad, que el audio es el de la voz y que la boca sigue a la voz.
    python3 motor/verificar.py reel.mp4 voz/voz.wav        (desde la carpeta del reel; hace falta ffmpeg y numpy)
La zona de la boca se calcula a partir de personaje.svg y config.json; con rigs (los personajes de la cuenta) esa medida se salta."""
import subprocess, json, wave, numpy as np, os, sys, tempfile
import comun
if len(sys.argv) < 3: sys.exit(__doc__)
V, VOZ = sys.argv[1], sys.argv[2]
TMP = tempfile.mkdtemp(prefix='verificar-')
R = json.loads(open('datos-reel.js').read()[len('window.REEL = '):].rstrip().rstrip(';'))
CFG = comun.carga_config(comun.PROYECTO)
# con rigs (los personajes de la cuenta) la boca se mueve por el lienzo: la medida de la boca de un sitio fijo no vale
SVG = None if CFG['personaje'].get('rig') else comun.lee_svg(comun.ruta_personaje(comun.PROYECTO, CFG)[0])
def gris(vf, w, h):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', V, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.uint8); return a[:len(a) // (w * h) * w * h].reshape(-1, h, w)
print(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height,r_frame_rate,nb_frames,sample_rate', '-of', 'default=nw=1', V], capture_output=True, text=True).stdout)
_r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', V], capture_output=True, text=True).stdout.strip().split('/')
FPS = round(float(_r[0]) / float(_r[1] if len(_r) > 1 else 1)) if _r and _r[0] else 30   # 30 o 60 (estilo.fps de la cuenta)
g = gris('scale=270:480', 270, 480).astype(np.int16); NF = len(g)
d = np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))
print('MOVIMIENTO: %d fotogramas; consecutivos identicos: %d; dif media mediana %.3f' % (NF, (d < 0.01).sum(), np.median(d)))
run = best = at = 0
for k, x in enumerate(d):
    run = run + 1 if x < 0.02 else 0
    if run > best: best, at = run, k
print('  racha mas larga de fotogramas casi iguales: %d fotogramas (%.2f s) hasta t=%.2f s' % (best, best / FPS, (at + 1) / FPS))
difs = [np.abs(g[t * FPS] - g[min(t * FPS + FPS, NF - 1)]).mean() for t in range(int(NF / FPS))]
print('  dif media entre instantes separados 1 s: min %.1f, max %.1f; instantes iguales: %d' % (min(difs), max(difs), sum(1 for x in difs if x < 0.5)))
print('  fotogramas con imagen unica:', len({x.tobytes() for x in g}), 'de', NF)
# audio
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', V, '-vn', '-ac', '1', '-ar', '48000', os.path.join(TMP, 'audio-mp4.wav')])
def leer(p):
    w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    return (x[::w.getnchannels()] if w.getnchannels() > 1 else x), w.getframerate()
a, sr = leer(os.path.join(TMP, 'audio-mp4.wav')); b, sr2 = leer(VOZ)
env = lambda x, n: np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1))
ea, eb = env(a, 480), env(b, int(sr2 / 100)); n = min(len(ea), len(eb))
best_s = max(range(-30, 31), key=lambda s: np.corrcoef(ea[max(0, s):n + min(0, s)], eb[max(0, -s):n - max(0, s)])[0, 1])
cor = np.corrcoef(ea[max(0, best_s):n + min(0, best_s)], eb[max(0, -best_s):n - max(0, best_s)])[0, 1]
print('AUDIO: mp4 %.2f s | desfase vs voz original %d ms | correlacion %.4f | RMS de la cola tras la voz %.2f' % (len(a) / sr, best_s * 10, cor, np.sqrt((a[int((R['voz'] + 0.1) * sr):] ** 2).mean())))
# boca: recorta la zona de la boca del personaje y la clasifica contra plantillas medianas de cada estado
boca = comun.centro_boca_lienzo(SVG, CFG) if SVG else None
if not boca:
    print('BOCA: no he podido calcular donde esta la boca en el SVG; se salta esta comprobacion.'); sys.exit(0)
cx, cy = int(boca[0]), int(boca[1]); w, h = max(120, int(boca[2]) + 40), max(60, int(boca[3]) + 30)
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', V, '-vf', f'crop={w}:{h}:{max(0, cx - w // 2)}:{max(0, cy - h // 2)}', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
m = np.frombuffer(raw, dtype=np.uint8).reshape(-1, h, w).astype(np.float32)
def forma(t):
    f = 'cerrada'
    for tt, ff in R['boca']:
        if tt <= t: f = ff
    return f
exp = [forma((i + 0.5) / FPS) for i in range(len(m))]
plant = {}
for s in set(exp):
    idx = [i for i in range(5, len(m) - 1) if all(exp[i - k] == s for k in range(5))]
    if idx: plant[s] = np.median(m[idx], axis=0)
cls = [min(plant, key=lambda s: np.abs(m[i] - plant[s]).mean()) for i in range(len(m))]
print('BOCA: estado dibujado = estado planificado en %.1f %% de los fotogramas' % (100 * np.mean([c == e for c, e in zip(cls, exp)])))
fr = np.array([np.sqrt((b[int(i / FPS * sr2):int((i + 1) / FPS * sr2)] ** 2).mean()) if int((i + 1) / FPS * sr2) <= len(b) else 0 for i in range(NF)])
habla = fr > fr.max() * 0.03; N = int(R['voz'] * FPS)
ab = lambda c: c != 'cerrada'
ok = sum(ab(cls[i]) == bool(habla[i]) for i in range(N))
print('  0-%.2f s: boca abierta <-> hay voz coinciden en %.1f %% (%d de %d fotogramas)' % (R['voz'], 100 * ok / N, ok, N))
print('  con voz y boca cerrada: %d | sin voz y boca abierta: %d' % (sum(1 for i in range(N) if habla[i] and not ab(cls[i])), sum(1 for i in range(N) if not habla[i] and ab(cls[i]))))
cam = [i for i in range(1, NF) if cls[i] != cls[i - 1]]
print('  cambios de boca visibles: %d | maximo en una ventana de 1 s: %d' % (len(cam), max(sum(1 for c in cam if s <= c < s + FPS) for s in range(0, max(1, NF - FPS)))))
print('  zona de la boca analizada: %dx%d en (%d, %d)' % (w, h, cx, cy))
print('  parpadeos planificados:', len(R['parpadeos']), '| gestos:', len(R['gestos']))
