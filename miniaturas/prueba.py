#!/usr/bin/env python3
"""
PRUEBA DE ESTILOS del motor de miniaturas: los tres estilos (A, B, C) de una cuenta sobre N finales ya hechos y una hoja
de contacto para que la cuenta elija uno (y quede en cuenta.yaml → portada.estilo).

  python3 miniaturas/prueba.py --cuenta <nombre | cuenta.yaml> [--finales 01-sueldo,08-libre | --n 4] [--estilos A,B,C]
                               [--textos "¿TU SUELDO DA PARA ESTO?|EL ERROR DEL 90 %"] [--salida DIR] [--dry-run]

- Los finales salen de rutas.finales de la cuenta (NN-slug.mp4) y cada uno se casa con su proyecto (rutas.proyectos) por el
  tamaño exacto del mp4 (finales/NN-slug.mp4 es copia de proyectos/NNN-slug/reel-final.mp4). Si no casa, se dice y se salta.
- --textos: además, cada texto (separados por «|») sobre el primer final, como los pasaría el motor con --texto.
- Salida: <DIR>/<estilo>-<final>.jpg (y <estilo>-texto-<k>.jpg) y <DIR>/comparativa.jpg (cada portada entera y, al lado,
  el recorte 4:5 de la cuadrícula). Por defecto DIR = <rutas.datos>/portadas-prueba.
"""
import argparse, glob, json, os, subprocess, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(RAIZ, 'personajes'))
import fabrica_personajes as FP  # noqa: E402
sys.path.insert(0, RAIZ)
from motor.plataforma import fuentes_negrita  # noqa: E402
FUENTES_NEGRITA = fuentes_negrita()


def proyecto_de(final, finales, proyectos):
    tam = os.path.getsize(os.path.join(finales, final + '.mp4'))
    for p in sorted(glob.glob(os.path.join(proyectos, '*', 'reel-final.mp4'))):
        if os.path.getsize(p) == tam:
            return os.path.dirname(p)
    return None


def hoja(salida, filas, estilos, G, titulo):
    from PIL import Image, ImageDraw, ImageFont
    fnt = lambda n: next((ImageFont.truetype(f, n) for f in FUENTES_NEGRITA if os.path.exists(f)), ImageFont.load_default())
    f1, f2 = fnt(30), fnt(20)
    W, H = 300, 533                       # portada entera
    CW, CH = 300, 375                     # recorte 4:5 (1080 x 1350, y 285-1635)
    M, CAB, ET = 24, 90, 44
    col = W + 12 + CW
    ancho = M + len(estilos) * (col + M)
    alto = CAB + len(filas) * (H + ET + M) + M
    im = Image.new('RGB', (ancho, alto), (24, 26, 30))
    d = ImageDraw.Draw(im)
    d.text((M, 14), '%s · prueba de estilos (izquierda: la portada entera; derecha: lo que se ve en la cuadrícula del perfil, recorte 4:5)' % titulo, fill=(235, 235, 235), font=f2)
    for j, e in enumerate(estilos):
        d.text((M + j * (col + M), 46), '%s · %s' % (e, G['estilos'][e]['nombre']), fill=(255, 214, 90), font=f1)
    for i, (final, texto, rutas) in enumerate(filas):
        y = CAB + i * (H + ET + M)
        d.text((M, y + 8), '%s  ·  «%s»' % (final, texto), fill=(235, 235, 235), font=f2)
        for j, e in enumerate(estilos):
            x = M + j * (col + M)
            r = rutas.get(e)
            if not r or not os.path.exists(r):
                continue
            p = Image.open(r).convert('RGB')
            im.paste(p.resize((W, H), Image.LANCZOS), (x, y + ET))
            rec = p.crop((0, 285, 1080, 1635)).resize((CW, CH), Image.LANCZOS)
            im.paste(rec, (x + W + 12, y + ET))
            d.rectangle([x + W + 12, y + ET, x + W + 12 + CW - 1, y + ET + CH - 1], outline=(255, 255, 255), width=2)
            k = W / 1080
            d.rectangle([x, y + ET + 285 * k, x + W - 1, y + ET + 1635 * k], outline=(255, 214, 90), width=2)
    im.save(salida, 'JPEG', quality=88, optimize=True)


def portada(cuenta, entrada, estilo, out, texto=None, dry=False):
    cmd = [sys.executable, os.path.join(AQUI, 'portada.py'), '--cuenta', cuenta, entrada, '--estilo', estilo, '--salida', out]
    if texto:
        cmd += ['--texto', texto]
    if dry:
        cmd.append('--dry-run')
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return json.loads((r.stdout.strip().splitlines() or [''])[-1])
    except ValueError:
        return {'ok': False, 'fallos': [r.stderr.strip()[-400:]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cuenta', help='nombre o ruta de cuenta.yaml (si no, FABRICA_CUENTA)')
    ap.add_argument('--finales', help='lista NN-slug separada por comas (si no, los --n primeros de rutas.finales)')
    ap.add_argument('--n', type=int, default=4)
    ap.add_argument('--estilos', default='A,B,C')
    ap.add_argument('--textos', help='textos de portada (separados por «|») que se prueban sobre el primer final')
    ap.add_argument('--salida')
    ap.add_argument('--dry-run', action='store_true', help='maqueta sin renderizar ni escribir nada')
    a = ap.parse_args()
    try:
        C = FP.carga_cuenta(a.cuenta, RAIZ)
    except FP.ErrorCuenta as e:
        sys.exit(str(e))
    R = C['rutas']
    finales, proyectos = R.get('finales'), R.get('proyectos')
    if not finales or not proyectos or not os.path.isdir(finales):
        sys.exit('La cuenta no tiene rutas.finales y rutas.proyectos que existan.')
    salida = a.salida or os.path.join(R.get('datos') or finales, 'portadas-prueba')
    G = json.load(open(os.path.join(AQUI, 'estilo.json'), encoding='utf-8'))
    lista = a.finales.split(',') if a.finales else sorted(os.path.basename(f)[:-4] for f in glob.glob(os.path.join(finales, '*.mp4')))[:a.n]
    if not a.dry_run:
        os.makedirs(salida, exist_ok=True)
    estilos = a.estilos.split(',')
    filas, fallos, primero = [], 0, None
    for final in lista:
        p = proyecto_de(final, finales, proyectos)
        if not p:
            print('%s: no encuentro su proyecto (ningún reel-final.mp4 del mismo tamaño)' % final); fallos += 1; continue
        primero = primero or p
        print('%s ← %s' % (final, p))
        rutas, texto = {}, ''
        for e in estilos:
            out = os.path.join(salida, '%s-%s.jpg' % (e, final))
            res = portada(C['_ruta'], p, e, out, dry=a.dry_run)
            texto = res.get('texto', texto)
            print('  %s %s %s' % (e, 'ok' if res.get('ok') else 'FALLA', res.get('clave', '') if a.dry_run else ('' if res.get('ok') else res.get('fallos'))))
            fallos += 0 if res.get('ok') else 1
            rutas[e] = out
        filas.append((final, texto, rutas))
    for k, t in enumerate(a.textos.split('|') if a.textos else []):
        if not primero:
            break
        rutas = {}
        for e in estilos:
            out = os.path.join(salida, '%s-texto-%d.jpg' % (e, k + 1))
            res = portada(C['_ruta'], primero, e, out, texto=t, dry=a.dry_run)
            print('  texto %d %s %s %s' % (k + 1, e, 'ok' if res.get('ok') else 'FALLA', res.get('clave', '') if a.dry_run else ('' if res.get('ok') else res.get('fallos'))))
            fallos += 0 if res.get('ok') else 1
            rutas[e] = out
        filas.append(('texto %d' % (k + 1), t, rutas))
    if not a.dry_run and filas:
        hoja(os.path.join(salida, 'comparativa.jpg'), filas, estilos, G, 'Portadas de %s' % C.get('marca', C['nombre']))
        print('hoja: %s' % os.path.join(salida, 'comparativa.jpg'))
    sys.exit(1 if fallos else 0)


if __name__ == '__main__':
    main()
