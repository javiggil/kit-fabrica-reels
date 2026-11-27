#!/usr/bin/env python3
"""Radar de la cuenta, sin nadie delante: cuentas del nicho → reels top → fichas para escribir guiones.

1. CUENTAS: si no hay lista (<rutas.datos>/radar/cuentas.json) o tiene más de 8 semanas, un `claude -p` busca cuentas
   del nicho (idioma, país, nicho, semillas y hashtags del yaml), las verifica de forma escéptica y las ordena.
2. REELS: SIEMPRE con Chrome y la skill ig-research (~/.claude/skills/ig-research). Preflight: Chrome abierto con
   depuración remota y la sesión de Instagram iniciada; si no, sale con código 20/21 y un mensaje para el correo
   (también en <fecha>/estado.json). Scrapea las cuentas y hashtags, elige los reels de más interacción, baja su audio
   y lo transcribe en local (whisper.cpp).
3. FICHAS: un `claude -p` (sonnet) analiza cada reel → hook original literal, orden de ideas, datos, analogías, por qué
   funciona, explica_tema sí/no, encaje y si repite un guion que ya existe.
4. SIN REPETIDOS: fuera los reels que ya tienen guion en la cuenta o ya se analizaron en otra tanda; como mucho dos por
   tema en la tanda.
Salida: <rutas.datos>/radar/<fecha>/fichas.json (y estado.json, seleccion.json, lista.json, trazas).

Uso:
    python3 radar/radar.py --cuenta ejemplo [--dry-run]
    python3 radar/radar.py --cuenta ejemplo --solo-preflight          # solo comprueba Chrome y la sesión
    python3 radar/radar.py --cuenta ejemplo --forzar-cuentas           # rehace la lista de cuentas aunque sea nueva
    python3 radar/radar.py --cuenta ejemplo --desde-proyecto dupla-lote-2 --postid De9_wrAB90p   # reels ya bajados
    python3 radar/radar.py --cuenta ejemplo --importar-cuentas ~/.claude/skills/ig-research/projects/dupla-radar-economia/radar-cuentas.json

Códigos de salida: 0 bien · 2 configuración · 10 falló claude · 20 Chrome no abierto · 21 sin sesión de Instagram
· 22 falló el scrape · 23 falló el audio o la transcripción · 24 falta ig-research · 30 no hay reels nuevos.
Interfaz para motor/: ejecutar_radar(cuenta, ...) -> {ok, codigo, motivo, mensaje_correo, fichas, ...}.
"""
import argparse
import json
import math
import os
import re
import shlex
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from guiones import comun  # noqa: E402
from motor import plataforma  # noqa: E402
from guiones.comun import (IG_RESEARCH, RAIZ, argumentos_cuenta, cargar_cuenta, inventario, log,  # noqa: E402
                           postids_usados, rellenar)

AQUI = Path(__file__).resolve().parent
PROMPTS = AQUI / 'prompts'
VIGENCIA_DIAS = 56                 # la lista de cuentas se rehace a las 8 semanas
CUENTAS_A_SCRAPEAR = 15
POSTS_POR_CUENTA = 12
POSTS_POR_HASHTAG = 15
MIN_ENCAJE = 7
MAX_POR_TEMA = 2
CODIGO = {'ok': 0, 'config': 2, 'claude': 10, 'chrome': 20, 'sesion': 21, 'scrape': 22, 'audio': 23, 'ig_research': 24,
          'sin_reels': 30}


def chrome_cmd(puerto):
    """La orden para abrir el Chrome del radar en este sistema, lista para copiar y pegar en la terminal."""
    partes = [plataforma.chrome(), f'--remote-debugging-port={puerto}', f'--user-data-dir={IG_RESEARCH / "chrome-profile"}']
    return subprocess.list2cmdline(partes) if plataforma.ES_WIN else ' '.join(shlex.quote(p) for p in partes)
HERR_BUSCAR = ['Read', 'Write', 'Glob', 'Grep', 'WebSearch', 'WebFetch', 'Agent', 'Task']
HERR_FICHAS = ['Read', 'Write', 'Glob', 'Grep', 'Agent', 'Task', 'Bash(ls:*)', 'Bash(cat:*)', 'Bash(head:*)', 'Bash(wc:*)']


class Parada(Exception):
    """Fin limpio del radar con su código y su mensaje para el correo."""

    def __init__(self, motivo, mensaje, **extra):
        super().__init__(mensaje)
        self.motivo, self.mensaje, self.extra = motivo, mensaje, extra


# ---------------------------------------------------------------- 2a. preflight de Chrome

def preflight(marca='la cuenta'):
    """¿Chrome con depuración remota y sesión de Instagram? Solo comprueba. Devuelve (ok, motivo, mensaje, info)."""
    if not (IG_RESEARCH / 'scripts' / 'scrape.js').exists():
        return False, 'ig_research', f'No está la skill ig-research en {IG_RESEARCH}: el radar de {marca} no puede bajar reels.', {}
    try:
        p = subprocess.run(['node', str(AQUI / 'sesion_ig.mjs')], capture_output=True, text=True, timeout=60,
                           env={**os.environ, 'IG_RESEARCH_DIR': str(IG_RESEARCH)})
        info = json.loads((p.stdout.strip().splitlines() or ['{}'])[-1])
    except Exception as e:
        info, p = {'ok': False, 'motivo': 'chrome', 'detalle': str(e)[:200]}, None
    puerto = info.get('puerto', 9222)
    if info.get('ok'):
        return True, 'ok', f'Chrome con la sesión de Instagram en el puerto {puerto}.', info
    if info.get('motivo') == 'sesion':
        return False, 'sesion', (
            f'El radar de {marca} no ha bajado reels: el Chrome del puerto {puerto} está abierto pero SIN la sesión de '
            'Instagram (o ha caducado). Entra en instagram.com en esa ventana con la cuenta secundaria del radar, deja '
            'la pestaña abierta y relanza el radar.'), info
    if info.get('motivo') == 'ig-research':
        return False, 'ig_research', f'Falta la instalación de ig-research ({info.get("detalle")}).', info
    return False, 'chrome', (
        f'El radar de {marca} no ha bajado reels: no hay un Chrome abierto con la depuración remota en el puerto '
        f'{puerto}. Ábrelo con:\n  {chrome_cmd(puerto)}\nentra en instagram.com con la sesión iniciada, '
        'deja la pestaña de Instagram visible y relanza el radar.'), info


# ---------------------------------------------------------------- 1. la lista de cuentas

def lista_cuentas(cuenta):
    f = cuenta.datos / 'radar' / 'cuentas.json'
    if not f.exists():
        return None, None
    try:
        d = json.loads(f.read_text(encoding='utf-8'))
        edad = (date.today() - date.fromisoformat(d.get('fecha', '1970-01-01'))).days
        return d, edad
    except Exception:
        return None, None


def segmentos(cuenta):
    lengua = str(cuenta.idioma).split('-')[0].lower()
    n = cuenta.nicho
    s = [f'creadores y medios en {cuenta.idioma_nombre} ({cuenta.pais or "su país"}) que explican {n}']
    if lengua == 'es':
        s.append(f'creadores en español de Latinoamérica y del EE. UU. hispano que explican {n}')
    elif lengua == 'en':
        s.append(f'creadores en inglés fuera de EE. UU. (Reino Unido, Canadá, Australia, India) que explican {n}')
    else:
        s.append(f'creadores en {comun.IDIOMAS.get(lengua, lengua)} de otros países que explican {n}')
    if lengua != 'en':
        s.append(f'los creadores más grandes en INGLÉS (EE. UU., Reino Unido, Canadá, Australia, India) que explican {n}: '
                 'el mercado más grande; sus temas y hooks se traducen')
    s.append(f'cuentas de {n} en CUALQUIER idioma con formato ANIMADO, faceless, con personajes, ilustración o sketches '
             f'(lo más parecido a: {formato(cuenta)})')
    s.append(f'MEDIOS y MARCAS de {n} con reels explicativos de mucho alcance')
    sem = cuenta.radar.get('semillas') or []
    if sem:
        s.append('cuentas parecidas a las semillas (' + ', '.join('@' + x.lstrip('@') for x in sem) +
                 '): mismo tema y formato, con alcance parecido o mayor')
    tags = cuenta.radar.get('hashtags') or []
    if tags:
        s.append('las cuentas que más salen en los hashtags ' + ', '.join('#' + t.lstrip('#') for t in tags))
    return s


def formato(cuenta):
    if cuenta.dinamica == 'solo' or len(cuenta.personajes) == 1:
        return 'un personaje animado inventado que lo explica a cámara'
    return ('dos personajes animados inventados que lo explican conversando'
            + (' y se pican' if cuenta.dinamica == 'dupla-mal' else ' con complicidad'))


def buscar_cuentas(cuenta, dir_dia, dry_run=False):
    hoy = date.today().isoformat()
    salida = dir_dia / 'cuentas-busqueda.json'
    n_tanda = int(cuenta.radar.get('reels_por_tanda') or 20)
    prompt = rellenar((PROMPTS / 'PROMPT-cuentas.md').read_text(encoding='utf-8'), {
        'MARCA': cuenta.marca, 'INSTAGRAM': cuenta.instagram, 'NICHO': cuenta.nicho, 'PUBLICO': cuenta.publico,
        'IDIOMA_NOMBRE': cuenta.idioma_nombre, 'FORMATO': formato(cuenta),
        'SEMILLAS': ', '.join('@' + x.lstrip('@') for x in cuenta.radar.get('semillas') or []) or '(ninguna)',
        'HASHTAGS': ', '.join('#' + x.lstrip('#') for x in cuenta.radar.get('hashtags') or []) or '(ninguno)',
        'SEGMENTOS': '\n' + '\n'.join(f'   - {x}' for x in segmentos(cuenta)),
        'MERCADOS': f'peso fuerte en {cuenta.idioma_nombre} y en inglés, algo del resto',
        'REELS_TOTAL': n_tanda * 8, 'SALIDA': str(salida),
    })
    log('busco las cuentas del nicho (claude -p, puede tardar)')
    r = comun.lanzar(prompt, 'cuentas', dir_dia / 'trazas', cwd=dir_dia if not dry_run else RAIZ, salida=salida,
                     modelo='opus', herramientas=HERR_BUSCAR, timeout=2 * 3600, dry_run=dry_run)
    if dry_run:
        return None
    if not r.ok or not isinstance(r.datos, dict) or not r.datos.get('monitor'):
        raise Parada('claude', f'La búsqueda de cuentas del radar de {cuenta.marca} no ha salido ({r.error[-300:]}). '
                     f'Traza: {r.traza}', traza=str(r.traza))
    d = r.datos
    ya = {m['handle'].lstrip('@').lower() for m in d['monitor']}
    for s in cuenta.radar.get('semillas') or []:      # las semillas entran siempre
        if s.lstrip('@').lower() not in ya:
            d['monitor'].append({'rank': len(d['monitor']) + 1, 'handle': s.lstrip('@').lower(), 'por_que': 'semilla de la cuenta',
                                 'reels_a_sacar': POSTS_POR_CUENTA})
    d.update({'fecha': hoy, 'cuenta': cuenta.nombre, 'nicho': cuenta.nicho})
    destino = cuenta.datos / 'radar' / 'cuentas.json'
    destino.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    log(f'{len(d["monitor"])} cuentas a monitorizar → {destino}')
    return d


def importar_cuentas(cuenta, origen):
    """Siembra <datos>/radar/cuentas.json con un ranking hecho antes (un radar-cuentas.json:
    {ranking: {monitor: [{rank, handle, language, country, followers, kind, format, why, reels_to_pull}]}}), con la
    fecha del archivo, para no pagar otra búsqueda mientras siga vigente."""
    origen = Path(origen)
    d = json.loads(origen.read_text(encoding='utf-8'))
    r = d.get('ranking', d)
    monitor = [{'rank': m.get('rank', i + 1), 'handle': str(m.get('handle', '')).lstrip('@').lower(),
                'idioma': m.get('idioma') or m.get('language'), 'pais': m.get('pais') or m.get('country'),
                'seguidores': m.get('seguidores') or m.get('followers'), 'tipo': m.get('tipo') or m.get('kind'),
                'formato': m.get('formato') or m.get('format'), 'por_que': m.get('por_que') or m.get('why'),
                'reels_a_sacar': m.get('reels_a_sacar') or m.get('reels_to_pull') or POSTS_POR_CUENTA}
               for i, m in enumerate(r.get('monitor', [])) if m.get('handle')]
    if not monitor:
        sys.exit(f'{origen} no tiene ranking.monitor')
    salida = {'fecha': date.fromtimestamp(origen.stat().st_mtime).isoformat(), 'cuenta': cuenta.nombre,
              'nicho': cuenta.nicho, 'importado_de': str(origen), 'monitor': monitor,
              'reserva': [{'handle': b.get('handle'), 'por_que': b.get('por_que') or b.get('why')} for b in r.get('bench', [])],
              'descartadas': [{'handle': b.get('handle'), 'por_que': b.get('por_que') or b.get('why')} for b in r.get('discarded', [])],
              'notas': r.get('notas') or r.get('notes', '')}
    destino = cuenta.datos / 'radar' / 'cuentas.json'
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding='utf-8')
    log(f'{len(monitor)} cuentas importadas (fecha {salida["fecha"]}) → {destino}')
    return salida


# ---------------------------------------------------------------- 2b. scrape con ig-research

def node(args, log_path, timeout):
    with open(log_path, 'a') as fo:
        fo.write(f'\n$ node {" ".join(shlex.quote(a) for a in args)}  ({datetime.now():%Y-%m-%d %H:%M})\n')
        fo.flush()
        try:
            p = subprocess.run(['node', *args], cwd=str(IG_RESEARCH), stdout=fo, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, timeout=timeout,
                               env={**os.environ, 'IG_RESEARCH_DIR': str(IG_RESEARCH),
                                    **{k: v for k, v in plataforma.con_path().items() if k.upper() == 'PATH'}})
            return p.returncode
        except subprocess.TimeoutExpired:
            fo.write(f'\nTIMEOUT ({timeout}s)\n')
            return 124


def config_proyecto(cuenta, lista):
    fuera = {h.lstrip('@').lower() for h in cuenta.radar.get('fuera') or []}   # radar.fuera: cuentas vetadas (opcional)
    monitor = sorted((m for m in lista.get('monitor', []) if m['handle'].lstrip('@').lower() not in fuera),
                     key=lambda m: m.get('rank', 999))[:CUENTAS_A_SCRAPEAR]
    return {
        'name': f'Radar de {cuenta.marca} · {date.today().isoformat()}',
        'niche': cuenta.nicho,
        'searchTerms': [t.lstrip('#') for t in cuenta.radar.get('hashtags') or []],
        'competitors': [f'https://www.instagram.com/{m["handle"].lstrip("@")}/' for m in monitor],
        'browserPort': 9222,
        'maxPostsPerSearch': POSTS_POR_HASHTAG,
        'maxCompetitorPosts': POSTS_POR_CUENTA,
        'topAudio': 0,          # el audio lo baja el radar solo de los elegidos (bajar.mjs)
        'topFollowers': 0,
    }


def autor(p):
    """El handle del reel: author; si no, competitor:@x; si no, el principio del pie («handleVerified 3w…»)."""
    src = str(p.get('source') or '')
    pie = re.split(r'Verified|\s\d+[wdhy]\b|•|\s', str(p.get('caption') or ''))[0]
    return str(p.get('author') or (src[12:] if src.startswith('competitor:@') else pie or src)).lower().strip(',')


def interaccion(p):
    """La de elegir-y-bajar.mjs (decisión 2-nov): likes + 3 × comentarios + vistas / 40, en números absolutos."""
    return (p.get('likesNum') or p.get('likes') or 0) + 3 * (p.get('commentsNum') or p.get('comentarios') or 0) \
        + (p.get('viewsNum') or p.get('vistas') or 0) / 40


def candidatos(dir_proj):
    """Los reels de un proyecto de ig-research: de seleccion.json si lo hay; si no, de raw-posts.json."""
    sel, raw = dir_proj / 'seleccion.json', dir_proj / 'raw-posts.json'
    out = []
    if sel.exists():
        for e in json.loads(sel.read_text(encoding='utf-8')):
            out.append({'postId': e['postId'], 'cuenta': e.get('cuenta'), 'url': e.get('url'), 'likes': e.get('likes'),
                        'comentarios': e.get('comentarios'), 'vistas': e.get('vistas'),
                        'interaccion': e.get('interaccion') or round(interaccion(e)), 'caption': e.get('caption', '')})
    elif raw.exists():
        vistos = set()
        for p in json.loads(raw.read_text(encoding='utf-8')).get('posts', []):
            if p.get('type') != 'reel' or p.get('postId') in vistos:
                continue
            vistos.add(p['postId'])
            out.append({'postId': p['postId'], 'cuenta': autor(p),
                        'url': p.get('url') or 'https://www.instagram.com' + str(p.get('href', '')),
                        'likes': p.get('likesNum'), 'comentarios': p.get('commentsNum'), 'vistas': p.get('viewsNum'),
                        'interaccion': round(interaccion(p)), 'caption': str(p.get('caption') or '')[:400]})
    return out


def elegir(reels, n, excluir, fuera=()):
    tope = max(2, math.ceil(n / 5))     # que no se lo lleve todo una sola cuenta
    fuera = {h.lstrip('@').lower() for h in fuera}
    por_cuenta, out = {}, []
    for r in sorted(reels, key=lambda r: -(r.get('interaccion') or 0)):
        if r['postId'] in excluir or str(r.get('cuenta') or '').lower() in fuera:
            continue
        por_cuenta[r['cuenta']] = por_cuenta.get(r['cuenta'], 0) + 1
        if por_cuenta[r['cuenta']] <= tope and len(out) < n:
            out.append(r)
    return out


def ficheros_de(postid, dir_proj):
    """Transcripción y capturas del reel (las capturas pueden estar en otro proyecto de ig-research)."""
    t = dir_proj / 'transcripts' / f'{postid}.txt'
    if not t.exists():
        hits = sorted((IG_RESEARCH / 'projects').glob(f'*/transcripts/{postid}.txt'))
        t = hits[0] if hits else t
    caps = sorted(str(p) for p in (dir_proj / 'hook-screenshots').glob(f'{postid}_*s.jpg'))
    if not caps:
        caps = sorted(str(p) for p in (IG_RESEARCH / 'projects').glob(f'*/hook-screenshots/{postid}_*s.jpg'))[:3]
    return t, caps


def analizados_antes(cuenta, hoy):
    out = set()
    for f in (cuenta.datos / 'radar').glob('*/fichas.json'):
        if f.parent.name == hoy:
            continue
        try:
            out |= {x['postId'] for x in json.loads(f.read_text(encoding='utf-8')).get('fichas', [])}
        except Exception:
            pass
    return out


# ---------------------------------------------------------------- 3. fichas

def analizar(cuenta, items, dir_dia, proyecto_ig, dry_run=False):
    lista = dir_dia / 'lista.json'
    salida = dir_dia / 'fichas-crudas.json'
    inv = inventario(cuenta.guiones)
    if not dry_run:
        lista.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding='utf-8')
    prompt = rellenar((PROMPTS / 'PROMPT-fichas.md').read_text(encoding='utf-8'), {
        'MARCA': cuenta.marca, 'INSTAGRAM': cuenta.instagram, 'NICHO': cuenta.nicho, 'PUBLICO': cuenta.publico,
        'IDIOMA_NOMBRE': cuenta.idioma_nombre, 'LISTA': str(lista), 'SALIDA': str(salida),
        'TITULOS': '\n'.join(f'- {g["numero"]:02d} · {g["titulo"]}' for g in inv) or '- (ninguno)',
    })
    dirs = {str(dir_dia), str(IG_RESEARCH / 'projects'), str(cuenta.guiones)}
    log(f'analizo {len(items)} reels (claude -p sonnet)')
    r = comun.lanzar(prompt, 'fichas', dir_dia / 'trazas', cwd=dir_dia if not dry_run else RAIZ, salida=salida,
                     modelo='sonnet', herramientas=HERR_FICHAS, add_dirs=dirs, timeout=2 * 3600, dry_run=dry_run)
    if dry_run:
        return None
    crudas = r.datos.get('fichas') if isinstance(r.datos, dict) else None
    if not r.ok or not crudas:
        raise Parada('claude', f'El análisis de reels del radar de {cuenta.marca} no ha salido ({r.error[-300:]}). '
                     f'Traza: {r.traza}', traza=str(r.traza))
    por_id = {f.get('postId'): f for f in crudas}
    fichas, por_tema = [], {}
    for it in sorted(items, key=lambda x: -(x.get('interaccion') or 0)):
        f = {**it, **{k: v for k, v in por_id.get(it['postId'], {}).items() if k != 'postId'}}
        f['proyecto_ig'] = proyecto_ig
        if it['postId'] not in por_id:
            f.update({'apta': False, 'motivo': 'sin ficha: el análisis no lo devolvió'})
        else:
            apta = bool(f.get('explica_tema')) and (f.get('encaje') or 0) >= MIN_ENCAJE \
                and not str(f.get('repetido_de') or '').strip()   # noticia solo de fuera: vale (decisión 22-nov-2026)
            k = f.get('tema_clave') or it['postId']
            if apta:
                por_tema[k] = por_tema.get(k, 0) + 1
                if por_tema[k] > MAX_POR_TEMA:
                    apta = False
                    f['motivo'] = f'tema repetido en la tanda ({k}); ' + str(f.get('motivo', ''))
            f['apta'] = apta
        fichas.append(f)
    return fichas


# ---------------------------------------------------------------- el radar entero

def ejecutar_radar(cuenta, dry_run=False, forzar_cuentas=False, desde_proyecto=None, postids=None, n=None):
    hoy = date.today().isoformat()
    dir_dia = cuenta.datos / 'radar' / hoy
    estado = {'cuenta': cuenta.nombre, 'fecha': hoy, 'ok': False, 'codigo': 0, 'motivo': '', 'mensaje_correo': '',
              'fichas': None}
    try:
        from motor.preflight import volumen_de
        vol = volumen_de(cuenta.datos)
        if vol and not Path(vol).exists():
            raise Parada('config', f'El disco de los datos de {cuenta.marca} ({vol}) no está montado.')
        if not dry_run:
            (dir_dia / 'trazas').mkdir(parents=True, exist_ok=True)
        n = n or int(cuenta.radar.get('reels_por_tanda') or 20)
        excluir = postids_usados(cuenta.guiones) | analizados_antes(cuenta, hoy)

        if desde_proyecto:
            # reels ya bajados por ig-research: ni lista de cuentas ni scrape
            proyecto_ig = desde_proyecto
            dir_proj = IG_RESEARCH / 'projects' / desde_proyecto
            reels = candidatos(dir_proj)
            if postids:
                # pedidos a mano: solo se quitan si ya tienen guion (aunque se analizaran en otra tanda)
                reels = [r for r in reels if r['postId'] in postids]
                excluir = postids_usados(cuenta.guiones)
            log(f'{len(reels)} reels en {desde_proyecto}')
        else:
            # 1. cuentas
            lista, edad = lista_cuentas(cuenta)
            if lista is None or edad is None or edad > VIGENCIA_DIAS or forzar_cuentas:
                log(f'lista de cuentas {"nueva" if lista is None else f"de hace {edad} días"}: la rehago')
                lista = buscar_cuentas(cuenta, dir_dia, dry_run) or lista or {'monitor': [
                    {'rank': i + 1, 'handle': s} for i, s in enumerate(cuenta.radar.get('semillas') or [])]}
            else:
                log(f'lista de cuentas de hace {edad} días: vale ({len(lista.get("monitor", []))} cuentas)')
            # 2. preflight, scrape, elegir, audio, transcribir
            ok, motivo, mensaje, info = preflight(cuenta.marca)
            log(f'preflight: {mensaje}')
            if not ok and not dry_run:
                raise Parada(motivo, mensaje, preflight=info)
            proyecto_ig = f'fabrica-{cuenta.nombre}-{hoy}'
            dir_proj = IG_RESEARCH / 'projects' / proyecto_ig
            cfg = config_proyecto(cuenta, lista)
            if dry_run:
                log(f'escribiría {dir_proj}/config.json: {len(cfg["competitors"])} cuentas, hashtags {cfg["searchTerms"]}')
                log(f'$ cd {IG_RESEARCH} && node scripts/scrape.js {proyecto_ig}   (deja la pestaña de Instagram visible)')
                log(f'elegiría los {n} reels de más interacción (sin los {len(excluir)} ya usados o analizados), '
                    f'bajaría su audio (radar/bajar.mjs) y los transcribiría (scripts/transcribe.js)')
                reels = []
            else:
                dir_proj.mkdir(parents=True, exist_ok=True)
                (dir_proj / 'config.json').write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
                log(f'scrape de {len(cfg["competitors"])} cuentas y {len(cfg["searchTerms"])} hashtags (ig-research)')
                rc = node(['scripts/scrape.js', proyecto_ig], dir_dia / 'scrape.log', timeout=4 * 3600)
                reels = candidatos(dir_proj)
                if rc != 0 and not reels:
                    raise Parada('scrape', f'El scrape del radar de {cuenta.marca} ha fallado (código {rc}): mira '
                                 f'{dir_dia / "scrape.log"}. Si Chrome se cerró, ábrelo y relanza.')
        elegidos = elegir(reels, n, excluir, cuenta.radar.get('fuera') or [])
        log(f'{len(reels)} reels candidatos; elijo {len(elegidos)} (fuera {len(excluir)} ya usados o analizados)')
        if not elegidos:
            if dry_run and not desde_proyecto:
                return {**estado, 'ok': True, 'dry_run': True}
            raise Parada('sin_reels', f'El radar de {cuenta.marca} no ha encontrado reels nuevos que analizar.')

        # audio y transcripción de los que no la tengan
        sin_txt = [e for e in elegidos if not ficheros_de(e['postId'], dir_proj)[0].exists()]
        if sin_txt:
            log(f'{len(sin_txt)} reels sin transcripción: bajo el audio y transcribo')
            if dry_run:
                log('(dry-run: no bajo nada)')
            else:
                ok, motivo, mensaje, info = preflight(cuenta.marca)
                if not ok:
                    raise Parada(motivo, mensaje, preflight=info)
                (dir_dia / 'seleccion.json').write_text(json.dumps(sin_txt, ensure_ascii=False, indent=1), encoding='utf-8')
                rc = subprocess.run(['node', str(AQUI / 'bajar.mjs'), proyecto_ig, str(dir_dia / 'seleccion.json')],
                                    cwd=str(IG_RESEARCH), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                    timeout=3600, env={**os.environ, 'IG_RESEARCH_DIR': str(IG_RESEARCH)}).returncode
                rc2 = node(['scripts/transcribe.js', proyecto_ig], dir_dia / 'transcribe.log', timeout=3 * 3600)
                faltan = [e for e in sin_txt if not ficheros_de(e['postId'], dir_proj)[0].exists()]
                if faltan:
                    log(f'aviso: {len(faltan)} reels sin transcripción (audio {rc}, whisper {rc2}): van con sus capturas')
        for e in elegidos:
            t, caps = ficheros_de(e['postId'], dir_proj)
            e['transcripcion'] = str(t) if t.exists() else ''
            e['capturas'] = caps
        if not dry_run:
            (dir_dia / 'seleccion.json').write_text(json.dumps(elegidos, ensure_ascii=False, indent=1), encoding='utf-8')

        # 3 y 4. fichas, sin repetidos
        fichas = analizar(cuenta, elegidos, dir_dia, proyecto_ig, dry_run)
        if dry_run:
            log(f'(dry-run) analizaría: {", ".join(e["postId"] for e in elegidos)}')
            return {**estado, 'ok': True, 'dry_run': True, 'elegidos': [e['postId'] for e in elegidos]}
        salida = dir_dia / 'fichas.json'
        salida.write_text(json.dumps({'cuenta': cuenta.nombre, 'fecha': hoy, 'proyecto_ig': proyecto_ig,
                                      'generado': datetime.now().isoformat(timespec='seconds'), 'n': len(fichas),
                                      'aptas': sum(1 for f in fichas if f['apta']), 'fichas': fichas},
                                     ensure_ascii=False, indent=1), encoding='utf-8')
        aptas = sum(1 for f in fichas if f['apta'])
        log(f'{len(fichas)} fichas, {aptas} aptas → {salida}')
        estado.update({'ok': True, 'fichas': str(salida), 'n': len(fichas), 'aptas': aptas,
                       'mensaje_correo': f'Radar de {cuenta.marca}: {len(fichas)} reels analizados, {aptas} aptos para guion.'})
    except Parada as p:
        estado.update({'ok': p.motivo == 'ok', 'codigo': CODIGO.get(p.motivo, 1), 'motivo': p.motivo,
                       'mensaje_correo': p.mensaje, **p.extra})
        log(f'PARADA ({p.motivo}, código {estado["codigo"]}): {p.mensaje}')
    if not dry_run and dir_dia.exists():
        (dir_dia / 'estado.json').write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding='utf-8')
    return estado


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos_cuenta(ap)
    ap.add_argument('--solo-preflight', action='store_true', help='solo comprueba Chrome y la sesión de Instagram')
    ap.add_argument('--forzar-cuentas', action='store_true', help='rehace la lista de cuentas aunque sea nueva')
    ap.add_argument('--desde-proyecto', help='usa los reels ya bajados de un proyecto de ig-research (sin scrape)')
    ap.add_argument('--postid', action='append', default=[], help='con --desde-proyecto: solo estos reels')
    ap.add_argument('--n', type=int, help='cuántos reels analizar (por defecto radar.reels_por_tanda)')
    ap.add_argument('--importar-cuentas', metavar='JSON', help='siembra la lista de cuentas con un ranking ya hecho y sale')
    a = ap.parse_args()
    cuenta = cargar_cuenta(a.cuenta, a.yaml)
    if a.importar_cuentas:
        if a.dry_run:
            log(f'(dry-run) importaría {a.importar_cuentas} a {cuenta.datos / "radar" / "cuentas.json"}')
        else:
            importar_cuentas(cuenta, a.importar_cuentas)
        sys.exit(0)
    if a.solo_preflight:
        ok, motivo, mensaje, info = preflight(cuenta.marca)
        print(json.dumps({'ok': ok, 'codigo': CODIGO.get(motivo, 1), 'motivo': motivo, 'mensaje_correo': mensaje,
                          'preflight': info}, ensure_ascii=False, indent=1))
        sys.exit(CODIGO.get(motivo, 1))
    estado = ejecutar_radar(cuenta, a.dry_run, a.forzar_cuentas, a.desde_proyecto, a.postid or None, a.n)
    print(json.dumps(estado, ensure_ascii=False))
    sys.exit(estado['codigo'])


if __name__ == '__main__':
    main()
