#!/usr/bin/env python3
"""saltos.py <clip.mp4|.mov> [...] [--hoja salida.png] — caza los SALTOS DE UN FOTOGRAMA.

Idea de Stageshow (scripts/jumps.mjs, Benji Taylor, MIT), portada a nuestros renders:
una pieza que estaba quieta, cambia de golpe en UN fotograma y vuelve a estar quieta es
un «pop» que el ojo ve aunque la hoja de contacto parezca lisa (un texto que se
recoloca, una tarjeta que aparece sin entrada, un número que salta, un set() olvidado).

Cómo: decodifica el clip en gris a 270x480, mide la diferencia media de cada fotograma
con el anterior y marca los picos AISLADOS (el fotograma de antes y el de después casi
no cambian). Una animación de verdad reparte el cambio en varios fotogramas; un salto
lo concentra en uno.

En la fábrica lo usa
video.py en el control de calidad (fase qa): la lista va al prompt qa.md. En esta plantilla, el corte de escena con
golpe de zoom o barrido sale como CORTE, y la ventana que se abre a saltos (steps) no suele marcarse porque reparte
el cambio en varios fotogramas.

Falsos positivos esperables: cortes del b-roll real y los cortes duros que estén en el
guion. Cada aviso se mira en la hoja (--hoja), que pone el fotograma de antes y el del
salto lado a lado. Si es un corte querido, se deja; si no, se arregla en la timeline.
"""
import sys, subprocess, json, statistics

W, H = 270, 480


def probe(f):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                          '-show_entries', 'stream=r_frame_rate', '-of', 'json', f],
                         capture_output=True, text=True, check=True).stdout
    n, d = json.loads(out)['streams'][0]['r_frame_rate'].split('/')
    return float(n) / float(d)


MEDIDA = 30   # 19-nov-2026: los reels pueden salir a 60 fps; se mide a 30, que es como están calibrados los umbrales.
              # Un salto sigue siendo un salto a 30, y los pasos de las ventanas a saltos (steps) no se cuentan doble.


def difs(f, fps=MEDIDA):
    filtro = (f'fps={MEDIDA},' if fps > MEDIDA else '') + f'scale={W}:{H},format=gray'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', f, '-vf', filtro,
                          '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    import numpy as np
    prev, out, sz = None, [], W * H
    while True:
        b = p.stdout.read(sz)
        if len(b) < sz:
            break
        fr = np.frombuffer(b, np.uint8).astype(np.int16)
        out.append(0.0 if prev is None else float(np.abs(fr - prev).mean()))
        prev = fr
    p.wait()
    return out


def saltos(d, minimo=3.0, factor=5.0, vecino=0.35):
    res = []
    for i in range(2, len(d) - 1):
        v = d[i]
        if v < minimo:
            continue
        ventana = [d[j] for j in range(max(1, i - 6), min(len(d), i + 7)) if j != i]
        base = statistics.median(ventana) if ventana else 0.0
        if v >= factor * max(base, 0.4) and d[i - 1] <= vecino * v and d[i + 1] <= vecino * v:
            res.append((i, v, base))
    return res


def hoja(f, fps, lista, salida):
    import os, tempfile
    tmp = tempfile.mkdtemp()
    tiles = []
    for k, (i, v, _) in enumerate(lista[:24]):
        for lado, n in (('a', i - 1), ('b', i)):
            n = round(n * fps / MEDIDA) if fps > MEDIDA else n     # del índice medido a 30 al fotograma del vídeo
            o = os.path.join(tmp, f'{k:02d}{lado}.png')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-vf',
                            f'select=eq(n\\,{n}),scale=216:384', '-frames:v', '1', o], check=True)
            tiles.append(o)
    if tiles:
        filas = []
        for k in range(0, len(tiles), 4):          # dos pares por fila: antes|salto  antes|salto
            o = os.path.join(tmp, f'fila{k:03d}.png')
            subprocess.run(['magick', *tiles[k:k + 4], '-bordercolor', '#222', '-border', '4',
                            '+append', o], check=True)
            filas.append(o)
        subprocess.run(['magick', *filas, '-background', '#222', '-append', salida], check=True)
        print(f'  hoja: {salida} (pares antes|salto, en orden)')


def main():
    args = sys.argv[1:]
    salida = None
    if '--hoja' in args:
        k = args.index('--hoja'); salida = args[k + 1]; del args[k:k + 2]
    if not args:
        sys.exit(__doc__)
    total = 0
    for f in args:
        fps = probe(f)
        lista = saltos(difs(f, fps))
        paso = min(fps, MEDIDA)
        total += len(lista)
        print(f'{f}: {len(lista)} salto(s)')
        for i, v, base in lista:
            tipo = 'CORTE (¿querido? b-roll o cambio de plano)' if v >= 40 else 'SALTO (algo aparece o se mueve sin animación)'
            print(f'  fotograma {i:5d}  t={i / paso:7.3f}s  cambio {v:5.1f} (alrededor {base:4.1f})  {tipo}')
        if salida and lista:
            hoja(f, fps, lista, salida if len(args) == 1 else salida.replace('.png', f'-{args.index(f)}.png'))
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()
