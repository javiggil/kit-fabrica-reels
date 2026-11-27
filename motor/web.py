#!/usr/bin/env python3
"""La fábrica habla con el embudo de la cuenta (embudo.web_base de cuenta.yaml). El contrato (ESPEC.md):

    POST {web_base}/api/recursos       Bearer RECURSOS_SECRET  {key, palabra, codigo, titulo, cuerpo_md, video, activo, textos}
        → upsert por key; si la key ya existía con otro código, la web conserva el viejo y lo devuelve.
        → 200 {ok, key, codigo, url[, aviso]}
        textos: las respuestas del bot de ese vídeo ({publica, pedir_email, entrega, entrega_conocido}, del manifiesto;
        motor/textos_video.py) o null (usa las de la cuenta). Sin la clave, la web deja las que tuviera.
    POST {web_base}/api/publicaciones  Bearer FABRICA_SECRET   {zernio_post_id, video, palabra, recurso_key, programado_para}
        → upsert por zernio_post_id → 200 {ok}
    GET  {web_base}{embudo.recuento}?desde=<ISO con zona>&hasta=<ISO>   Bearer FABRICA_SECRET   (si la cuenta lo pone)
        → 200 {ok, desde, hasta, total, personas_nuevas, bajas, recursos: [{key, palabra, titulo, nuevos}]}
        leads nuevos por recurso en el rango (solo números, nunca emails; embudo/modulo/rutas.ts → recuentoLeads)

Los secretos salen del env de la cuenta y nunca se imprimen. Con --dry-run no se llama a nada: se imprime el payload
(con el secreto tapado).

Uso:
    python3 -m motor.web --cuenta ejemplo recurso --manifiesto <manifiesto.json> [--dry-run]
    python3 -m motor.web --cuenta ejemplo publicacion --post-id X --video 01-sueldo --palabra SUELDO --recurso-key vid01 \\
        --programado-para 2026-11-06T20:00:00+01:00 [--dry-run]
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402

INTENTOS = 3
_SIN = object()          # textos sin mandar: la web deja los que tuviera


def C():
    return _cuenta.actual()


def leer_env():
    """El env de la cuenta actual (con el entorno por encima). Nunca se imprime."""
    return dict(C().env)


def base_web(env=None):  # noqa: ARG001 · la firma vieja aceptaba el env; la base sale ahora de cuenta.yaml
    return C().web_base


def url_guia(codigo):
    return C().url_guia(codigo)


def _post(url, secreto, cuerpo):
    """POST JSON con Bearer y reintentos con espera creciente en errores de red y 5xx. Devuelve el JSON."""
    datos = json.dumps(cuerpo, ensure_ascii=False).encode()
    ultimo = None
    for intento in range(1, INTENTOS + 1):
        req = urllib.request.Request(url, data=datos, method='POST', headers={
            'Authorization': f'Bearer {secreto}', 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode() or '{}')
        except urllib.error.HTTPError as e:
            texto = e.read().decode(errors='replace')[:300]
            ultimo = f'{e.code} en {url}: {texto}'
            if e.code < 500 and e.code != 429:
                raise RuntimeError(ultimo)
        except (urllib.error.URLError, TimeoutError) as e:
            ultimo = f'red en {url}: {e}'
        if intento < INTENTOS:
            time.sleep(5 * intento)
    raise RuntimeError(ultimo)


def _get(url, secreto):
    req = urllib.request.Request(url, method='GET', headers={'Authorization': f'Bearer {secreto}'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or '{}')


def _mostrar(titulo, url, secreto_nombre, cuerpo):
    vista = dict(cuerpo)
    if isinstance(vista.get('cuerpo_md'), str) and len(vista['cuerpo_md']) > 400:
        vista['cuerpo_md'] = vista['cuerpo_md'][:400] + f'… ({len(cuerpo["cuerpo_md"])} caracteres en total)'
    print(json.dumps({'dry_run': titulo, 'POST': url, 'Authorization': f'Bearer <{secreto_nombre}>',
                      'body': vista}, ensure_ascii=False, indent=2))


# ── Recursos (el magnet en la base de datos del embudo) ──────────────────────────────────────────────

def escalar_yaml(valor):
    """Un valor de una línea del frontmatter como lo lee YAML: entre comillas dobles se deshacen los escapes
    (\\" \\\\ \\n \\uXXXX); entre simples se quitan las comillas y '' pasa a '; sin comillas se quita el comentario
    « #…» del final. Así el title que va a la web (y al DM y a la guía) no lleva barras ni comillas sobrantes."""
    v = valor.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        try:
            return json.loads(v)              # el escalar de comillas dobles de YAML es, en lo que usamos, JSON
        except json.JSONDecodeError:
            return re.sub(r'\\(.)', r'\1', v[1:-1])
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return re.sub(r'\s+#.*$', '', v)


def leer_magnet(ruta):
    """magnet.md → (frontmatter, cuerpo sin frontmatter)."""
    texto = Path(ruta).read_text(encoding='utf-8')
    m = re.match(r'^---\n(.*?)\n---\n?(.*)$', texto, re.S)
    if not m:
        raise ValueError(f'{ruta} no tiene frontmatter')
    fm = {}
    for linea in m.group(1).splitlines():
        k = re.match(r'^([a-z_]+):\s*(.*)$', linea, re.I)
        if k:
            fm[k.group(1)] = escalar_yaml(k.group(2))
    return fm, m.group(2).strip() + '\n'


def payload_recurso(magnet, activo=True):
    fm, cuerpo = leer_magnet(magnet)
    return {'key': fm['key'], 'palabra': fm['palabra'], 'codigo': fm['codigo'], 'titulo': fm['title'],
            'cuerpo_md': cuerpo, 'video': fm['video'], 'activo': bool(activo)}


def publicar_recurso(key, palabra, codigo, titulo, cuerpo_md, video, activo=True, dry_run=False, env=None, textos=_SIN):
    """Upsert del magnet en la web. Devuelve {ok, key, codigo, url[, aviso]}; el código que manda es el que devuelva
    la web (si la key ya existía con otro, se conserva el viejo). `textos`: los del vídeo (dict) o None (los de la
    cuenta); sin pasarlo, no se mandan y la web deja los que tuviera."""
    env = env or leer_env()
    url = f'{base_web()}/api/recursos'
    cuerpo = {'key': key, 'palabra': palabra, 'codigo': codigo, 'titulo': titulo, 'cuerpo_md': cuerpo_md,
              'video': video, 'activo': activo}
    if textos is not _SIN:
        cuerpo['textos'] = textos
    if not re.fullmatch(r'[0-9a-f]{12}', codigo or ''):
        raise ValueError('el código tiene que ser de 12 hex')
    if dry_run:
        _mostrar('publicar_recurso', url, 'RECURSOS_SECRET', cuerpo)
        return {'ok': True, 'dry_run': True, 'key': key, 'codigo': codigo, 'url': url_guia(codigo)}
    if not env.get('RECURSOS_SECRET'):
        raise RuntimeError(f'Falta RECURSOS_SECRET en el env de la cuenta {C().nombre}')
    r = _post(url, env['RECURSOS_SECRET'], cuerpo)
    if not r.get('ok'):
        raise RuntimeError(f'la web no ha dado ok: {json.dumps(r)[:300]}')
    if r.get('aviso'):
        print(f'aviso de la web ({key}): {r["aviso"]}', file=sys.stderr)
    return r


def registrar_publicacion(zernio_post_id, video, palabra, recurso_key, programado_para, dry_run=False, env=None):
    """Apunta en la web el post programado en Zernio, para que el bot sepa qué magnet entregar en cada Reel.
    `programado_para` va en ISO con zona (2026-11-06T20:00:00+01:00)."""
    env = env or leer_env()
    url = f'{base_web()}/api/publicaciones'
    if not re.search(r'(Z|[+-]\d{2}:\d{2})$', programado_para or ''):
        raise ValueError('programado_para tiene que llevar la zona (…+01:00)')
    cuerpo = {'zernio_post_id': zernio_post_id, 'video': video, 'palabra': palabra, 'recurso_key': recurso_key,
              'programado_para': programado_para}
    if dry_run:
        _mostrar('registrar_publicacion', url, 'FABRICA_SECRET', cuerpo)
        return {'ok': True, 'dry_run': True}
    if not env.get('FABRICA_SECRET'):
        raise RuntimeError(f'Falta FABRICA_SECRET en el env de la cuenta {C().nombre}')
    r = _post(url, env['FABRICA_SECRET'], cuerpo)
    if not r.get('ok'):
        raise RuntimeError(f'la web no ha dado ok: {json.dumps(r)[:300]}')
    return r


def publicar_desde_manifiesto(manifiesto, magnet=None, dry_run=False):
    """El magnet del manifiesto a la web y, si la web devuelve otro código (key que ya existía), el manifiesto
    se queda con el de la web, que es el que vale."""
    m = json.loads(Path(manifiesto).read_text(encoding='utf-8'))
    magnet = magnet or (m.get('contenido') or {}).get('magnet')
    if not magnet:
        raise RuntimeError(f'{manifiesto} no tiene magnet (¿pasó por contenido.py?)')
    p = payload_recurso(magnet)
    if m.get('recurso_key') and p['key'] != m['recurso_key']:
        raise RuntimeError(f'el magnet es {p["key"]} y el manifiesto {m["recurso_key"]}')
    # las respuestas del bot de este vídeo (embudo.textos_por_video); sin ellas, null: las de la cuenta
    textos = m.get('textos') if C().textos_por_video else None
    r = publicar_recurso(**p, dry_run=dry_run, textos=textos or None)
    if not dry_run:
        if r.get('codigo') and r['codigo'] != m.get('codigo'):
            print(f'aviso: la web ya tenía {p["key"]} con otro código; me quedo con el de la web', file=sys.stderr)
        # republicar (p. ej. rutina --textos) no devuelve atrás a uno ya programado o publicado
        estado = m.get('estado') if m.get('estado') in ('programado', 'publicado') else 'recurso_publicado'
        m.update(codigo=r.get('codigo', m.get('codigo')), url=r.get('url'), estado=estado)
        tmp = Path(str(manifiesto) + '.tmp')
        tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        tmp.replace(manifiesto)
    return r


# ── Recuento de leads (opcional) ─────────────────────────────────────────────────────────────────────

def recuento_leads(desde, hasta=None, dry_run=False, env=None):
    """Los leads nuevos de [desde, hasta) si la cuenta declara embudo.recuento (el módulo embudo/ lo expone en
    GET /api/leads/recuento con Bearer FABRICA_SECRET). `desde` y `hasta` son datetime con zona (o AAAA-MM-DD, que la web
    lee como medianoche UTC); sin `hasta`, ahora. Devuelve None si la cuenta no lo declara o la web aún no tiene la ruta
    (404), y si no:
        {'recursos': {key: nuevos}, 'detalle': [{key, palabra, titulo, nuevos}], 'total': n, 'personas_nuevas': n,
         'bajas': n, 'desde': iso, 'hasta': iso}
    Solo números: la web nunca devuelve emails a la fábrica, y aquí no se guardan."""
    ruta = C().recuento_leads
    if not ruta:
        return None
    q = {'desde': desde.isoformat() if hasattr(desde, 'isoformat') else str(desde)}
    if hasta is not None:
        q['hasta'] = hasta.isoformat() if hasattr(hasta, 'isoformat') else str(hasta)
    url = f'{base_web()}/{str(ruta).lstrip("/")}?' + urllib.parse.urlencode(q)
    if dry_run:
        print(json.dumps({'dry_run': 'recuento de leads', 'GET': url, 'Authorization': 'Bearer <FABRICA_SECRET>'},
                         ensure_ascii=False, indent=2))
        return None
    env = env or leer_env()
    if not env.get('FABRICA_SECRET'):
        raise RuntimeError('Falta FABRICA_SECRET para el recuento de leads')
    try:
        r = _get(url, env['FABRICA_SECRET'])
    except urllib.error.HTTPError as x:
        if x.code == 404:
            return None                   # la web aún no tiene el módulo del embudo 
        raise RuntimeError(f'GET {ruta} → HTTP {x.code}') from None
    if not isinstance(r, dict) or r.get('ok') is False:
        raise RuntimeError(f'la web no ha dado el recuento ({str(r)[:150]})')
    rec = r.get('recursos')
    # la forma del módulo embudo/ (rutas.ts → recuentoLeads): una lista [{key, palabra, titulo, nuevos}];
    # se acepta también la vieja {key: n}
    if isinstance(rec, list):
        detalle = [{'key': str(x.get('key')), 'palabra': x.get('palabra'), 'titulo': x.get('titulo'),
                    'nuevos': int(x.get('nuevos') or 0)} for x in rec if isinstance(x, dict) and x.get('key')]
    elif isinstance(rec, dict):
        detalle = [{'key': str(k), 'palabra': None, 'titulo': None, 'nuevos': int(v)} for k, v in rec.items()
                   if isinstance(v, (int, float))]
    else:
        raise RuntimeError('la web no ha devuelto «recursos»')
    return {'recursos': {d['key']: d['nuevos'] for d in detalle}, 'detalle': detalle,
            'total': int(r.get('total') or sum(d['nuevos'] for d in detalle)),
            'personas_nuevas': r.get('personas_nuevas'), 'bajas': r.get('bajas'),
            'desde': r.get('desde'), 'hasta': r.get('hasta')}


def main():
    ap = argparse.ArgumentParser(description='La fábrica → el embudo de la cuenta')
    _cuenta.añadir_argumento(ap)
    sub = ap.add_subparsers(dest='orden', required=True)
    a1 = sub.add_parser('recurso', help='POST /api/recursos con un magnet.md')
    a1.add_argument('--magnet')
    a1.add_argument('--manifiesto')
    a1.add_argument('--inactivo', action='store_true')
    a1.add_argument('--dry-run', action='store_true')
    a2 = sub.add_parser('publicacion', help='POST /api/publicaciones')
    for k in ('--post-id', '--video', '--palabra', '--recurso-key', '--programado-para'):
        a2.add_argument(k, required=True)
    a2.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    _cuenta.cargar_o_salir(a.cuenta)
    try:
        if a.orden == 'recurso':
            if a.manifiesto:
                r = publicar_desde_manifiesto(a.manifiesto, a.magnet, dry_run=a.dry_run)
            elif a.magnet:
                r = publicar_recurso(**payload_recurso(a.magnet, activo=not a.inactivo), dry_run=a.dry_run)
            else:
                sys.exit('Hace falta --magnet o --manifiesto')
        else:
            r = registrar_publicacion(a.post_id, a.video, a.palabra, a.recurso_key, a.programado_para, dry_run=a.dry_run)
    except Exception as e:  # noqa: BLE001 · el error a la rutina, sin secretos
        sys.exit(f'web.py: {e}')
    if not a.dry_run:
        print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
