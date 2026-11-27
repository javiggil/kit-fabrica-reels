#!/usr/bin/env python3
"""Hoja de fotogramas con la zona util marcada (zona tapada por Instagram en rojo)."""
import sys, glob, os, re
from PIL import Image, ImageDraw, ImageFont
carpeta, salida = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 7
archivos = sorted(glob.glob(os.path.join(carpeta, 'frame-*.png')))
W, H = 270, 480; esc = W / 1080
fuente = None
# una negrita del sistema: Mac, Windows o Linux (sin ninguna, la de Pillow)
for f in ('/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/System/Library/Fonts/Helvetica.ttc',
          os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts', 'arialbd.ttf'),
          '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
    if os.path.exists(f):
        fuente = ImageFont.truetype(f, 18); break
filas = (len(archivos) + cols - 1) // cols
M = 10; ET = 26
hoja = Image.new('RGB', (cols * (W + M) + M, filas * (H + M + ET) + M + 40), (24, 28, 30))
d0 = ImageDraw.Draw(hoja)
d0.text((M, 8), 'Hoja de fotogramas 1080x1920. Rojo = tapado por Instagram (arriba 220 px, derecha 120 px, abajo 380 px). Linea verde = zona util.', fill=(235, 235, 235), font=fuente)
for i, a in enumerate(archivos):
    t = re.search(r'at-([\d.]+)s', a).group(1)
    im = Image.open(a).convert('RGB').resize((W, H), Image.LANCZOS)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    rojo = (220, 40, 40, 90)
    d.rectangle([0, 0, W, 220 * esc], fill=rojo)
    d.rectangle([960 * esc, 220 * esc, W, 1540 * esc], fill=rojo)
    d.rectangle([0, 1540 * esc, W, H], fill=rojo)
    d.rectangle([0, 220 * esc, 960 * esc, 1540 * esc], outline=(40, 200, 90, 255), width=2)
    im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
    c, f = i % cols, i // cols
    x, y = M + c * (W + M), 40 + M + f * (H + M + ET)
    hoja.paste(im, (x, y + ET))
    d0.text((x, y + 2), f't = {t} s', fill=(255, 255, 255), font=fuente)
hoja.save(salida)
print(salida, hoja.size)
