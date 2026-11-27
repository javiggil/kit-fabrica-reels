#!/usr/bin/env python3
"""LO REAL DENTRO DE LAS ANIMACIONES (decisión 18-nov-2026). Desde la carpeta del reel:

    python3 motor/recursos.py logo "J.P. Morgan" [--buscar "JPMorgan Chase logo"]
        → assets/logos/j-p-morgan.png (fondo transparente, 512 px de ancho)
    python3 motor/recursos.py bolsa ^GSPC --desde 1995 [--puntos 220] [--nombre "S&P 500"]
        → assets/datos/gspc.json: cotización real de Yahoo Finance, lista para GRAFICO_REAL
    python3 motor/recursos.py fred T10Y2Y --desde 1995 [--puntos 220] [--nombre "Diferencial 10 años - 2 años"]
        → assets/datos/t10y2y.json: serie real de la Reserva Federal de San Luis
    python3 motor/recursos.py video "video call" [--n 6]
        → lista clips de stock libres (Mixkit)
    python3 motor/recursos.py video "video call" --coge 10440 [--desde 2 --dura 6]
        → assets/video/video-call-10440.mp4, sin sonido, y su línea en assets/video/fuentes.txt

    python3 motor/recursos.py fuente "https://www.youtube.com/watch?v=…" --desde 12 --dura 4 --cita "CNBC" [--encaje ventana]
        → assets/video/fuente-<cita>-<desde>.mp4: el vídeo REAL del hecho, de su fuente (yt-dlp), sin sonido; por defecto
          vertical 1080×1920 a pantalla completa (recorte al centro), con --encaje ventana a 960 de ancho para una ventana.
          Su línea en assets/fuentes.txt y la cita para el rótulo «vídeo: …» en assets/video/citas.json
    python3 motor/recursos.py miniatura "https://www.youtube.com/watch?v=…"     (o una búsqueda: "MrBeast 1 million")
        → assets/miniaturas/<titulo>.jpg y assets/datos/miniatura-<titulo>.json: título, canal, vistas, likes y fecha
          reales del vídeo (yt-dlp), para las miniaturas, los contadores y los nombres de una escena
    python3 motor/recursos.py wiki "Warren Buffett" [--idioma es]
        → assets/datos/wiki-warren-buffett.json (nombre, qué es, resumen y enlace de Wikipedia) y, si la foto es libre
          (de Wikimedia Commons), assets/fotos/warren-buffett.jpg

Los detalles mandan (decisión 19-nov-2026): ningún hueco gris ni dato de relleno en una escena; cada hueco lleva uno real.
Cada recurso deja su procedencia en assets/fuentes.txt. Si algo no aparece, sale con error: nunca se inventa un dato ni un logo.
"""
import argparse
import csv
import http.client
import io
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

UA = 'fabrica-reels/1.0'
NAVEGADOR = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'


def pide(url, agente=UA, timeout=60, intentos=5):
    """Con paciencia: Wikimedia y Yahoo contestan 429 si se les pide seguido. Si urllib falla, prueba con curl."""
    for n in range(intentos):
        try:
            q = urllib.request.Request(url, headers={'User-Agent': agente})
            with urllib.request.urlopen(q, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as x:
            if x.code not in (429, 500, 502, 503) or n == intentos - 1:
                raise
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError):
            c = subprocess.run(['curl', '-sSL', '--fail', '-m', str(timeout), '-A', agente, url], capture_output=True)
            if c.returncode == 0 and c.stdout:
                return c.stdout
            if n == intentos - 1:
                raise
        time.sleep(6 * (n + 1))


def slug(t):
    t = ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


def apunta(linea):
    os.makedirs('assets', exist_ok=True)
    with open('assets/fuentes.txt', 'a', encoding='utf-8') as f:
        f.write(f'{datetime.now():%Y-%m-%d} · {linea}\n')


# ── Logos ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def commons(consulta):
    """Los archivos SVG o PNG de Wikimedia Commons que encajan, con el logo actual primero."""
    api = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({
        'action': 'query', 'list': 'search', 'srnamespace': 6, 'srlimit': 12, 'format': 'json', 'srsearch': consulta})
    return [x['title'] for x in json.loads(pide(api))['query']['search']]


def puntua(titulo, nombre):
    t = slug(titulo)
    palabras = [p for p in slug(nombre).split('-') if len(p) > 1] or slug(nombre).split('-')
    if not all(p in t for p in palabras):
        return -1
    p = 10 if 'logo' in t else 0
    p += 4 if t.endswith('svg') else 0
    p -= 6 if re.search(r'(19|20)\d\d', t) else 0     # los logos con año suelen ser los antiguos
    p -= 4 if re.search(r'wordmark|old|former|historic|icon|favicon|building|sede|flag', t) else 0
    return p


def logo(a):
    os.makedirs('assets/logos', exist_ok=True)
    destino = f'assets/logos/{slug(a.nombre)}.png'
    titulos = commons(a.buscar or f'{a.nombre} logo')
    candidatos = sorted(((puntua(t, a.nombre), t) for t in titulos), reverse=True)
    candidatos = [c for c in candidatos if c[0] >= 0 and re.search(r'\.(svg|png)$', c[1], re.I)]
    if not candidatos:
        sys.exit(f'No encuentro el logo de «{a.nombre}» (he mirado: {titulos[:6]}). Prueba con --buscar.')
    titulo = candidatos[0][1]
    info = json.loads(pide('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({
        'action': 'query', 'titles': titulo, 'prop': 'imageinfo', 'iiprop': 'url', 'iiurlwidth': 512, 'format': 'json'})))
    pagina = next(iter(info['query']['pages'].values()))['imageinfo'][0]
    with open(destino, 'wb') as f:
        f.write(pide(pagina['thumburl']))
    apunta(f'logo «{a.nombre}»: {pagina["descriptionurl"]}')
    print(destino, '·', titulo)


# ── Datos reales ──────────────────────────────────────────────────────────────────────────────────────────────────────
def reduce(serie, n):
    """Como mucho n puntos, sin perder el máximo, el mínimo ni el último."""
    if len(serie) <= n:
        return serie
    paso = len(serie) / n
    idx = {int(i * paso) for i in range(n)} | {len(serie) - 1}
    valores = [v for _, v in serie]
    idx |= {valores.index(max(valores)), valores.index(min(valores))}
    return [serie[i] for i in sorted(idx)]


def guarda(a, clave, nombre, fuente, url, serie):
    if len(serie) < 2:
        sys.exit(f'{clave}: no han llegado datos')
    os.makedirs('assets/datos', exist_ok=True)
    corta = reduce(serie, a.puntos)
    d = {'nombre': a.nombre or nombre, 'ticker': clave, 'fuente': fuente, 'consultado': f'{datetime.now():%Y-%m-%d}',
         'fechas': [f for f, _ in corta], 'valores': [round(v, 4) for _, v in corta],
         'ultimo': round(serie[-1][1], 4), 'fecha_ultimo': serie[-1][0],
         'maximo': round(max(v for _, v in serie), 4), 'minimo': round(min(v for _, v in serie), 4)}
    destino = f'assets/datos/{slug(clave)}.json'
    json.dump(d, open(destino, 'w', encoding='utf-8'), ensure_ascii=False)
    apunta(f'datos {clave} ({fuente}): {url}')
    print(destino, '·', len(corta), 'puntos ·', d['fechas'][0], '→', d['fecha_ultimo'], '· último', d['ultimo'], '· máximo', d['maximo'])


def bolsa(a):
    inicio = int(datetime(a.desde, 1, 1, tzinfo=timezone.utc).timestamp())
    fin = int(datetime.now(timezone.utc).timestamp())
    url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(a.clave)}?period1={inicio}&period2={fin}'
           '&interval=1wk&includeAdjustedClose=false')
    r = json.loads(pide(url))['chart']['result'][0]
    cierres = r['indicators']['quote'][0]['close']
    serie = [(datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%d'), c) for t, c in zip(r['timestamp'], cierres) if c is not None]
    guarda(a, a.clave, r['meta'].get('longName') or r['meta'].get('shortName') or a.clave, 'Yahoo Finance', url, serie)


def fred(a):
    url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(a.clave)}&cosd={a.desde}-01-01'
    filas = list(csv.reader(io.StringIO(pide(url, NAVEGADOR, timeout=120).decode('utf-8'))))
    serie = []
    for f, v in filas[1:]:
        try:
            serie.append((f, float(v)))
        except ValueError:
            continue
    guarda(a, a.clave, a.clave, 'FRED, Reserva Federal de San Luis', url, serie)


# ── Vídeo real ────────────────────────────────────────────────────────────────────────────────────────────────────────
def video(a):
    os.makedirs('assets/video', exist_ok=True)
    pagina = f'https://mixkit.co/free-stock-video/{slug(a.consulta)}/'
    html = pide(pagina, NAVEGADOR).decode('utf-8', 'replace')
    ids = list(dict.fromkeys(re.findall(r'assets\.mixkit\.co/videos/(\d+)/\d+-\d+\.', html)))
    if not ids:
        sys.exit(f'Mixkit no trae clips para «{a.consulta}»')
    if not a.coge:
        for i in ids[:a.n]:
            print(i, f'https://assets.mixkit.co/videos/{i}/{i}-360.mp4')
        print('Mira un fotograma de cada uno con ffmpeg y coge el que enseñe lo que dice el guion: --coge <id>')
        return
    for calidad in (1080, 720, 360):
        url = f'https://assets.mixkit.co/videos/{a.coge}/{a.coge}-{calidad}.mp4'
        try:
            bruto = pide(url, NAVEGADOR, timeout=180)
            break
        except Exception:
            bruto = None
    if not bruto:
        sys.exit(f'No se ha podido bajar el clip {a.coge}')
    crudo = f'assets/video/.{a.coge}.mp4'
    destino = f'assets/video/{slug(a.consulta)}-{a.coge}.mp4'
    open(crudo, 'wb').write(bruto)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a.desde_s), '-t', str(a.dura), '-i', crudo, '-an', '-vf', 'scale=960:-2',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-g', '15', '-crf', '20', destino], check=True)
    os.remove(crudo)
    apunta(f'vídeo {a.coge} (Mixkit, licencia gratuita): {url}')
    print(destino)


# ── Vídeo real del hecho, de su fuente (22-nov-2026) ──────────────────────────────────────────────────
def fuente(a):
    """Un trozo del vídeo de verdad (el canal de la empresa, el evento, el medio), sin sonido, para enseñarlo a pantalla
    completa. Nunca un vídeo de otro creador con sus subtítulos o su marca encima."""
    os.makedirs('assets/video', exist_ok=True)
    base = f'fuente-{slug(a.cita)}-{int(a.desde_s)}'
    crudo = f'assets/video/.{base}.%(ext)s'
    seccion = f'*{a.desde_s}-{a.desde_s + a.dura + 0.5}'
    r = subprocess.run(['yt-dlp', '--no-warnings', '--no-playlist', '-f', 'bv*[height<=1080]+ba/b[height<=1080]/b',
                        '--download-sections', seccion, '--force-keyframes-at-cuts', '-o', crudo, a.url],
                       capture_output=True, text=True, timeout=600)
    bajados = [f for f in os.listdir('assets/video') if f.startswith(f'.{base}.')]
    if r.returncode != 0 or not bajados:
        sys.exit(f'yt-dlp no baja «{a.url}»: {(r.stderr or "").strip()[-300:]}')
    origen = os.path.join('assets/video', bajados[0])
    destino = f'assets/video/{base}.mp4'
    if a.encaje == 'ventana':
        vf = 'scale=960:-2'
    else:                                              # vertical a pantalla completa: recorte al centro
        vf = 'scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', origen, '-t', str(a.dura), '-an', '-vf', vf, '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', '-g', '15', '-crf', '20', destino], check=True)
    os.remove(origen)
    citas = 'assets/video/citas.json'
    d = json.load(open(citas)) if os.path.exists(citas) else {}
    d[os.path.basename(destino)] = {'cita': f'vídeo: {a.cita}', 'url': a.url, 'desde': a.desde_s, 'dura': a.dura}
    json.dump(d, open(citas, 'w'), ensure_ascii=False, indent=1)
    apunta(f'vídeo real ({a.cita}): {a.url} desde {a.desde_s} s, {a.dura} s')
    print(destino)


# ── Miniaturas, vistas y nombres de un vídeo ─────────────────────────────────────────────────────────────────────────
def miniatura(a):
    """Los datos reales de un vídeo (YouTube y lo que lea yt-dlp): miniatura, título, canal, vistas, likes y fecha."""
    url = a.video if re.match(r'https?://', a.video) else f'ytsearch1:{a.video}'
    r = subprocess.run(['yt-dlp', '--no-warnings', '--skip-download', '--dump-single-json', '--no-playlist', url],
                       capture_output=True, text=True, timeout=180)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        sys.exit(f'yt-dlp no trae el vídeo «{a.video}»: {(r.stderr or "").strip()[-200:]}')
    if d.get('_type') == 'playlist':
        d = (d.get('entries') or [None])[0] or {}
    if not d.get('id'):
        sys.exit(f'yt-dlp no encuentra ningún vídeo para «{a.video}»')
    pulgar = d.get('thumbnail') or max(d.get('thumbnails') or [{}], key=lambda t: (t.get('width') or 0)).get('url')
    if not pulgar:
        sys.exit(f'el vídeo {d.get("webpage_url")} no tiene miniatura')
    nombre = slug(d.get('title') or d['id'])[:60] or d['id']
    os.makedirs('assets/miniaturas', exist_ok=True); os.makedirs('assets/datos', exist_ok=True)
    crudo = f'assets/miniaturas/.{nombre}'
    open(crudo, 'wb').write(pide(pulgar, NAVEGADOR))
    destino = f'assets/miniaturas/{nombre}.jpg'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', crudo, '-vf', 'scale=960:-2', '-q:v', '3', destino], check=True)
    os.remove(crudo)
    f = d.get('upload_date') or ''
    datos = {'titulo': d.get('title'), 'canal': d.get('channel') or d.get('uploader'), 'vistas': d.get('view_count'),
             'likes': d.get('like_count'), 'fecha': f'{f[:4]}-{f[4:6]}-{f[6:]}' if len(f) == 8 else None,
             'duracion_s': d.get('duration'), 'url': d.get('webpage_url'), 'miniatura': destino,
             'consultado': f'{datetime.now():%Y-%m-%d}'}
    json.dump(datos, open(f'assets/datos/miniatura-{nombre}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    apunta(f'miniatura y datos del vídeo «{datos["titulo"]}» ({datos["canal"]}, {datos["vistas"]} vistas): {datos["url"]}')
    print(json.dumps(datos, ensure_ascii=False, indent=1))


# ── Nombres y fotos (Wikipedia) ──────────────────────────────────────────────────────────────────────────────────────
def wiki(a):
    """La ficha de Wikipedia de una persona, empresa o institución: nombre, qué es y, si es libre, su foto."""
    base = f'https://{a.idioma}.wikipedia.org'
    q = json.loads(pide(base + '/w/api.php?' + urllib.parse.urlencode(
        {'action': 'query', 'list': 'search', 'srsearch': a.nombre, 'srlimit': 1, 'format': 'json'})))
    hits = q.get('query', {}).get('search') or []
    if not hits:
        sys.exit(f'Wikipedia ({a.idioma}) no tiene «{a.nombre}»')
    titulo = hits[0]['title']
    d = json.loads(pide(base + '/api/rest_v1/page/summary/' + urllib.parse.quote(titulo.replace(' ', '_'))))
    nombre = slug(a.nombre)
    os.makedirs('assets/datos', exist_ok=True)
    datos = {'nombre': d.get('title'), 'que_es': d.get('description'), 'resumen': d.get('extract'),
             'url': (d.get('content_urls') or {}).get('desktop', {}).get('page'), 'foto': None,
             'consultado': f'{datetime.now():%Y-%m-%d}'}
    img = (d.get('thumbnail') or d.get('originalimage') or {}).get('source')
    if img and '/thumb/' in img:
        img = re.sub(r'/\d+px-', '/500px-', img)     # una miniatura de tamaño estándar: el original entero lo frena Wikimedia (429)
    if img and '/wikipedia/commons/' in img:         # solo las libres: las subidas a una Wikipedia suelen ser «uso legítimo»
        os.makedirs('assets/fotos', exist_ok=True)
        crudo, destino = f'assets/fotos/.{nombre}', f'assets/fotos/{nombre}.jpg'
        open(crudo, 'wb').write(pide(img))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', crudo, '-vf', "scale='min(900,iw)':-2", '-q:v', '3', destino], check=True)
        os.remove(crudo)
        datos['foto'] = destino
    elif img:
        print(f'aviso: la foto de «{titulo}» no es libre (no está en Wikimedia Commons): no se baja', file=sys.stderr)
    json.dump(datos, open(f'assets/datos/wiki-{nombre}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    apunta(f'Wikipedia «{datos["nombre"]}»: {datos["url"]}' + (f' · foto libre de Wikimedia Commons: {img}' if datos['foto'] else ''))
    print(json.dumps(datos, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    s = ap.add_subparsers(dest='orden', required=True)
    x = s.add_parser('logo'); x.add_argument('nombre'); x.add_argument('--buscar'); x.set_defaults(f=logo)
    for orden, fn in (('bolsa', bolsa), ('fred', fred)):
        x = s.add_parser(orden); x.add_argument('clave'); x.add_argument('--desde', type=int, default=1995)
        x.add_argument('--puntos', type=int, default=220); x.add_argument('--nombre'); x.set_defaults(f=fn)
    x = s.add_parser('video'); x.add_argument('consulta'); x.add_argument('--n', type=int, default=6); x.add_argument('--coge')
    x.add_argument('--desde', dest='desde_s', type=float, default=0); x.add_argument('--dura', type=float, default=6); x.set_defaults(f=video)
    x = s.add_parser('fuente'); x.add_argument('url'); x.add_argument('--desde', dest='desde_s', type=float, default=0)
    x.add_argument('--dura', type=float, default=4); x.add_argument('--cita', required=True)
    x.add_argument('--encaje', choices=('completa', 'ventana'), default='completa'); x.set_defaults(f=fuente)
    x = s.add_parser('miniatura'); x.add_argument('video'); x.set_defaults(f=miniatura)
    x = s.add_parser('wiki'); x.add_argument('nombre'); x.add_argument('--idioma', default='es'); x.set_defaults(f=wiki)
    a = ap.parse_args()
    a.f(a)
