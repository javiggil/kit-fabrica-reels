#!/usr/bin/env python3
"""Zernio publica los Reels de la cuenta en su Instagram .

- subir(path): POST /media/presign → PUT del fichero al uploadUrl → publicUrl. Se sube JUSTO antes de crear
  el post: el uploadUrl caduca en 1 h y el fichero vive 7 días en temporal hasta que un post lo copia a
  almacenamiento permanente.
- programar(video, cuando, caption, portada): POST /posts con scheduledFor + timezone de la cuenta (así el
  cambio de hora no afecta), la portada en platformSpecificData.instagramThumbnail (sin portada, thumbOffset)
  y un Idempotency-Key estable por vídeo y hora. La Idempotency-Key de Zernio solo dura 24 h, así que se
  deduplica POR VÍDEO: antes de crear se mira el manifiesto y después GET /posts de la cuenta buscando un post
  con ESTE caption (su huella), a cualquier hora. Nunca se toma por suyo el post de otro vídeo a esa hora.
  Antes del POST se apunta zernio.pendiente en el manifiesto; si el POST se queda sin respuesta clara, lanza
  PostIncierto y resolver_pendiente(manifiesto) lo busca en la próxima corrida (adopta, reintenta en su misma
  franja o, si su hora ya pasó y no existe, lo libera). El caption se valida también con validate_post_length
  de Zernio (solo lectura) y el resultado queda en el manifiesto.
- La etiqueta de IA de Instagram NO la expone Zernio (platformSpecificData solo tiene madeWithAi para X, 4-nov):
  el correo de la tanda pide ponerla a mano en cada Reel programado (publicacion.etiqueta_ia: manual).
- cuenta(): comprueba que zernio.account_id de cuenta.yaml es una cuenta de Instagram de esta API key.
- revisar(post_id): GET /posts/{id}; si falló, lo dice (los reintentos los hace el webhook de la web).
- publicados(dia): los posts de la cuenta publicados ese día (solo lectura; el correo diario).
- del_dia(dia), post(post_id), medios(post): lo programado para un día con su vídeo y su portada en Zernio (solo
  lectura; el aviso del día, motor/avisos.py).
- actualizar_post(post_id, content, cuando, portada_url) (PUT /posts/{id}) y borrar(post_id) (DELETE /posts/{id}): lo
  que aplica el veto por correo antes de la hora. Solo valen con posts scheduled, failed o draft (no publicados).
- Los captions van SIN hashtags (decisión 4-nov-2026): validar_caption avisa si alguno los lleva, no los cuenta.

Con --dry-run no se llama a la API: se imprime el JSON que se mandaría. El account_id y el profile_id salen de
cuenta.yaml; la API key, del env de la cuenta (ZERNIO_API_KEY), y nunca se imprime.

Uso:
    python3 -m motor.zernio --cuenta ejemplo cuenta [--dry-run]
    python3 -m motor.zernio --cuenta ejemplo subir <fichero> [--dry-run]
    python3 -m motor.zernio --cuenta ejemplo programar --manifiesto <NN-slug>.json --cuando "2026-11-06 20:00" \\
        [--caption caption.txt] [--portada portada.jpg] [--registrar] [--dry-run]
    python3 -m motor.zernio --cuenta ejemplo revisar <post_id>
    python3 -m motor.zernio --cuenta ejemplo publicados [--dia 2026-11-06]
    python3 -m motor.zernio --cuenta ejemplo huecos --desde 2026-11-06 --n 7      # las franjas (sin llamar a nada)
    python3 -m motor.zernio --cuenta ejemplo dia [--dia 2026-11-06]                # lo programado ese día (solo lectura)
"""
import argparse
import hashlib
import json
import mimetypes
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402
from motor import web  # noqa: E402

API_DEFECTO = 'https://zernio.com/api/v1'
INTENTOS = 3
MAX_CAPTION = 2200          # Instagram
HASHTAG = re.compile(r'(?:^|\s)#\w+')   # los captions van sin hashtags (decisión 4-nov-2026)
THUMB_OFFSET_MS = 1500      # respaldo si no hay portada: el fotograma de 1,5 s


def C():
    return _cuenta.actual()


def zona():
    """La zona horaria de la cuenta (publicacion.zona): las horas de las franjas son de esa zona."""
    return C().zona


def tz():
    return ZoneInfo(zona())


class ErrorZernio(RuntimeError):
    def __init__(self, status, path, texto):
        super().__init__(f'Zernio {status} en {path}: {texto[:300]}')
        self.status = status


class PostIncierto(RuntimeError):
    """El POST /posts salió pero no hubo respuesta clara (red, timeout, 5xx): el post puede existir ya en Zernio.
    El manifiesto se queda con zernio.pendiente (clave y hora) y esa franja no se le da a otro vídeo."""


def _api(env):
    return (env.get('ZERNIO_API_URL') or API_DEFECTO).rstrip('/')


def zernio(metodo, path, cuerpo=None, env=None, cabeceras=None):
    """Llamada a la API con Bearer y reintentos en red, 429 y 5xx. Devuelve el JSON."""
    env = env or web.leer_env()
    clave = env.get('ZERNIO_API_KEY')
    if not clave:
        raise RuntimeError(f'Falta ZERNIO_API_KEY en el env de la cuenta {C().nombre}')
    datos = None if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode()
    ultimo = None
    for intento in range(1, INTENTOS + 1):
        req = urllib.request.Request(f'{_api(env)}{path}', data=datos, method=metodo, headers={
            'Authorization': f'Bearer {clave}', **({'Content-Type': 'application/json'} if datos else {}),
            **(cabeceras or {})})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode() or '{}')
        except urllib.error.HTTPError as e:
            ultimo = ErrorZernio(e.code, path, e.read().decode(errors='replace'))
            if e.code < 500 and e.code != 429:
                raise ultimo
            espera = int(e.headers.get('Retry-After') or 0) or 10 * intento
        except (urllib.error.URLError, TimeoutError) as e:
            ultimo = RuntimeError(f'Zernio: red en {path}: {e}')
            espera = 10 * intento
        if intento < INTENTOS:
            time.sleep(min(espera, 120))
    raise ultimo


def _imprimir(titulo, metodo, path, cuerpo=None, cabeceras=None, env=None):
    print(json.dumps({'dry_run': titulo, 'peticion': f'{metodo} {_api(env or {})}{path}',
                      'cabeceras': {'Authorization': 'Bearer <ZERNIO_API_KEY>', **(cabeceras or {})},
                      'body': cuerpo}, ensure_ascii=False, indent=2))


# ── Cuenta ───────────────────────────────────────────────────────────────────────────────────────────

_COMPROBADA = {}


def cuenta(dry_run=False, env=None):
    """accountId y profileId de cuenta.yaml (zernio.account_id / profile_id). La primera vez comprueba con GET
    /accounts que es una cuenta de Instagram de esta API key (nunca se adivina entre varias)."""
    c = C()
    env = env or web.leer_env()
    if dry_run:
        _imprimir('cuenta', 'GET', f'/accounts?profileId={c.zernio_profile_id}' if c.zernio_profile_id else '/accounts', env=env)
        return {'accountId': c.zernio_account_id, 'profileId': c.zernio_profile_id or None, 'dry_run': True}
    if c.zernio_account_id in _COMPROBADA:
        return _COMPROBADA[c.zernio_account_id]
    q = f'?profileId={urllib.parse.quote(c.zernio_profile_id)}' if c.zernio_profile_id else ''
    r = zernio('GET', f'/accounts{q}', env=env)
    cuentas = [a for a in r.get('accounts', []) if a.get('platform') == 'instagram' and a.get('_id') == c.zernio_account_id]
    if not cuentas:
        raise RuntimeError(f'zernio.account_id de cuentas/{c.nombre}/cuenta.yaml no es ninguna cuenta de Instagram de '
                           'esta API key' + (' en ese profile_id' if c.zernio_profile_id else ''))
    a = cuentas[0]
    perfil = a.get('profileId')
    if isinstance(perfil, dict):
        perfil = perfil.get('_id')
    _COMPROBADA[c.zernio_account_id] = {'accountId': a.get('_id'), 'profileId': perfil or c.zernio_profile_id,
                                        'username': a.get('username'), 'activa': a.get('isActive', True)}
    return _COMPROBADA[c.zernio_account_id]


# ── Medios ───────────────────────────────────────────────────────────────────────────────────────────

def subir(path, dry_run=False, env=None):
    """Sube un fichero (mp4 o jpg) y devuelve su publicUrl."""
    path = Path(path)
    tipo = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    cuerpo = {'filename': path.name, 'contentType': tipo}
    if dry_run:
        _imprimir(f'subir {path.name} ({path.stat().st_size // 1024} KB)' if path.exists() else f'subir {path.name} (NO EXISTE)',
                  'POST', '/media/presign', cuerpo, env=env)
        return f'<publicUrl de {path.name}>'
    if not path.exists():
        raise FileNotFoundError(path)
    p = zernio('POST', '/media/presign', cuerpo, env=env)
    subida, publica = p.get('uploadUrl'), p.get('publicUrl')
    if not subida or not publica:
        raise RuntimeError(f'Zernio no ha devuelto uploadUrl/publicUrl: {json.dumps(p)[:200]}')
    # el PUT va al almacenamiento, sin Authorization
    for intento in range(1, INTENTOS + 1):
        try:
            with open(path, 'rb') as f:
                req = urllib.request.Request(subida, data=f.read(), method='PUT', headers={'Content-Type': tipo})
                with urllib.request.urlopen(req, timeout=600):
                    pass
            return publica
        except (urllib.error.URLError, TimeoutError) as e:
            if intento == INTENTOS:
                raise RuntimeError(f'no he podido subir {path.name}: {e}')
            time.sleep(15 * intento)


# ── Programar ────────────────────────────────────────────────────────────────────────────────────────

def a_local(cuando):
    """'2026-11-06 20:00', '2026-11-06T20:00' (hora de la zona de la cuenta) o ISO con zona → datetime con la zona
    de la cuenta."""
    if isinstance(cuando, datetime):
        d = cuando
    else:
        d = datetime.fromisoformat(str(cuando).strip().replace(' ', 'T'))
    return d.replace(tzinfo=tz()) if d.tzinfo is None else d.astimezone(tz())


a_madrid = a_local      # alias antiguo


def validar_caption(caption):
    if not caption or not caption.strip():
        raise ValueError('caption vacío')
    if len(caption) > MAX_CAPTION:
        raise ValueError(f'caption de {len(caption)} caracteres (máximo {MAX_CAPTION})')
    if hashtags(caption):
        # no bloquea (puede venir de antes del 4-nov o del dueño): el aviso del día lo dice para que lo quite
        print(f'aviso: el caption lleva {len(hashtags(caption))} hashtags y los captions van sin hashtags', file=sys.stderr)
    # el COMENTA va en la primera línea; un vídeo sin magnet (la presentación) no lo lleva
    if re.search(r'\bComenta\b', caption) and not caption.startswith('Comenta '):
        print('aviso: el caption tiene «Comenta» pero no en la primera línea', file=sys.stderr)


def hashtags(caption):
    return HASHTAG.findall(caption or '')


VALIDAR_LONGITUD = '/tools/validate/post-length'


def validar_en_zernio(caption, env=None):
    """La longitud del caption como la cuenta Zernio (validate_post_length, solo lectura: no crea nada). Si Zernio
    dice que no cabe en Instagram, ValueError y no se programa. Si la llamada falla (red, endpoint), no bloquea: la
    validación local ya ha pasado y el resultado lleva el error para el manifiesto."""
    try:
        r = zernio('POST', VALIDAR_LONGITUD, {'text': caption}, env=env)
    except Exception as e:  # noqa: BLE001 · la validación de Zernio es un extra, no una puerta que se cae sola
        return {'valid': None, 'error': str(e)[:200]}
    ig = (r.get('platforms') or {}).get('instagram') or {}
    if ig.get('valid') is False:
        raise ValueError(f'Zernio dice que el caption no cabe en Instagram ({ig.get("count")} de {ig.get("limit")})')
    return {'valid': ig.get('valid'), 'count': ig.get('count'), 'limit': ig.get('limit')}


def cuerpo_post(account_id, caption, video_url, cuando, portada_url=None, thumb_offset=THUMB_OFFSET_MS):
    d = a_madrid(cuando)
    especificos = {'shareToFeed': True}
    if portada_url:
        especificos['instagramThumbnail'] = portada_url
    else:
        especificos['thumbOffset'] = int(thumb_offset)
    return {
        'content': caption,
        'mediaItems': [{'type': 'video', 'url': video_url}],
        'platforms': [{'platform': 'instagram', 'accountId': account_id, 'platformSpecificData': especificos}],
        'scheduledFor': d.strftime('%Y-%m-%dT%H:%M:00'),
        'timezone': zona(),
    }


def clave_idempotencia(video, cuando):
    """Estable por vídeo y hora; el prefijo es zernio.clave_prefijo de la cuenta ."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f'{C().clave_prefijo}:{video}:{a_madrid(cuando).isoformat()}'))


def _instante(s):
    try:
        d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def huella(texto):
    """sha256 del caption (saltos de línea normalizados y sin espacios en los bordes): la marca estable de un
    vídeo en Zernio. Cada caption es de un solo vídeo (lleva su PALABRA), así que dos posts con la misma huella
    son el mismo vídeo, estén a la hora que estén."""
    t = str(texto or '').replace('\r\n', '\n').strip()
    return hashlib.sha256(t.encode()).hexdigest()


def _cuentas_de(p):
    return {(x.get('accountId') if isinstance(x.get('accountId'), str) else (x.get('accountId') or {}).get('_id'))
            for x in p.get('platforms', [])}


# todo lo que ya es un post del vídeo: programado, publicándose, publicado, a medias o fallido (un fallido también
# cuenta: el post existe y los reintentos son cosa de la web con post.failed)
ESTADOS_DEL_VIDEO = ('scheduled', 'publishing', 'published', 'partial', 'failed')


def buscar_programado(account_id, cuando=None, caption=None, huella_caption=None, env=None, paginas=5,
                      estados=ESTADOS_DEL_VIDEO):
    """El post de ESTE vídeo en esa cuenta, si ya existe. Deduplica por vídeo, no por hora: exige que el
    content sea el mismo caption (por su huella). Con `cuando`, además, la misma hora (±2 min); sin él, a
    cualquier hora (un post que se creó aunque la respuesta no llegó). Devuelve el post o None."""
    objetivo = a_madrid(cuando).astimezone(timezone.utc) if cuando is not None else None
    buscada = huella_caption or (huella(caption) if caption is not None else None)
    if not buscada:
        raise ValueError('buscar_programado necesita el caption (o su huella): por la hora sola no se deduplica')
    for estado in estados:
        for pagina in range(1, paginas + 1):
            r = zernio('GET', f'/posts?status={estado}&platform=instagram&limit=100&page={pagina}', env=env)
            posts = r.get('posts') or r.get('data') or []
            for p in posts:
                if account_id not in _cuentas_de(p) or huella(p.get('content')) != buscada:
                    continue
                t = _instante(p.get('scheduledFor'))
                if objetivo is None or (t and abs((t - objetivo).total_seconds()) <= 120):
                    return p
            pag = r.get('pagination') or {}
            if len(posts) < 100 or (pag.get('pages') and pagina >= pag['pages']):
                break
    return None


def programados(account_id, desde, hasta, env=None, paginas=5):
    """Las horas (con la zona de la cuenta) de los posts de la cuenta entre `desde` y `hasta`, programados, publicándose
    o publicados: la rutina no pone nada en esas franjas (así respeta lo que se haya programado a mano)."""
    ini, fin = a_madrid(desde).astimezone(timezone.utc), a_madrid(hasta).astimezone(timezone.utc)
    horas = []
    for estado in ('scheduled', 'publishing', 'published'):
        for pagina in range(1, paginas + 1):
            r = zernio('GET', f'/posts?status={estado}&platform=instagram&limit=100&page={pagina}', env=env)
            posts = r.get('posts') or r.get('data') or []
            for p in posts:
                t = _instante(p.get('scheduledFor'))
                if account_id in _cuentas_de(p) and t and ini <= t <= fin:
                    horas.append(t.astimezone(tz()))
            pag = r.get('pagination') or {}
            if len(posts) < 100 or (pag.get('pages') and pagina >= pag['pages']):
                break
    return sorted(set(horas))


def _leer_manifiesto(ruta):
    return json.loads(Path(ruta).read_text()) if ruta else {}


def _guardar_manifiesto(ruta, m):
    tmp = Path(str(ruta) + '.tmp')
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(ruta)


def _apuntar_pendiente(ruta, pendiente):
    """zernio.pendiente en el manifiesto (o lo quita con None). Se escribe ANTES del POST /posts: si la respuesta no
    llega, la próxima corrida sabe que puede haber un post de este vídeo en Zernio y lo busca antes de moverlo."""
    if not ruta:
        return
    m = _leer_manifiesto(ruta)
    z = dict(m.get('zernio') or {})
    if pendiente is None:
        z.pop('pendiente', None)
    else:
        z['pendiente'] = pendiente
    if z:
        m['zernio'] = z
    else:
        m.pop('zernio', None)
    _guardar_manifiesto(ruta, m)


def _post_a_res(post, programado_para):
    post_id = post.get('_id') or post.get('id')
    t = _instante(post.get('scheduledFor'))
    suyo = t.astimezone(tz()).isoformat() if t else programado_para
    res = {'post_id': post_id, 'programado_para': suyo, 'estado': post.get('status'), 'ya_estaba': True}
    if a_madrid(suyo) != a_madrid(programado_para):
        res['otra_hora'] = True
    return res


def programar(video, cuando, caption, portada=None, manifiesto=None, dry_run=False, env=None):
    """Programa el Reel en Instagram a `cuando` (hora de la zona de la cuenta). Idempotente POR VÍDEO: antes de subir nada mira el
    manifiesto y luego Zernio, buscando un post de la cuenta con ESTE caption a cualquier hora (no cualquier post a
    esa hora, que podría ser de otro vídeo). Si lo encuentra, se queda con él y con su hora (res['otra_hora'] si no
    es `cuando`). Antes del POST deja zernio.pendiente en el manifiesto; si el POST no tiene respuesta clara, lanza
    PostIncierto y el pendiente se queda (resolver_pendiente lo busca la próxima vez). Devuelve {post_id,
    programado_para, ...} y lo apunta en el manifiesto."""
    env = env or web.leer_env()
    video = Path(video)
    try:   # el caption puede venir como texto o como ruta a caption.txt
        if caption and '\n' not in str(caption) and Path(str(caption)).is_file():
            caption = Path(caption).read_text()
    except OSError:
        pass
    validar_caption(caption)
    d = a_madrid(cuando)
    programado_para = d.isoformat()
    m = _leer_manifiesto(manifiesto)
    nombre = m.get('video') or video.stem

    hecho = m.get('zernio') or {}
    pend = hecho.get('pendiente') or {}
    if hecho.get('post_id') and hecho.get('programado_para') == programado_para:
        print(f'{nombre}: ya programado según el manifiesto ({programado_para}); no se crea otro', file=sys.stderr)
        return {**hecho, 'ya_estaba': True}
    if hecho.get('post_id') and not dry_run:
        # ya tiene un post a OTRA hora: crear otro lo publicaría dos veces. Moverlo es cosa del dueño (o de borrar el
        # post en Zernio y quitar «zernio» del manifiesto).
        raise RuntimeError(f'{nombre} ya está programado a las {hecho.get("programado_para")}: no lo programo otra vez '
                           f'a las {programado_para}')
    if pend and pend.get('programado_para') != programado_para and not dry_run:
        # el POST de otra franja pudo llegar a Zernio: no se mueve de franja hasta encontrar (o descartar) su post
        raise RuntimeError(f'{nombre} tiene un post sin confirmar para las {pend.get("programado_para")}: no lo muevo '
                           f'a las {programado_para} hasta saber si existe (lo resuelve rutina.py al programar)')
    # al reintentar la misma franja se reutiliza la clave del intento cortado (Zernio la recuerda 24 h)
    clave = pend.get('idempotency_key') or clave_idempotencia(nombre, d)

    if dry_run:
        account = C().zernio_account_id
        print(json.dumps({'dry_run': 'comprobación de duplicados (por vídeo, no por hora)',
                          'manifiesto': ('pendiente sin confirmar a esta hora: se busca su post' if pend else
                                         'sin post de este vídeo'),
                          'peticion': f'GET {_api(env)}/posts?status=<{"|".join(ESTADOS_DEL_VIDEO)}>&platform=instagram'
                                      f'&limit=100, filtrando accountId y content con huella {huella(caption)[:12]}… '
                                      '(a cualquier hora)'},
                         ensure_ascii=False, indent=2))
        _imprimir('validar longitud (solo lectura)', 'POST', VALIDAR_LONGITUD, {'text': f'<caption de {len(caption)} caracteres>'},
                  env=env)
        url_video = subir(video, dry_run=True, env=env)
        url_portada = subir(portada, dry_run=True, env=env) if portada else None
        cuerpo = cuerpo_post(account or '<zernio.account_id sin poner>', caption, url_video, d, url_portada)
        print(f'# antes del POST: zernio.pendiente = {{idempotency_key, programado_para: {programado_para}}} en el manifiesto',
              flush=True)
        _imprimir(f'programar {nombre}', 'POST', '/posts', cuerpo, {'Idempotency-Key': clave}, env=env)
        return {'post_id': '<post_id de Zernio>', 'programado_para': programado_para, 'dry_run': True}

    c = cuenta(env=env)
    previo = buscar_programado(c['accountId'], caption=caption, env=env)
    longitud = None
    if previo:
        res = _post_a_res(previo, programado_para)
        print(f'{nombre}: la cuenta ya tiene el post de este vídeo ({res["post_id"]}, {res["programado_para"]}); '
              'no se crea otro', file=sys.stderr)
    else:
        longitud = validar_en_zernio(caption, env=env)                      # solo lectura; si no cabe, ValueError
        url_video = subir(video, env=env)                                   # justo antes de crear
        url_portada = subir(portada, env=env) if portada else None
        cuerpo = cuerpo_post(c['accountId'], caption, url_video, d, url_portada)
        _apuntar_pendiente(manifiesto, {'idempotency_key': clave, 'programado_para': programado_para,
                                        'huella': huella(caption), 'desde': datetime.now(tz()).isoformat(timespec='seconds')})
        try:
            r = zernio('POST', '/posts', cuerpo, env=env, cabeceras={'Idempotency-Key': clave})
            post = r.get('post') or {}
        except ErrorZernio as e:
            if e.status == 409:                                              # 409 = mismo contenido, ya creado
                post = buscar_programado(c['accountId'], caption=caption, env=env) or {}
            elif 400 <= e.status < 500 and e.status not in (408, 429):
                _apuntar_pendiente(manifiesto, None)                         # rechazado: no hay post
                raise
            else:
                raise PostIncierto(f'{nombre}: {e} · puede que el post exista; queda pendiente de confirmar') from e
        except RuntimeError as e:                                            # red o timeout tras los reintentos
            raise PostIncierto(f'{nombre}: {e} · puede que el post exista; queda pendiente de confirmar') from e
        post_id = post.get('_id') or post.get('id')
        if not post_id:
            raise PostIncierto(f'Zernio no ha devuelto el post de {nombre}; queda pendiente de confirmar')
        res = {'post_id': post_id, 'programado_para': programado_para, 'estado': post.get('status', 'scheduled'),
               'portada': 'instagramThumbnail' if url_portada else f'thumbOffset {THUMB_OFFSET_MS} ms'}
    if manifiesto:
        m = _leer_manifiesto(manifiesto)
        z = {**res, 'idempotency_key': clave, 'intentos': (m.get('zernio') or {}).get('intentos', 0)}
        if longitud is not None:
            z['longitud'] = longitud
        z.pop('ya_estaba', None)
        z.pop('otra_hora', None)
        m['zernio'] = z
        m['estado'] = 'programado'
        _guardar_manifiesto(manifiesto, m)
    return res


def resolver_pendiente(manifiesto, dry_run=False, env=None, ahora=None, margen_min=10):
    """Un vídeo con zernio.pendiente (POST sin respuesta clara). Busca su post por el caption, a cualquier hora:
      {'accion': 'adoptado', post_id, programado_para}  estaba en Zernio: queda en el manifiesto como programado
      {'accion': 'reintentar', 'cuando'}                no está y su hora aún no ha llegado: se reintenta EN ESA franja
      {'accion': 'esperar', 'cuando'}                   no está y su hora está a punto: se mira en la próxima corrida
      {'accion': 'liberado'}                            no está y su hora ya pasó: nunca se creó; vuelve a la cola
      {'accion': 'nada'}                                no tiene pendiente"""
    m = _leer_manifiesto(manifiesto)
    z = m.get('zernio') or {}
    pend = z.get('pendiente')
    if not pend or z.get('post_id'):
        return {'accion': 'nada'}
    cuando = a_madrid(pend['programado_para'])
    if dry_run:
        print(f'# {m.get("video")}: post sin confirmar para {cuando.isoformat()}: GET /posts buscando su caption '
              '(cualquier hora) → adoptar, reintentar en esa franja o liberar si ya pasó', flush=True)
        return {'accion': 'dry', 'cuando': cuando}
    env = env or web.leer_env()
    c = cuenta(env=env)
    post = buscar_programado(c['accountId'], huella_caption=pend.get('huella'), env=env) if pend.get('huella') else None
    if post is None and not pend.get('huella'):
        cap = (m.get('contenido') or {}).get('caption') or m.get('caption')
        texto = Path(cap).read_text() if cap and Path(str(cap)).is_file() else cap
        post = buscar_programado(c['accountId'], caption=texto, env=env) if texto else None
    if post:
        res = _post_a_res(post, pend['programado_para'])
        m = _leer_manifiesto(manifiesto)
        m['zernio'] = {k: v for k, v in res.items() if k not in ('ya_estaba', 'otra_hora')} | {
            'idempotency_key': pend.get('idempotency_key'), 'intentos': z.get('intentos', 0), 'recuperado': True}
        m['estado'] = 'programado'
        _guardar_manifiesto(manifiesto, m)
        return {'accion': 'adoptado', **res}
    ahora = ahora or datetime.now(tz())
    if cuando > ahora + timedelta(minutes=margen_min):
        return {'accion': 'reintentar', 'cuando': cuando}
    if cuando > ahora - timedelta(minutes=margen_min):
        return {'accion': 'esperar', 'cuando': cuando}
    _apuntar_pendiente(manifiesto, None)
    return {'accion': 'liberado', 'cuando': cuando}


def revisar(post_id, env=None):
    """Cómo va un post: {estado, instagram, url, error}. No reintenta: eso lo hace la web con post.failed."""
    r = zernio('GET', f'/posts/{urllib.parse.quote(post_id)}', env=env)
    post = r.get('post') or r
    ig = next((p for p in post.get('platforms', []) if p.get('platform') == 'instagram'), {})
    return {'post_id': post_id, 'estado': post.get('status'), 'instagram': ig.get('status'),
            'url': ig.get('platformPostUrl'), 'error': ig.get('errorMessage'),
            'categoria': ig.get('errorCategory'), 'programado_para': post.get('scheduledFor')}


def publicados(dia=None, env=None, paginas=5):
    """Los posts de Instagram de la cuenta publicados el `dia` (fecha en la zona de la cuenta; hoy por defecto), solo
    lectura: [{post_id, content, url, publicado}] por hora. `url` es el enlace al Reel (platformPostUrl)."""
    c = C()
    dia = date.fromisoformat(str(dia)) if dia else datetime.now(tz()).date()
    out = []
    for pagina in range(1, paginas + 1):
        r = zernio('GET', f'/posts?status=published&platform=instagram&limit=100&page={pagina}', env=env)
        posts = r.get('posts') or r.get('data') or []
        for p in posts:
            if c.zernio_account_id not in _cuentas_de(p):
                continue
            ig = next((x for x in p.get('platforms', []) if x.get('platform') == 'instagram'), {})
            t = _instante(ig.get('publishedAt') or p.get('publishedAt') or p.get('scheduledFor'))
            if not t or t.astimezone(tz()).date() != dia:
                continue
            out.append({'post_id': p.get('_id') or p.get('id'), 'content': p.get('content') or '',
                        'url': ig.get('platformPostUrl'), 'publicado': t.astimezone(tz())})
        pag = r.get('pagination') or {}
        if len(posts) < 100 or (pag.get('pages') and pagina >= pag['pages']):
            break
    return sorted(out, key=lambda x: x['publicado'])


# ── El día (aviso del día y veto por correo) ────────────────────────────────────────────────────────────

ESTADOS_PENDIENTES = ('scheduled', 'publishing', 'failed')


def post(post_id, env=None):
    """El post entero (GET /posts/{id}), o None si ya no existe (404)."""
    try:
        r = zernio('GET', f'/posts/{urllib.parse.quote(post_id)}', env=env)
    except ErrorZernio as e:
        if e.status == 404:
            return None
        raise
    return r.get('post') or r


def medios(p):
    """(url del vídeo, url de la portada) de un post de Zernio: mediaItems[0].url y la instagramThumbnail."""
    video = next((x.get('url') for x in (p or {}).get('mediaItems') or [] if x.get('url')), None)
    ig = next((x for x in (p or {}).get('platforms') or [] if x.get('platform') == 'instagram'), {})
    portada = ((ig.get('platformSpecificData') or {}).get('instagramThumbnail')
               or ((p or {}).get('platformSpecificData') or {}).get('instagramThumbnail'))
    return video, portada


def cuando_de(p):
    """La hora del post en la zona de la cuenta (la de Instagram si la tiene propia)."""
    ig = next((x for x in (p or {}).get('platforms') or [] if x.get('platform') == 'instagram'), {})
    t = _instante(ig.get('scheduledFor') or (p or {}).get('scheduledFor'))
    return t.astimezone(tz()) if t else None


def del_dia(dia=None, env=None, paginas=5, estados=ESTADOS_PENDIENTES):
    """Los posts de Instagram de la cuenta programados para `dia` (zona de la cuenta; hoy por defecto) que aún no han
    salido, por hora. Solo lectura: GET /posts y luego GET /posts/{id} de cada uno (con sus medios)."""
    c = C()
    dia = date.fromisoformat(str(dia)) if dia else datetime.now(tz()).date()
    vistos = {}
    for estado in estados:
        for pagina in range(1, paginas + 1):
            r = zernio('GET', f'/posts?status={estado}&platform=instagram&limit=100&page={pagina}', env=env)
            posts = r.get('posts') or r.get('data') or []
            for p in posts:
                pid = p.get('_id') or p.get('id')
                t = cuando_de(p)
                if pid and c.zernio_account_id in _cuentas_de(p) and t and t.date() == dia:
                    vistos[pid] = p
            pag = r.get('pagination') or {}
            if len(posts) < 100 or (pag.get('pages') and pagina >= pag['pages']):
                break
    out = []
    for pid, p in vistos.items():
        entero = post(pid, env=env) or p
        out.append(entero)
    return sorted(out, key=lambda p: cuando_de(p) or datetime.max.replace(tzinfo=tz()))


def actualizar_post(post_id, content=None, cuando=None, portada_url=None, dry_run=False, env=None):
    """PUT /posts/{id} con lo que cambie: el caption (content), la hora (scheduledFor + timezone de la cuenta) y la
    portada (platformSpecificData.instagramThumbnail de Instagram). Solo vale antes de que salga (scheduled o failed)."""
    cuerpo = {}
    if content is not None:
        validar_caption(content)
        cuerpo['content'] = content
    if cuando is not None:
        cuerpo['scheduledFor'] = a_local(cuando).strftime('%Y-%m-%dT%H:%M:00')
        cuerpo['timezone'] = zona()
    if portada_url is not None:
        cuerpo['platforms'] = [{'platform': 'instagram', 'accountId': C().zernio_account_id,
                                'platformSpecificData': {'shareToFeed': True, 'instagramThumbnail': portada_url}}]
    if not cuerpo:
        return None
    path = f'/posts/{urllib.parse.quote(post_id)}'
    if dry_run:
        vista = dict(cuerpo)
        if isinstance(vista.get('content'), str) and len(vista['content']) > 160:
            vista['content'] = vista['content'][:160] + f'… ({len(cuerpo["content"])} caracteres)'
        _imprimir(f'actualizar el post {post_id}', 'PUT', path, vista, env=env)
        return {'_id': post_id, 'dry_run': True}
    r = zernio('PUT', path, cuerpo, env=env)
    return r.get('post') or r


def cambiar_video(post_id, mp4, dry_run=False, env=None):
    """Cambia el vídeo de un post que aún no ha salido (19-nov-2026, los rehechos): sube el MP4 y PUT /posts/{id} con
    mediaItems. Zernio conserva el caption, la hora y la portada. Devuelve la URL nueva tras comprobarla en el post."""
    actual = None if dry_run else post(post_id, env=env)
    if not dry_run:
        if not actual:
            raise RuntimeError(f'el post {post_id} ya no existe en Zernio')
        if actual.get('status') not in ESTADOS_PENDIENTES or actual.get('status') == 'publishing':
            raise RuntimeError(f'el post {post_id} está «{actual.get("status")}»: solo se cambia uno que no ha salido')
    url = subir(mp4, dry_run=dry_run, env=env)
    path = f'/posts/{urllib.parse.quote(post_id)}'
    if dry_run:
        _imprimir(f'cambiar el vídeo del post {post_id}', 'PUT', path, {'mediaItems': [{'type': 'video', 'url': url}], '…': 'y el resto del post tal cual'}, env=env)
        return url
    # Zernio no cambia el vídeo con mediaItems solo (19-nov-2026): hay que mandarle el post entero, con lo de antes
    plataformas = []
    for x in actual.get('platforms') or []:
        q = {k: v for k, v in x.items() if k in ('platform', 'accountId', 'platformSpecificData')}
        if isinstance(q.get('accountId'), dict):
            q['accountId'] = q['accountId'].get('_id')
        plataformas.append(q)
    cuerpo = {'content': actual.get('content'), 'mediaItems': [{'type': 'video', 'url': url}], 'platforms': plataformas,
              'scheduledFor': a_local(cuando_de(actual)).strftime('%Y-%m-%dT%H:%M:00'), 'timezone': zona()}
    zernio('PUT', path, cuerpo, env=env)
    nuevo = post(post_id, env=env)
    video, portada = medios(nuevo)
    if not video or url.rsplit('/', 1)[-1] != video.rsplit('/', 1)[-1]:     # la subida va a /temp/ y Zernio la pasa a /media/
        raise RuntimeError(f'Zernio no ha cambiado el vídeo del post {post_id} (sigue {video})')
    if (nuevo.get('content') or '') != (actual.get('content') or '') or cuando_de(nuevo) != cuando_de(actual):
        raise RuntimeError(f'al cambiar el vídeo del post {post_id} han cambiado el caption o la hora: míralo en Zernio')
    if medios(actual)[1] and not portada:
        raise RuntimeError(f'al cambiar el vídeo del post {post_id} se ha perdido la portada: vuelve a ponerla')
    return url


def borrar(post_id, dry_run=False, env=None):
    """DELETE /posts/{id}: el post no sale (solo antes de publicarse). True si lo ha borrado o ya no estaba."""
    path = f'/posts/{urllib.parse.quote(post_id)}'
    if dry_run:
        _imprimir(f'borrar el post {post_id}', 'DELETE', path, env=env)
        return True
    try:
        zernio('DELETE', path, env=env)
    except ErrorZernio as e:
        if e.status != 404:
            raise
    return True


# ── Franjas ──────────────────────────────────────────────────────────────────────────────────────────

def huecos(desde, n, franjas=None):
    """Las n siguientes franjas (hora de la zona de la cuenta) desde la fecha `desde`, con las franjas del ritmo
    de cuenta.yaml."""
    franjas = franjas or C().franjas()
    dia = date.fromisoformat(str(desde)) if not isinstance(desde, date) else desde
    out = []
    while len(out) < n:
        for f in sorted(franjas):
            h, mi = map(int, f.split(':'))
            out.append(datetime(dia.year, dia.month, dia.day, h, mi, tzinfo=tz()))
            if len(out) == n:
                break
        dia += timedelta(days=1)
    return out


def main():
    ap = argparse.ArgumentParser(description='Zernio para el Instagram de la cuenta')
    _cuenta.añadir_argumento(ap)
    sub = ap.add_subparsers(dest='orden', required=True)
    s = sub.add_parser('cuenta'); s.add_argument('--dry-run', action='store_true')
    s = sub.add_parser('subir'); s.add_argument('fichero'); s.add_argument('--dry-run', action='store_true')
    s = sub.add_parser('programar')
    s.add_argument('--manifiesto', required=True)
    s.add_argument('--cuando', required=True, help='hora de la zona de la cuenta: "2026-11-06 20:00"')
    s.add_argument('--caption', help='caption.txt (por defecto, el del manifiesto)')
    s.add_argument('--portada', help='portada.jpg (por defecto, la del manifiesto; sin ella, thumbOffset)')
    s.add_argument('--registrar', action='store_true', help='después, POST /api/publicaciones en la web')
    s.add_argument('--dry-run', action='store_true')
    s = sub.add_parser('revisar'); s.add_argument('post_id')
    s = sub.add_parser('huecos'); s.add_argument('--desde', required=True); s.add_argument('--n', type=int, default=7)
    s = sub.add_parser('publicados'); s.add_argument('--dia')
    s = sub.add_parser('dia'); s.add_argument('--dia')
    a = ap.parse_args()
    _cuenta.cargar_o_salir(a.cuenta)
    try:
        if a.orden == 'cuenta':
            r = cuenta(dry_run=a.dry_run)
            if not a.dry_run:   # el usuario de Instagram tapado
                r = {**r, 'accountId': 'ok' if r['accountId'] else None, 'profileId': 'ok' if r['profileId'] else None,
                     'username': 'ok' if r.get('username') else None}
            print(json.dumps(r, ensure_ascii=False, indent=2))
        elif a.orden == 'subir':
            print(subir(a.fichero, dry_run=a.dry_run))
        elif a.orden == 'programar':
            m = json.loads(Path(a.manifiesto).read_text())
            if not m.get('final'):
                sys.exit(f'{a.manifiesto} no tiene final')
            # el de contenido.py o, en los vídeos sin magnet (la presentación), el fijo del manifiesto
            caption = a.caption or (m.get('contenido') or {}).get('caption') or m.get('caption')
            if not caption:
                sys.exit(f'{m["video"]} no tiene caption (¿pasó por contenido.py?)')
            portada = a.portada or m.get('portada')
            r = programar(m['final'], a.cuando, caption, portada, manifiesto=a.manifiesto, dry_run=a.dry_run)
            if not a.dry_run:
                print(json.dumps(r, ensure_ascii=False, indent=2))
            if a.registrar and m.get('recurso_key'):
                web.registrar_publicacion(r['post_id'], m['video'], m['palabra'], m['recurso_key'],
                                          r['programado_para'], dry_run=a.dry_run)
        elif a.orden == 'revisar':
            print(json.dumps(revisar(a.post_id), ensure_ascii=False, indent=2))
        elif a.orden == 'publicados':
            for x in publicados(a.dia):
                print(f'{x["publicado"]:%H:%M} {x["post_id"]} {x["url"] or "(sin enlace aún)"}')
        elif a.orden == 'dia':
            for p in del_dia(a.dia):
                v, po = medios(p)
                print(f'{cuando_de(p):%H:%M} {p.get("_id")} {p.get("status")} vídeo {"sí" if v else "no"} · '
                      f'portada {"sí" if po else "no"} · {(p.get("content") or "").splitlines()[0][:80] if p.get("content") else ""}')
        elif a.orden == 'huecos':
            for h in huecos(a.desde, a.n):
                print(h.isoformat())
    except Exception as e:  # noqa: BLE001 · el error a la rutina, sin secretos
        sys.exit(f'zernio.py: {e}')


if __name__ == '__main__':
    main()
