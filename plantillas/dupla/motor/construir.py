#!/usr/bin/env python3
"""CONSTRUIR EL REEL: monta index.html y compositions/ a partir de datos-reel.js, escenas-plan.json y config.json
    python3 motor/construir.py            (desde la carpeta del reel, o con --proyecto DIR; normalmente lo llama hacer-reel.py)
  - lee config.json (colores, personajes, subtitulos, fondo, textos de la cuenta): lo escribe motor/proyecto.py desde cuenta.yaml
  - los personajes son los rigs de la cuenta (personajes/<id>/, copiados por proyecto.py): mete sus <script> y captura el
    objeto con montar() de cada hueco (X = izquierda, B = derecha); sin rig, el SVG por piezas de siempre (personaje.svg)
  - el fondo es el de la cuenta (fondo/fondo.js + fondo/fondo.json, copiados por proyecto.py)
  - cambia las marcas {{PJ_B}}, {{SISTEMA}}, {{AVISO_LEGAL}}… de la plantilla y de las escenas por los textos de la cuenta
  - copia al proyecto las escenas de la biblioteca (motor/escenas/) que usa el guion;
    si una escena se repite en el reel (la tabla, otra vez), la copia con otro id y otros prefijos
  - si una escena NO existe en la biblioteca, escribe un esqueleto visible y avisa: es lo unico que hay que dibujar"""
import argparse, html, json, os, re, shutil, sys
import calco, comun

AQUI = comun.AQUI
ap = argparse.ArgumentParser(); ap.add_argument('--proyecto', default=comun.PROYECTO); ap.add_argument('--solo-fijo', action='store_true')
a = ap.parse_args(); P = a.proyecto
cfg = comun.carga_config(P)
try:
    R = json.loads(open(os.path.join(P, 'datos-reel.js'), encoding='utf-8').read()[len('window.REEL = '):].rstrip().rstrip(';'))
    plan = json.load(open(os.path.join(P, 'escenas-plan.json'), encoding='utf-8'))['escenas']
except FileNotFoundError:
    sys.exit('Falta datos-reel.js o escenas-plan.json: ejecuta primero motor/hacer-reel.py (que llama a preparar.py).')
catalogo = json.load(open(os.path.join(AQUI, 'escenas', 'catalogo.json'), encoding='utf-8'))
os.makedirs(os.path.join(P, 'compositions'), exist_ok=True)

MARCA = 'ESCENA POR DIBUJAR'
SENTINELA = 'data-por-dibujar="si"'     # solo esta en el rotulo visible del esqueleto: al borrarlo, la escena cuenta como dibujada
ESQUELETO = '''<!doctype html>
<html lang="es">
  <head><meta charset="UTF-8" /></head>
  <body>
    <template>
      <!-- {marca} ({base}). Filas del guion: {filas}.
           Lo que pide PANTALLA: {desc}
           Tiempos (segundos locales a la escena, duracion {dur:.2f} s) que da la voz; pidelos con E.t("palabra") o E.ancla("palabra", fraccion):
{pal}
           Al terminarla: borra el div del rotulo de abajo, ponle un nombre (escena-loquesea.html) y anadela a motor/escenas/catalogo.json
           con las frases de PANTALLA que la reconocen. Colores: solo var(--fondo), var(--papel), var(--tinta), var(--acento), var(--apoyo1..3). -->
      <style>
        #root {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; overflow: hidden; }}
        #{base}-marca {{ position: absolute; left: 60px; top: 424px; width: 900px; height: 560px; box-sizing: border-box; padding: 40px;
          background: var(--papel); color: var(--tinta); border: 8px dashed var(--tinta); border-radius: 44px;
          display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center;
          font-size: 56px; line-height: 1.15; font-weight: 900; }}
        #{base}-marca small {{ margin-top: 24px; font-size: 32px; font-weight: 700; line-height: 1.25; }}
      </style>
      <div id="root" data-composition-id="{base}" data-width="1080" data-height="1920">
        <div id="{base}-marca" {sentinela}>{marca}<small>{corta}</small></div>
      </div>
      <script>
        (function () {{
          const E = ESC("{base}");
          const tl = gsap.timeline({{ paused: true }});
          tl.fromTo("#{base}-marca", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }}, 0);
          window.__timelines["{base}"] = tl;
        }})();
      </script>
    </template>
  </body>
</html>
'''

# ---- textos de la cuenta: las marcas {{…}} de la plantilla y de las escenas (los pone motor/proyecto.py en config.json)
TX = dict(cfg.get('textos', {}))
TX.setdefault('HOY', __import__('datetime').date.today().isoformat())   # {{HOY}}: el día del montaje (escena-renueva saca de ahí la semana que viene)
def marcas(t):
    for k, v in TX.items():
        t = t.replace('{{%s}}' % k, str(v))
    return t

hosts = []; faltan = []
for k, e in enumerate(plan):
    base, eid = e['base'], e['id']
    src = os.path.join(AQUI, 'escenas', base + '.html')
    if not os.path.exists(src) or SENTINELA in open(src, encoding='utf-8').read():
        pal = '\n'.join('           %-14s %.2f' % (p['t'], p['s'] - e['s']) for p in R['palabras'] if e['filas'][0]['i0'] <= p['i'] <= e['filas'][-1]['i1'])
        desc = e['descripcion'].replace('--', '-')
        corta = html.escape(desc if len(desc) <= 110 else desc[:107].rstrip() + '...')
        open(src, 'w', encoding='utf-8').write(ESQUELETO.format(base=base, marca=MARCA, sentinela=SENTINELA, filas=[f['n'] for f in e['filas']], desc=desc, dur=e['e'] - e['s'], pal=pal, corta=corta))
        faltan.append(e)
    txt = marcas(open(src, encoding='utf-8').read())
    if e['n'] > 1:    # segunda aparicion de la misma escena: otro id y otros prefijos para que no choquen
        txt = txt.replace(base, eid)
        pref = catalogo.get(base, {}).get('prefijo')
        if pref: txt = re.sub(r'(?<![\w-])' + re.escape(pref), pref[:-1] + str(e['n']) + '-', txt)
    destino = os.path.join(P, 'compositions', eid + '.html')
    if not os.path.exists(destino) or open(destino, encoding='utf-8').read() != txt:
        open(destino, 'w', encoding='utf-8').write(txt)
    hosts.append(f'<div id="{eid}-host" class="escena clip" data-composition-id="{eid}" data-composition-src="compositions/{eid}.html" data-start="{e["s"]}" data-duration="{round(e["e"] - e["s"], 3)}" data-track-index="{3 + k}" data-width="1080" data-height="1920"></div>')
# quita de compositions/ las escenas que ya no estan en el plan
usadas = {e['id'] + '.html' for e in plan}
for f in os.listdir(os.path.join(P, 'compositions')):
    if f.endswith('.html') and f not in usadas: os.remove(os.path.join(P, 'compositions', f))

# esqueletos viejos (de otro guion) que nadie ha dibujado y que ya no hacen falta: fuera, para no llenar la biblioteca
bases = {e['base'] for e in plan}
for f in os.listdir(os.path.join(AQUI, 'escenas')):
    ruta = os.path.join(AQUI, 'escenas', f)
    if f.startswith('escena-nueva-fila') and f.endswith('.html') and f[:-5] not in bases and SENTINELA in open(ruta, encoding='utf-8').read():
        os.remove(ruta)

# ---- el personaje
rig = cfg['personaje'].get('rig')
rigx = cfg['personaje'].get('rigX')
if rig:     # con rig no hace falta el SVG por piezas: un SVG vacío con los 13 ids para que la plantilla no cambie
    ruta_svg, es_ejemplo = '(rig: sin SVG)', False
    svg = {'texto': comun.svg_vacio(), 'vb': (0.0, 0.0, 100.0, 100.0)}
else:
    ruta_svg, es_ejemplo = comun.ruta_personaje(P, cfg)
    svg = comun.lee_svg(ruta_svg)
gx, gy, origen_giro = comun.giro_brazo(svg['texto'], cfg)
izq, arr, ancho, alto = comun.caja_personaje(svg, cfg)
txt_svg = re.sub(r'<!--.*?-->', '', svg['texto'], flags=re.S)
txt_svg = re.sub(r'<\?xml[^>]*\?>|<!DOCTYPE[^>]*>', '', txt_svg).strip()
def raiz(m):    # la etiqueta <svg> recibe el id que usa la plantilla; si traia otro id, se quita
    return re.sub(r'\sid\s*=\s*"[^"]*"', '', m.group(0)).replace('<svg', '<svg id="pj-svg" data-layout-allow-overflow data-layout-allow-orbit', 1)
txt_svg = re.sub(r'<svg\b[^>]*>', raiz, txt_svg, count=1)

# ---- paleta: bloque :root con los colores de config.json (y sus versiones r,g,b para las transparencias)
c = cfg['colores']
paleta = ':root {\n' + ''.join('        --%s: %s;\n' % (k, v) for k, v in c.items()) + \
         ''.join('        --%s-rgb: %s;\n' % (k, comun.rgb(c[k])) for k in ('tinta', 'acento', 'apoyo1', 'apoyo2', 'apoyo3')) + '      }'
s = cfg['subtitulos']

plant = marcas(open(os.path.join(AQUI, 'index.plantilla.html'), encoding='utf-8').read())
out = (plant.replace('/*PALETA*/', paleta).replace('<!--ESCENAS-->', '\n      '.join(hosts) if not a.solo_fijo else '').replace('<!--PERSONAJE-->', txt_svg)
       .replace('__DURACION__', str(R['duracion'])).replace('__VOZ__', R['vozArchivo']).replace('__VOZ_DUR__', str(R['voz']))
       .replace('__PJ_IZQ__', '%g' % izq).replace('__PJ_ARR__', '%g' % arr).replace('__PJ_ANCHO__', '%g' % ancho).replace('__PJ_ALTO__', '%g' % alto)
       .replace('__GIRO_X__', '%g' % gx).replace('__GIRO_Y__', '%g' % gy).replace('__ANGULO__', '%g' % float(cfg['personaje']['angulo_entrada']))
       .replace('__SUBS_IZQ__', '%g' % s['izquierda']).replace('__SUBS_ARR__', '%g' % s['arriba']).replace('__SUBS_ANCHO__', '%g' % s['ancho']))
CIFRAS = set('dos tres cuatro cinco seis siete ocho nueve diez once doce quince veinte treinta cuarenta cincuenta sesenta setenta ochenta noventa cien ciento doscientos trescientos quinientos mil millón millon millones billones'.split())
ABRE = re.compile(r'\babre\(\s*[^,()]+(?:\([^()]*\))?\s*,\s*([0-9]*\.?[0-9]+)')   # abre($("win"), 0.4): la ventana que se abre a ese segundo
def plan_golpes(plan, R, P, vol=1.0):
    """Los golpes y su capa de sonidos (19-nov-2026). Los golpes de zoom calcan el original (motor/calco.py): solo donde
    el vídeo original tiene un movimiento o un zoom, alineado por frase; sin original medido, ninguno. Los sonidos de lo
    que pasa en pantalla van siempre, cada uno en su segundo: la ventana que se abre, el corte a vídeo real, las cifras
    y el cierre."""
    S, comp = [], {}
    for e in plan:
        comp[e['id']] = open(os.path.join(P, 'compositions', e['id'] + '.html'), encoding='utf-8').read()
    es_video = lambda e: '<video' in comp[e['id']]
    for i, e in enumerate(plan):
        if i and es_video(e): S.append(('clic-ui-%d' % (i % 4 + 1), e['s'], 0.05, 0.14))   # el vídeo real: un clic suave, nunca un silbido (decisión 19-nov-2026)
        elif i:
            for j, t in enumerate(sorted({round(float(x), 3) for x in ABRE.findall(comp[e['id']])})[:4]):
                if t < e['e'] - e['s']: S.append(('clic-raton-%d' % ((i + j) % 3 + 1), round(e['s'] + t + 0.02, 3), 0.16, 0.22))   # la ventana se abre con un clic, en su segundo
    G, mov = [], calco.carga(P)
    if mov:
        G, ev, A = calco.golpes(mov, plan, R, es_video)
        print('golpes:', calco.guarda_mapa(P, mov, A, ev, G, plan))
    else:
        print('golpes: ninguno (no hay original/movimiento.json: sin el original medido no se inventa ningún golpe)')
    for k, g in enumerate(G):
        if g['tipo'] == 'entrada':
            w, d, v = ('whoosh-in-largo', 0.55, 0.63) if g['d'] >= 0.3 else ('whoosh-in-medio', 0.34, 1.0)
            S += [(w, max(0.0, g['t'] - d), d, v), ('bump-suave-%d' % (k % 3 + 1), g['t'], 0.3, 0.35), ('tick-1', g['t'], 0.07, 0.13)]
            if g['f'] >= 0.8: S.append(('onda-1', g['t'], 0.8, 0.28))
        else:
            if g['d'] >= 0.1: S.append(('whoosh-in-corto', max(0.0, g['t'] - 0.22), 0.22, 0.71))
            S += [('bump-suave-2', g['t'], 0.3, 0.3), ('tick-1', g['t'], 0.07, 0.13)]
    # 19-nov-2026: muy rico en sonidos. Las cifras cuentan y tintinean, y el cierre brilla. El estilo visual no cambia.
    for a_, b_, k in R['trozos']:
        trozo = R['palabras'][a_:b_ + 1]; txt = ' '.join(x['t'] for x in trozo).lower()
        p = next((x for x in trozo if any(c.isdigit() for c in x['t']) or x['t'].strip('¡¿.,;:!?').lower() in CIFRAS), None)   # la voz dice las cifras en letra
        if p:
            S += [('contador-%d' % (j % 3 + 1), round(p['s'] + j * 0.05, 3), 0.03, 0.09) for j in range(6)]
            S.append(('moneda-%d' % (k % 3 + 1), round(p['s'] + 0.32, 3), 0.42, 0.16) if any(m in txt for m in ('€', '$', 'euro', 'dólar', 'dolar')) else ('nota-%d' % (k % 8 + 1), round(p['s'] + 0.32, 3), 0.75, 0.13))
    if len(plan) > 1: S += [('exito-1', round(plan[-1]['s'] + 0.3, 3), 1.0, 0.22), ('brillo-1', round(plan[-1]['s'] + 0.38, 3), 1.0, 0.13)]
    return G, [(n, t0, d, round(min(1.0, v * vol), 3)) for n, t0, d, v in S]

ritmo = cfg.get('ritmo')
if ritmo:
    shutil.copytree(os.path.join(AQUI, 'sonidos'), os.path.join(P, 'sonidos'), dirs_exist_ok=True)
    gl = ritmo.get('golpes') or {}
    golpes, sonidos = plan_golpes(plan, R, P, gl.get('volumen', 1.0)) if gl.get('activo') else ([], [])
    con_golpe = {g['id'] for g in golpes if g['tipo'] == 'entrada'}
    # pop.wav no viene con la plantilla (sin licencia clara): si pones uno CC0 en motor/sonidos/, suena; si no, se omite
    hay_pop = os.path.exists(os.path.join(AQUI, 'sonidos', 'pop.wav'))
    for a_, b_, k in (R['trozos'] if hay_pop else []):
        t_pop = R['palabras'][k]['s']
        # 005 (QA 4-nov-2026): si la palabra clave lleva delante una palabra corta del mismo trozo («El martes»), el pop
        # caía encima de ella y la tapaba en la mezcla («Martes que viene»). Se retrasa un poco, ya dentro de la clave.
        if k > a_ and len(R['palabras'][k - 1]['t'].strip('¡¿.,;:!?')) <= 3: t_pop += 0.12
        sonidos.append(('pop', t_pop, 0.09, ritmo['volumen_pop']))
    tags = ['<audio id="sfx-%d" src="sonidos/%s.wav" data-start="%.3f" data-duration="%.2f" data-track-index="%d" data-volume="%.2f"></audio>' % (i, n, t0, d, 20 + i, v) for i, (n, t0, d, v) in enumerate(sonidos)]
    js = {k: v for k, v in ritmo.items() if not k.startswith('_')}
    out = out.replace('<!--SONIDOS-->', '\n      '.join(tags)).replace('<!--RIG_SCRIPT-->', '<script>window.RITMO = %s; window.GOLPES = %s;</script>\n    <!--RIG_SCRIPT-->' % (json.dumps(js), json.dumps(golpes)))
else:
    out = out.replace('<!--SONIDOS-->', '')
def scripts_de(r, hueco):
    """Los .js del personaje de ese hueco (ya copiados en personajes/<id>/ por proyecto.py), con la captura de su montar()."""
    for f in r['archivos'] + ([r['pix']] if r.get('pix') else []):
        if not os.path.exists(os.path.join(P, f)):
            sys.exit('Falta %s: el personaje no está en el proyecto. Ejecuta antes python3 motor/proyecto.py --cuenta <nombre>.' % f)
    s = '<script>window.__fabricaAntes();</script>\n    ' + '\n    '.join('<script src="%s"></script>' % f for f in r['archivos'])
    s += '\n    <script>window.__fabricaCaptura(%s, %s);</script>' % (json.dumps(hueco), json.dumps(r.get('global')))
    if r.get('pix'):
        s += '\n    <script src="%s"></script>\n    <script>window.__fabricaPix(%s);</script>' % (r['pix'], json.dumps(hueco))
    return s
botones = ''
if rig:
    scripts = scripts_de(rig, 'B')
    cajas = '<div id="pj-rig" data-layout-allow-overflow style="position:absolute;left:%gpx;top:%gpx;width:%gpx;height:%gpx;z-index:50"></div>' % (rig['izquierda'], rig['arriba'], rig['ancho'], rig['alto'])
    if rigx:      # DUPLA: el personaje de la izquierda (hueco X) y lo que comparten los dos rigs (motor/dupla.js)
        shutil.copy(os.path.join(AQUI, 'dupla.js'), os.path.join(P, 'dupla.js'))
        scripts = '<script src="dupla.js"></script>\n    ' + scripts + '\n    ' + scripts_de(rigx, 'X') + '\n    <script>window.DUPLA = %s;</script>' % json.dumps(
            {'B': {k: rig[k] for k in ('quien', 'espejo', 'base', 'plano') if k in rig}, 'X': {k: rigx[k] for k in ('quien', 'espejo', 'base', 'plano') if k in rigx}})
        cajas += '\n      <div id="pj-rig-x" data-layout-allow-overflow style="position:absolute;left:%gpx;top:%gpx;width:%gpx;height:%gpx;z-index:50"></div>' % (rigx['izquierda'], rigx['arriba'], rigx['ancho'], rigx['alto'])
        botones = '<div class="bt" id="bt-x"><span data-pix="pjX" data-px="3"></span>%s.exe</div>\n        ' % html.escape(rigx.get('nombre', 'X'))
    elif cfg.get('dupla_siempre'):   # SOLO: el único personaje en su esquina, con la puesta en escena de la dupla (motor/dupla.js)
        shutil.copy(os.path.join(AQUI, 'dupla.js'), os.path.join(P, 'dupla.js'))
        scripts = '<script src="dupla.js"></script>\n    ' + scripts + '\n    <script>window.DUPLA = %s;</script>' % json.dumps(
            {'B': {k: rig[k] for k in ('quien', 'espejo', 'base', 'plano') if k in rig}})
    botones += '<div class="bt" id="bt-b"><span data-pix="pjB" data-px="3"></span>%s.exe</div>' % html.escape(rig.get('nombre', 'B'))
    out = out.replace('<!--RIG_SCRIPT-->', scripts).replace('<!--RIG_CAJA-->', cajas)
else:
    out = out.replace('<!--RIG_SCRIPT-->', '').replace('<!--RIG_CAJA-->', '')
out = out.replace('<!--BOTONES_PJ-->', botones)
# ---- el fondo de la cuenta (plantillas/fondos/<nombre>/, copiado a fondo/ por proyecto.py)
if os.path.exists(os.path.join(P, 'fondo', 'fondo.js')):
    fp = os.path.join(P, 'fondo', 'fondo.json')
    params = json.load(open(fp, encoding='utf-8')).get('parametros', {}) if os.path.exists(fp) else {}
    params = {k: v for k, v in params.items() if not k.startswith('_')}
    params.update(cfg.get('fondo_ajustes') or {})
    out = out.replace('<!--FONDO_SCRIPT-->', '<script src="fondo/fondo.js"></script>\n    <script>window.FONDO = %s;</script>' % json.dumps(params, ensure_ascii=False))
else:
    out = out.replace('<!--FONDO_SCRIPT-->', '')
# QUESITO (4-nov-2026): solo si el guion lo pide, el diagrama de quesitos fijo (motor/quesito.js) entra al final del body
if R.get('quesito'):
    shutil.copy(os.path.join(AQUI, 'quesito.js'), os.path.join(P, 'quesito.js'))
    out = out.replace('</body>', '  <script src="quesito.js"></script>\n  </body>', 1)
elif os.path.exists(os.path.join(P, 'quesito.js')): os.remove(os.path.join(P, 'quesito.js'))   # el guion ya no lo pide
open(os.path.join(P, 'index.html'), 'w', encoding='utf-8').write(out)
# GSAP no viaja dentro del kit: se baja una vez de su CDN oficial y se queda en motor/.
GSAP = os.path.join(AQUI, 'gsap.min.js')
if not os.path.exists(GSAP):
    import urllib.request
    URL_GSAP = 'https://cdnjs.cloudflare.com/ajax/libs/gsap/3.14.2/gsap.min.js'
    print('primera vez: bajando GSAP 3.14.2 de ' + URL_GSAP)
    urllib.request.urlretrieve(URL_GSAP, GSAP)
for f in ('ayudas.js', 'gsap.min.js', 'iconos.js'): shutil.copy(os.path.join(AQUI, f), os.path.join(P, f))
shutil.copytree(os.path.join(AQUI, 'fuentes'), os.path.join(P, 'fuentes'), dirs_exist_ok=True)

print('index.html escrito con', len(hosts), 'escenas | duracion', R['duracion'], 's')
if rig:
    print('personajes: ' + ' · '.join('%s %s (%s)' % (h, r.get('nombre', h), ', '.join(r['archivos'])) for h, r in (('X', rigx), ('B', rig)) if r))
else:
    print('personaje: %s%s | caja %g,%g de %gx%g | giro del hombro (%g, %g) desde %s' % (os.path.basename(ruta_svg), ' (EJEMPLO, no es el tuyo)' if es_ejemplo else '', izq, arr, ancho, alto, gx, gy, origen_giro))
print('fondo: %s' % (cfg.get('fondo') or 'liso (sin fondo/)'))
if faltan:
    print('HAY QUE DIBUJAR %d escena(s) (esqueletos en motor/escenas/):' % len(faltan))
    for e in faltan:
        print('  - %s | filas %s | %.2f a %.2f s | %s' % (e['id'], [f['n'] for f in e['filas']], e['s'], e['e'], e['descripcion'][:100]))
