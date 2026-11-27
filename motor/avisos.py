#!/usr/bin/env python3
"""EL AVISO DEL DÍA CON VETO POR CORREO (común a todas las cuentas; decisión 4-nov-2026). Lo lanza motor/rutina.py:

    python3 -m motor.rutina --cuenta ejemplo --aviso-dia [--dia AAAA-MM-DD] [--forzar] [--dry-run]
    python3 -m motor.rutina --cuenta ejemplo --respuestas [--dry-run [--fixtures prueba.json] [--ahora "AAAA-MM-DD HH:MM"]]

La idea: cada día llega un correo con lo que se va a publicar hoy (el enlace al vídeo, la palabra y el lead magnet que
reciben al comentarla, la miniatura y el caption). Si no contestas, sale tal cual; contestando al correo se puede
cambiar o vetar.

--aviso-dia (publicacion.aviso_manana, 10:00 por defecto): UN CORREO POR REEL programado hoy en Zernio para la cuenta,
  con la hora, el enlace al vídeo (el medio del post en Zernio), la PALABRA y la guía que reciben al comentarla (su URL y
  su título), el caption completo tal cual sale y la portada (adjunta si el canal admite adjuntos, motor/correo.py; si no,
  el enlace público de la instagramThumbnail del post). Asunto «<marca> · hoy a las HH:MM: <título corto>». Cierra con
  «Si no contestas, sale tal cual…». Su Message-ID se guarda en el manifiesto (aviso) y en <rutas.datos>/avisos.json
  (hilos), que es lo que reconoce el hilo. Si hoy no hay nada programado, un correo corto que lo dice. No se manda dos
  veces el mismo (sin --forzar). Con --dry-run no llama a Zernio: sale de los manifiestos (los programados para ese día
  o, si no hay, una simulación con los listos —contenido_ok o recurso_publicado— en las franjas del día).

--respuestas (cada publicacion.respuestas_cada_min, del aviso a la última franja + 2 h): lee lo que el dueño contesta en
  esos hilos (correo.leer_respuestas: el leer.py del puente o IMAP; solo lo que manda el
  propio buzón, nunca lo del sistema, que lleva «cartas-») y lo aplica ANTES de la hora:
    «fuera» (o «hoy no», «no», «no lo publiques»)  → DELETE del post en Zernio; el manifiesto pierde «zernio» y vuelve a
                                                     recurso_publicado: la próxima tanda le busca otra franja
    «cambia el caption: …» (el resto del correo)    → PUT del post con el caption nuevo (y el caption.txt local, con copia)
    «cambia la portada: <texto>»                    → miniaturas/portada.py --texto, se sube y PUT del post con la portada
    «cámbialo a las 21:00»                          → PUT del post con la hora nueva (y la web, POST /api/publicaciones)
    «ok», «vale», «perfecto»                        → nada: sale tal cual
    lo demás, en sus palabras                       → un claude -p (motor/prompts/respuesta-aviso.md) que SOLO LEE y
                                                     devuelve un JSON con acciones de esa misma lista; las aplica Python
  Siempre contesta en el mismo hilo con lo hecho (o por qué no). Si llega tarde (el Reel ya ha salido o sale en menos
  de 3 minutos), lo dice y no toca nada. Idempotente: cada respuesta se apunta en avisos.json (vistos) al aplicarla; si
  falla algo pasajero (red, Zernio 5xx), se reintenta en la siguiente pasada (con un solo aviso de fallo). Nunca lleva
  emails de leads.

Pruebas sin buzón: --respuestas --dry-run --fixtures <json> con respuestas simuladas (motor/pruebas/respuestas-aviso.json)
  {"dia": "AAAA-MM-DD", "ahora": "AAAA-MM-DD HH:MM",
   "respuestas": [{"texto": "fuera"}, {"texto": "…", "plan": {"acciones": […], "respuesta": "…"}},
                  {"texto": "fuera", "ahora": "AAAA-MM-DD 20:30", "estado_post": "published"}]}
  Cada respuesta se prueba sola contra el hilo del día (el de avisos.json o el que simula el aviso en dry-run). «plan»
  hace de Claude en las instrucciones libres (en dry-run no se lanza claude).
"""
import copy
import json
import os
import re
import shlex
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from motor import claude_headless
from motor import correo
from motor import cuenta as _cuenta
from motor import elegir
from motor import preflight as _preflight
from motor import rutina as R
from motor import web
from motor import zernio

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre',
         'diciembre']
PROMPT = R.MOTOR / 'prompts' / 'respuesta-aviso.md'
LOCK_MIN = 60              # el candado de avisos y respuestas (nunca el de la tanda, que dura horas)
TARDE_MIN = 3              # a menos de esto de la hora ya no se toca el post: puede estar saliendo
HORA_MIN = 15              # una hora nueva tiene que estar al menos a esto de ahora
REINTENTOS = 4             # pasadas con un fallo pasajero antes de rendirse con esa respuesta
SEP = '─' * 40
CIERRE = ('Si no contestas, sale tal cual a las {hora}. Contesta a este correo para cambiar algo: "fuera" (no se '
          'publica), "cambia el caption: …", "cambia la portada: <texto>", "cámbialo a las 21:00", o lo que quieras en '
          'tus palabras.')


class Ocupado(RuntimeError):
    """Otra pasada de avisos o respuestas de esta cuenta sigue en marcha."""


class ErrorAccion(RuntimeError):
    """Una acción que no se puede hacer (no es pasajero): se le explica al dueño y no se reintenta."""


def C():
    return R.C


def log(*a):
    R.log(*a)


# ── Estado: <rutas.datos>/avisos.json ────────────────────────────────────────────────────────────────

def ruta_estado():
    return R.FABRICA / 'avisos.json'


def cargar():
    e = R.leer_json(ruta_estado(), None) or {}
    e.setdefault('hilos', [])
    e.setdefault('vistos', [])
    e.setdefault('fallidos', {})
    return e


def guardar(est, dry):
    if dry:
        return
    limite = (date.today() - timedelta(days=30)).isoformat()
    est['hilos'] = [h for h in est['hilos'] if h.get('dia', '') >= limite]
    est['vistos'] = est['vistos'][-1000:]
    R.escribir_json(ruta_estado(), est)


def espejo(h, dry):
    """El hilo, también en el manifiesto del vídeo (aviso: message_id e ids): así el manifiesto sabe su hilo."""
    ruta = h.get('manifiesto')
    if dry or not ruta or not Path(ruta).exists():
        return
    R.actualizar(ruta, aviso={'dia': h['dia'], 'message_id': h['ids'][0] if h.get('ids') else None,
                              'ids': h.get('ids') or [], 'asunto': h.get('asunto'), 'post_id': h.get('post_id'),
                              'programado_para': h.get('programado_para'), 'estado': h.get('estado')})


class candado:
    """Un candado corto (LOCK_MIN) para que dos pasadas de avisos o respuestas no se pisen. En dry-run, nada."""

    def __init__(self, dry):
        self.dry, self.ruta = dry, R.FABRICA / '.avisos.lock'

    def __enter__(self):
        if self.dry:
            return self
        if not R.FABRICA.exists():
            raise RuntimeError(f'no está {R.FABRICA} (rutas.datos): ¿el disco sin montar?')
        if self.ruta.exists() and time.time() - self.ruta.stat().st_mtime < LOCK_MIN * 60:
            pid = self.ruta.read_text().strip()
            if R.pid_vivo(pid, 'motor.rutina'):
                raise Ocupado(f'otra pasada de avisos de {C().nombre} sigue en marcha (pid {pid}); salgo')
        self.ruta.write_text(str(os.getpid()))
        return self

    def __exit__(self, *_):
        if self.dry:
            return
        try:
            if self.ruta.exists() and self.ruta.read_text().strip() == str(os.getpid()):
                self.ruta.unlink()
        except OSError:
            pass


# ── Textos ───────────────────────────────────────────────────────────────────────────────────────────

def fecha_larga(d):
    return f'{R.DIAS_LARGOS[d.weekday()]} {d.day} de {MESES[d.month - 1]}'


def titulo_corto(m, caption='', maximo=70):
    t = (m or {}).get('titulo') or ''
    t = re.sub(r'^\s*Guion\s+\d+\s*[·:\-–]\s*', '', t).strip()
    if not t:
        t = (caption or '').strip().splitlines()[0] if (caption or '').strip() else 'un Reel'
    return t if len(t) <= maximo else t[:maximo - 1].rstrip() + '…'


def titulo_guia(m):
    mag = ((m or {}).get('contenido') or {}).get('magnet')
    if mag and Path(mag).exists():
        try:
            return web.leer_magnet(mag)[0].get('title')
        except Exception:  # noqa: BLE001 · el título es un extra del correo
            return None
    return None


def portada_texto(m):
    return ((m or {}).get('contenido') or {}).get('portada_texto')


def contiene(texto, palabra):
    """¿Sale esa palabra (o frase) entera en el texto? Sin tildes ni mayúsculas (la regla del embudo)."""
    n = _cuenta.normalizar_palabra
    return f' {n(palabra)} ' in f' {n(texto)} '


def lineas_textos(m, palabra, titulo=None, url=None):
    """Lo que dice el bot a quien comenta la palabra de ESTE vídeo (sus textos propios, embudo.textos_por_video).
    Los DMs, sin el aviso de privacidad del final, que es siempre el mismo."""
    t = (m or {}).get('textos')
    if not C().textos_por_video:
        return []
    if not isinstance(t, dict) or not t.get('publica'):
        return [f'Cuando comenten {palabra} les responde con los textos de la cuenta (este vídeo no tiene los suyos).']
    vars_ = {'titulo': titulo or 'la guía', 'url': url or '<la guía>'}
    cuerpo = lambda s: re.sub(r'\{(titulo|url)\}', lambda x: vars_[x.group(1)], s.split('\n\n')[0].replace('\n', ' ').strip())
    L = [f'Cuando comenten {palabra} les responde (al azar):']
    L += [f'  - {s}' for s in t['publica']]
    if t.get('pedir_email'):
        L.append('Y por DM, para pedirles el email (al azar; después va el aviso de privacidad):')
        L += [f'  - {cuerpo(s)}' for s in t['pedir_email']]
    if t.get('entrega'):
        L.append('Y al darles la guía:')
        L += [f'  - {cuerpo(s)}' for s in t['entrega']]
    return L


# ── Lo que sale un día ───────────────────────────────────────────────────────────────────────────────

def _entrada_manifiesto(ruta, m, cuando, simulado):
    z = m.get('zernio') or {}
    return {'post_id': z.get('post_id') or ('<post_id de Zernio>' if simulado else None), 'cuando': cuando, 'estado': 'scheduled', 'video_url': None,
            'portada_url': None, 'caption': R.texto_caption(m) or '', 'ruta': ruta, 'm': m, 'simulado': simulado}


def posts_del_dia(dia, dry):
    """([entrada], avisos) de lo que sale `dia`. De verdad: lo programado en Zernio (solo lectura), casado con su
    manifiesto por post_id o por la huella del caption. En dry-run: los manifiestos programados para ese día o, si no hay
    ninguno, una simulación con los listos en las franjas del día (como los pondría --programar)."""
    avisos = []
    por_id, por_huella, previstos = {}, {}, []
    for ruta, m in R.manifiestos():
        z = m.get('zernio') or {}
        if z.get('post_id'):
            por_id[z['post_id']] = (ruta, m)
        t = R.texto_caption(m)
        if t:
            por_huella[zernio.huella(t)] = (ruta, m)
        if z.get('programado_para'):
            cuando = zernio.a_local(z['programado_para'])
            if cuando.date() == dia:
                previstos.append((cuando, ruta, m))
    previstos.sort(key=lambda x: x[0])
    if not dry:
        entradas = []
        for p in zernio.del_dia(dia):
            pid = p.get('_id') or p.get('id')
            ruta, m = por_id.get(pid) or por_huella.get(zernio.huella(p.get('content'))) or (None, {})
            v, po = zernio.medios(p)
            entradas.append({'post_id': pid, 'cuando': zernio.cuando_de(p), 'estado': p.get('status'), 'video_url': v,
                             'portada_url': po, 'caption': p.get('content') or '', 'ruta': ruta, 'm': m,
                             'simulado': False})
        en_zernio = {e['m'].get('video') for e in entradas if e['m']}
        for cuando, _, m in previstos:
            if m.get('video') not in en_zernio:
                avisos.append(f'{m["video"]}: su manifiesto dice que sale hoy a las {cuando:%H:%M}, pero no está '
                              'programado en Zernio (míralo con --estado)')
        return entradas, avisos
    print(f'# dry-run: sin llamar a Zernio (de verdad: GET {zernio._api(C().env)}/posts?status=scheduled|publishing|failed'
          f' de la cuenta para el {dia}, y GET /posts/<id> de cada uno para su vídeo y su portada)', flush=True)
    entradas = [_entrada_manifiesto(ruta, m, cuando, False) for cuando, ruta, m in previstos]
    if entradas:
        return entradas, avisos
    # nada programado ese día en los manifiestos: lo que pondría --programar con lo que está listo
    G = elegir.grupos()
    items = [{'nn': m['nn'], 'video': m['video'], 'ruta': r, 'm': m, 'grupo': R.grupo_de(m, G)}
             for r, m in R.manifiestos()
             if m.get('estado') in ('contenido_ok', 'recurso_publicado', 'programado') and m.get('final')
             and R.caption_de(m) and not (m.get('zernio') or {}).get('programado_para')]
    orden, _ = elegir.ordenar(items, None)
    franjas = R.franjas_de(R.por_dia_en(dia, R.cargar_estado()))
    for hhmm, x in zip(franjas, orden):
        h, mi = map(int, hhmm.split(':'))
        entradas.append(_entrada_manifiesto(x['ruta'], x['m'], datetime(dia.year, dia.month, dia.day, h, mi,
                                                                        tzinfo=R.ZONA), True))
    if entradas:
        print(f'# dry-run: el {dia} no hay nada programado en los manifiestos; simulo con lo listo en sus franjas: '
              + ', '.join(f'{e["cuando"]:%H:%M} {e["m"]["video"]} ({e["m"].get("estado")})' for e in entradas), flush=True)
    return entradas, avisos


def componer(e, dia, adjuntar, avisos=(), dry=False):
    """(asunto, cuerpo, adjuntos) del aviso de un Reel."""
    c = C()
    m = e['m'] or {}
    hora = f'{e["cuando"]:%H:%M}'
    caption = e['caption'] or ''
    tit = titulo_corto(m, caption)
    asunto = f'{c.marca} · hoy a las {hora}: {tit}'
    L = []
    if e.get('simulado'):
        L += ['(DRY-RUN: simulado desde los manifiestos, aún sin post en Zernio. Así sería el correo.)', '']
    L += [f'Hola. Hoy, {fecha_larga(dia)}, a las {hora}, sale este Reel en @{c.instagram}:', '',
          f'  {tit}' + (f'  ({m["video"]})' if m.get('video') else ''), '']
    L.append('EL VÍDEO, por si lo quieres ver:')
    if e.get('video_url'):
        L.append(f'  {e["video_url"]}')
    elif m.get('final'):
        L.append(f'  {m["final"]}' + ('  (en el Mac: aún no está subido a Zernio)' if dry or e.get('simulado') else
                                       '  (en el Mac: Zernio no da el enlace del medio)'))
    else:
        L.append('  (sin enlace)')
    L.append('')
    palabra = m.get('palabra')
    if palabra:
        url = R.url_magnet(m)
        L.append(f'LA PALABRA: {palabra}')
        L.append(f'Cuando comenten {palabra} reciben esta guía: {url or "(la guía aún no está en la web)"}')
        tg = titulo_guia(m)
        if tg:
            L.append(f'  «{tg}»')
        L += lineas_textos(m, palabra, tg, url)
    elif m:
        L.append('Este Reel no lleva PALABRA ni guía.')
    else:
        L.append('Este post no es de la fábrica (lo programaron a mano): no sé su PALABRA ni su guía.')
    L.append('')
    adjuntos, ojos = [], []
    local = m.get('portada') if m.get('portada') and Path(m['portada']).exists() else None
    if adjuntar and local:
        adjuntos.append(local)
        L.append(f'LA PORTADA: va adjunta ({Path(local).name}).')
    elif e.get('portada_url'):
        L.append(f'LA PORTADA: {e["portada_url"]}')
    elif local:
        L.append(f'LA PORTADA: {local}  (en el Mac; este correo no admite adjuntos)')
        if not (dry or e.get('simulado')):
            ojos.append('Hay portada en el Mac, pero el post de Zernio no la lleva: saldrá con el fotograma de 1,5 s '
                        '(contesta «cambia la portada: <texto>» para ponérsela).')
    else:
        L.append('LA PORTADA: aún no tiene; Zernio pondrá el fotograma de 1,5 s.')
    if portada_texto(m):
        L.append(f'  Texto: «{portada_texto(m)}»')
    L.append('')
    L += ['EL CAPTION, tal cual sale:', SEP, caption.rstrip() or '(vacío)', SEP, '']
    n = len(zernio.hashtags(caption))
    if n:
        ojos.append(f'El caption lleva {n} hashtag{"s" if n != 1 else ""} y van sin hashtags (decisión del 4-nov). '
                    'Contesta «quita los hashtags» o «cambia el caption: …».')
    if c.aviso_legal and c.aviso_legal not in caption:
        ojos.append(f'El caption no lleva el aviso legal («{c.aviso_legal}»).')
    if palabra and not contiene(caption, palabra):
        ojos.append(f'El caption no dice la palabra {palabra}: nadie sabrá qué comentar.')
    if e.get('estado') == 'failed':
        ojos.append('Zernio lo tiene como FALLIDO: los reintentos los hace la web; míralo en Zernio.')
    ojos += list(avisos)
    if c.etiqueta_ia == 'manual':
        ojos.append('La etiqueta de IA se pone a mano en Instagram en cuanto salga (Zernio no la expone).')
    if ojos:
        L.append('A TENER EN CUENTA:')
        L += [f'  - {x}' for x in ojos]
        L.append('')
    L.append(CIERRE.format(hora=hora))
    return asunto, '\n'.join(L) + '\n', adjuntos


def mid_simulado(e):
    return f'<cartas-fabrica-{C().nombre}-DRYRUN-{(e["m"] or {}).get("video") or e.get("post_id") or "post"}@local>'


def hilo_de(e, dia, asunto, mid):
    m = e['m'] or {}
    return {'dia': dia.isoformat(), 'post_id': e.get('post_id'), 'video': m.get('video'),
            'manifiesto': str(e['ruta']) if e.get('ruta') else None, 'asunto': asunto, 'ids': [mid] if mid else [],
            'programado_para': e['cuando'].isoformat(), 'estado': 'abierto',
            'enviado': datetime.now(R.ZONA).isoformat(timespec='seconds'), 'simulado': bool(e.get('simulado')),
            'historial': []}


# ── --aviso-dia ──────────────────────────────────────────────────────────────────────────────────────

def aviso_dia(dry, dia=None, forzar=False, sin_correo=False, ahora=None):
    c = C()
    ahora = ahora or datetime.now(R.ZONA)
    dia = dia or ahora.date()
    fallos, av = _preflight.comprobar(c, ['diario'], por_dia=int(R.CFG.get('por_dia', 1)))
    for x in fallos + av:
        log('preflight:', x)
    with candado(dry):
        est = cargar()
        try:
            entradas, avisos = posts_del_dia(dia, dry)
        except Exception as x:  # noqa: BLE001 · sin Zernio no hay aviso: se dice por correo
            log(f'no he podido leer lo programado en Zernio: {x}')
            cuerpo = (f'No he podido leer en Zernio lo que sale hoy ({fecha_larga(dia)}): {str(x)[:300]}\n\n'
                      'Lo programado sale igual a su hora. Este correo no tiene veto: si quieres quitar o cambiar algo, '
                      'hazlo en Zernio.\n')
            R.enviar(f'{c.marca} · no he podido mirar lo de hoy ({dia:%d-%m})', cuerpo, dry=dry, sin_correo=sin_correo)
            return []
        adjuntar = correo.admite_adjuntos(c)
        if not entradas:
            cuerpo = (f'Hola. Hoy, {fecha_larga(dia)}, no hay ningún Reel programado en @{c.instagram}.\n\n'
                      + ('A TENER EN CUENTA:\n' + '\n'.join(f'  - {a}' for a in avisos) + '\n\n' if avisos else '')
                      + 'Si no es lo esperado, mira el estado: '
                      f'python3 -m motor.rutina --cuenta {c.nombre} --estado\n')
            R.enviar(f'{c.marca} · hoy no sale ningún Reel ({R.DIAS[dia.weekday()]} {dia:%d-%m})', cuerpo, dry=dry,
                     sin_correo=sin_correo)
            return []
        hechos = []
        for i, e in enumerate(entradas):
            m = e['m'] or {}
            ya = next((h for h in est['hilos'] if h.get('dia') == dia.isoformat() and not h.get('simulado') and (
                (e.get('post_id') and h.get('post_id') == e['post_id']) or (not e.get('post_id') and m.get('video')
                                                                             and h.get('video') == m['video']))), None)
            if ya and not forzar:
                log(f'{m.get("video") or e.get("post_id")}: el aviso de hoy ya salió ({ya.get("enviado")}); no lo repito')
                continue
            asunto, cuerpo, adjuntos = componer(e, dia, adjuntar, avisos if i == 0 else (), dry=dry)
            if dry or sin_correo:
                print(f'\n# ===== aviso del {dia} · {e["cuando"]:%H:%M} · {m.get("video") or e.get("post_id")}', flush=True)
                correo.enviar(asunto, cuerpo, dry=True, c=c, adjuntos=adjuntos)
                mid = mid_simulado(e)
                print(f'# Message-ID (de verdad, el que devuelva el correo): {mid} → manifiesto «aviso» y '
                      f'{ruta_estado()} (hilos)' + (' · dry-run: no se escribe nada' if dry else ''), flush=True)
                hechos.append(hilo_de(e, dia, asunto, mid))
                continue                          # sin mandar, no hay hilo que guardar
            else:
                try:
                    mid = correo.enviar(asunto, cuerpo, c=c, adjuntos=adjuntos)
                except RuntimeError as x:
                    log(f'{m.get("video")}: no he podido mandar el aviso: {x}')
                    continue
                if not mid:
                    log(f'{m.get("video")}: el correo ha salido sin Message-ID: sus respuestas no se podrán reconocer')
            h = hilo_de(e, dia, asunto, mid)
            est['hilos'].append(h)
            guardar(est, dry)
            espejo(h, dry)
            hechos.append(h)
            log(f'{m.get("video") or e.get("post_id")}: aviso del día mandado ({e["cuando"]:%H:%M})')
        return hechos


# ── --respuestas: entender ─────────────────────────────────────────────────────────────────────────────

FUERA = {'fuera', 'hoy no', 'no', 'no sale', 'no lo publiques', 'no la publiques', 'no lo saques', 'quitalo',
         'quítalo', 'quítalo de hoy', 'quitalo de hoy', 'que no salga', 'no lo subas'}
OK = re.compile(r'^\s*(ok|okay|okey|vale|perfecto|genial|bien|me gusta|está bien|esta bien|adelante|sí|si|dale|listo|'
                r'ok perfecto|todo bien|tal cual|que salga)[\s.!👍]*$', re.I)
CAPTION_RE = re.compile(r'^\s*cambia(?:r)?\s+(?:el\s+)?(?:caption|texto|copy)\s*(?:por|a)?\s*:\s*(.+)$', re.I | re.S)
PORTADA_RE = re.compile(r'^\s*cambia(?:r)?\s+(?:la\s+)?portada\s*(?:por|a)?\s*:\s*(.+?)\s*$', re.I)
HORA_RE = re.compile(r'^\s*(?:c[aá]mbia(?:lo|la)?|mu[eé]ve(?:lo|la)|p[aá]sa(?:lo|la)|pon(?:lo|la)|que salga|'
                     r'publ[ií]ca(?:lo|la)|s[aá]ca(?:lo|la))?\s*(?:a|para)\s+las\s+(\d{1,2})(?:\s*[:.h]\s*(\d{2}))?\s*'
                     r'(?:h|horas)?\s*[.!]*$', re.I)


def interpretar(texto):
    """Lo que el dueño pide, si es una de las órdenes fijas: (acciones, 'reglas' | 'ok'). None: en sus palabras (Claude)."""
    t = (texto or '').strip()
    lineas = [x.strip() for x in t.splitlines() if x.strip()]
    if not lineas:
        return [], 'ok'
    primera = re.sub(r'[\s.!¡,;:]+$', '', lineas[0].lower()).strip()
    if primera in FUERA or re.match(r'^fuera\b', primera):
        return [{'tipo': 'fuera'}], 'reglas'
    x = CAPTION_RE.match(t)
    if x:
        return [{'tipo': 'caption', 'caption': x.group(1).strip()}], 'reglas'
    if len(lineas) == 1 and OK.match(lineas[0]):
        return [], 'ok'
    acciones = []
    for l in lineas:
        x = PORTADA_RE.match(l)
        if x:
            acciones.append({'tipo': 'portada', 'texto': x.group(1).strip().strip('«»"“”\'')})
            continue
        x = HORA_RE.match(l)
        if x and int(x.group(1)) < 24 and int(x.group(2) or 0) < 60:
            acciones.append({'tipo': 'hora', 'hora': f'{int(x.group(1)):02d}:{int(x.group(2) or 0):02d}'})
            continue
        return None
    return acciones, 'reglas'


def _json_de(texto):
    t = (texto or '').strip()
    t = re.sub(r'^```(?:json)?\s*|\s*```$', '', t)
    i, j = t.find('{'), t.rfind('}')
    if i < 0 or j < i:
        raise ValueError('Claude no ha devuelto un JSON')
    return json.loads(t[i:j + 1])


def validar_plan(plan):
    """Solo las acciones que sabe hacer la fábrica, bien formadas; «fuera» va sola."""
    acciones = []
    for a in (plan or {}).get('acciones') or []:
        tipo = (a or {}).get('tipo')
        if tipo == 'fuera':
            return [{'tipo': 'fuera'}]
        if tipo == 'caption' and str(a.get('caption') or '').strip():
            acciones.append({'tipo': 'caption', 'caption': str(a['caption']).strip()})
        elif tipo == 'portada' and str(a.get('texto') or '').strip():
            acciones.append({'tipo': 'portada', 'texto': str(a['texto']).strip()})
        elif tipo == 'hora' and re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', str(a.get('hora') or '')):
            d = str(a.get('dia') or '')
            acciones.append({'tipo': 'hora', 'hora': a['hora'], **({'dia': d} if re.fullmatch(r'\d{4}-\d{2}-\d{2}', d) else {})})
    return acciones


def con_claude(h, m, texto, ahora, dry, fx):
    """Las instrucciones en sus palabras: un claude -p que SOLO LEE (Read, Glob, Grep; sin escribir ni Bash) y devuelve
    {acciones, respuesta}. Las acciones las aplica Python. En dry-run no se lanza: hace de Claude fx['plan']."""
    c = C()
    cuando = zernio.a_local(h['programado_para'])
    d = R.dir_contenido(m) if m.get('video') else None
    run = R.FABRICA / 'avisos' / h['dia']
    n = len(list(run.glob('claude-respuesta-*.jsonl'))) + 1 if run.exists() else 1
    caption = R.texto_caption(m) or '(no lo sé: no es de la fábrica)'
    vals = {'MARCA': c.marca, 'HORA': f'{cuando:%H:%M}', 'VIDEO': m.get('video') or h.get('post_id') or '?',
            'TITULO': titulo_corto(m, caption), 'DIA': h['dia'], 'ZONA': c.zona, 'AHORA': f'{ahora:%Y-%m-%d %H:%M}',
            'FRANJAS': ', '.join(c.franjas()), 'PALABRA': m.get('palabra') or '(sin palabra)',
            'TITULO_GUIA': titulo_guia(m) or '(sin guía)', 'PORTADA_TEXTO': portada_texto(m) or '(sin texto)',
            'DIR_CONTENIDO': str(d) if d else '(sin carpeta)', 'CAPTION': caption, 'TEXTO': texto,
            'AVISO_LEGAL': c.aviso_legal, 'PROHIBIDAS': ', '.join(f'«{p}»' for p in c.prohibidas),
            'REGLAS_PORTADA': c.reglas_portada, 'NOMBRES_PUBLICOS': c.nombres_publicos_texto()}
    if not dry:
        run.mkdir(parents=True, exist_ok=True)
    r = claude_headless.ejecutar(PROMPT, vals, cwd=run if run.exists() else R.FABRICA,
                                 add_dirs=[d] if d and d.exists() else [], modelo=c.modelos.get('respuestas', 'sonnet'),
                                 permisos='default', herramientas=['Read', 'Glob', 'Grep'],
                                 traza=run / f'claude-respuesta-{n}.jsonl', timeout=900, dry_run=dry)
    if dry:
        plan = (fx or {}).get('plan') or {'acciones': [], 'respuesta': '(dry-run: aquí contestaría Claude)'}
        print(f'# dry-run: Claude no se lanza; hace de Claude el «plan» de la prueba: {json.dumps(plan, ensure_ascii=False)}',
              flush=True)
    else:
        if not r.ok:
            raise RuntimeError(f'claude -p no ha terminado (código {r.rc}): {(r.error or r.texto)[-200:]}')
        try:
            plan = _json_de(r.texto)
        except (ValueError, json.JSONDecodeError) as x:
            raise ErrorAccion(f'no he entendido lo que pides ({x})') from None
    return validar_plan(plan), str(plan.get('respuesta') or '').strip()


# ── --respuestas: aplicar ──────────────────────────────────────────────────────────────────────────────

def aplicar_fuera(h, m, dry):
    if h.get('post_id'):
        zernio.borrar(h['post_id'], dry_run=dry)
    ruta = h.get('manifiesto')
    estado = 'recurso_publicado' if m.get('url') else ('contenido_ok' if m.get('palabra') else 'final')
    if ruta and Path(ruta).exists():
        if dry:
            print(f'# manifiesto {Path(ruta).name}: quitaría «zernio» y «web_registrada», estado → {estado} (vuelve a la '
                  f'cola) y apuntaría «vetado» {h["dia"]}', flush=True)
        else:
            m2 = R.releer(ruta)
            m2.pop('zernio', None)
            m2.pop('web_registrada', None)
            m2['estado'] = estado
            m2.setdefault('vetado', []).append({'dia': h['dia'], 'hora': f'{zernio.a_local(h["programado_para"]):%H:%M}',
                                                'cuando': datetime.now(R.ZONA).isoformat(timespec='seconds')})
            R.escribir_json(ruta, m2)
    h['estado'] = 'fuera'
    quien = m.get('video') or 'el vídeo'
    return (f'Hecho: hoy no sale. He borrado su post de Zernio y {quien} vuelve a la cola: la próxima tanda le busca otra '
            'franja.' if m else 'Hecho: hoy no sale. He borrado el post de Zernio.')


def aplicar_caption(h, m, nuevo, dry):
    c = C()
    nuevo = nuevo.strip()
    notas = []
    if c.aviso_legal and c.aviso_legal not in nuevo:
        nuevo = nuevo.rstrip() + '\n\n' + c.aviso_legal
        notas.append('le he añadido el aviso legal al final, que va siempre')
    n = len(zernio.hashtags(nuevo))
    if n:
        notas.append(f'lleva {n} hashtag{"s" if n != 1 else ""}; los captions van sin, pero lo dejo como lo has escrito')
    malas = [p for p in c.prohibidas if contiene(nuevo, p)]
    if malas:
        notas.append('dice ' + ', '.join(f'«{p}»' for p in malas) + ', que suena a consejo: míralo')
    nombres = c.nombres_prohibidos_en(nuevo)
    if nombres:
        notas.append('llama ' + ', '.join(sorted({f'«{n}»' for n, _ in nombres})) + ' a un personaje, y en lo publicado '
                     'va por su nombre público (' + '; '.join(f'{n} → «{v}»' for n, v in c.nombres_prohibidos.items() if v)
                     + '): míralo')
    if m.get('palabra') and not contiene(nuevo, m['palabra']):
        notas.append(f'no dice {m["palabra"]}: el bot sigue mandando la guía a quien la comente, pero nadie sabrá qué '
                     'comentar')
    try:
        zernio.validar_caption(nuevo)
    except ValueError as x:
        raise ErrorAccion(f'el caption nuevo no vale ({x}); se queda el de antes') from None
    if h.get('post_id'):
        zernio.actualizar_post(h['post_id'], content=nuevo, dry_run=dry)
    cap = R.caption_de(m)
    if cap:
        copia = Path(cap).with_name(f'caption-{datetime.now():%Y%m%d-%H%M%S}.txt')
        if dry:
            print(f'# {cap}: copia del de antes en {copia.name} y escribiría el nuevo', flush=True)
        else:
            copia.write_text(Path(cap).read_text(encoding='utf-8'), encoding='utf-8')
            Path(cap).write_text(nuevo + '\n', encoding='utf-8')
    cuando = zernio.a_local(h['programado_para'])
    return (f'Hecho: caption cambiado. Sale a las {cuando:%H:%M} con este:\n{SEP}\n{nuevo}\n{SEP}'
            + (''.join(f'\nOjo: {x}.' for x in notas)))


def aplicar_portada(h, m, texto, dry, adjuntos):
    if not m or not (m.get('proyecto') or m.get('guion')):
        raise ErrorAccion('no sé hacer la portada de un post que no es de la fábrica')
    salida = R.dir_contenido(m) / f'portada-{datetime.now():%Y%m%d-%H%M%S}.jpg'
    estilo = R.estilo_elegido()[0]
    if dry:
        print('$ ' + shlex.join(R.orden_portada(m, salida, texto, estilo)), flush=True)
        url = zernio.subir(salida, dry_run=True)
    else:
        ok, motivo = R.hacer_portada(m, salida, texto, estilo)
        if not ok:
            raise ErrorAccion(f'la portada nueva no pasa las comprobaciones ({motivo}); se queda la de antes')
        url = zernio.subir(salida)
    if h.get('post_id'):
        zernio.actualizar_post(h['post_id'], portada_url=url, dry_run=dry)
    ruta = h.get('manifiesto')
    if ruta and Path(ruta).exists():
        if dry:
            print(f'# manifiesto {Path(ruta).name}: portada → {salida.name}, contenido.portada_texto → «{texto}»', flush=True)
        else:
            m2 = R.releer(ruta)
            m2['portada'], m2['portada_estilo'] = str(salida), estilo
            m2.setdefault('contenido', {})['portada_texto'] = texto
            R.escribir_json(ruta, m2)
    adjunta = correo.admite_adjuntos(C())
    if adjunta:
        adjuntos.append(str(salida))
    return f'Hecho: portada nueva con «{texto.upper()}»' + (' (va adjunta).' if adjunta else f': {url}')


def aplicar_hora(h, m, hhmm, dia_txt, ahora, dry):
    d = date.fromisoformat(dia_txt) if dia_txt else zernio.a_local(h['programado_para']).date()
    hh, mm = map(int, hhmm.split(':'))
    nuevo = datetime(d.year, d.month, d.day, hh, mm, tzinfo=R.ZONA)
    antes = zernio.a_local(h['programado_para'])
    if nuevo < ahora + timedelta(minutes=HORA_MIN):
        raise ErrorAccion(f'las {hhmm} del {d:%d-%m} ya han pasado o están a menos de {HORA_MIN} minutos; se queda a '
                          f'las {antes:%H:%M}')
    if nuevo == antes:
        return f'Ya salía a las {hhmm}: no cambio nada.'
    if h.get('post_id'):
        zernio.actualizar_post(h['post_id'], cuando=nuevo, dry_run=dry)
    notas = []
    ruta = h.get('manifiesto')
    if ruta and Path(ruta).exists():
        if dry:
            print(f'# manifiesto {Path(ruta).name}: zernio.programado_para → {nuevo.isoformat()}', flush=True)
        else:
            m2 = R.releer(ruta)
            m2.setdefault('zernio', {})['programado_para'] = nuevo.isoformat()
            R.escribir_json(ruta, m2)
    if m.get('recurso_key') and h.get('post_id'):
        try:
            web.registrar_publicacion(h['post_id'], m['video'], m['palabra'], m['recurso_key'], nuevo.isoformat(),
                                      dry_run=dry)
        except Exception as x:  # noqa: BLE001 · el bot no depende de la hora: solo se avisa
            notas.append(f'la web no ha apuntado la hora nueva ({str(x)[:120]})')
    for _, m3 in R.manifiestos():
        p = (m3.get('zernio') or {}).get('programado_para')
        if p and m3.get('video') != m.get('video') and abs((zernio.a_local(p) - nuevo).total_seconds()) <= 120:
            notas.append(f'a esa hora también sale {m3["video"]}')
    h['programado_para'] = nuevo.isoformat()
    otro_dia = '' if d == antes.date() else f'el {fecha_larga(d)} '
    return (f'Hecho: ahora sale {otro_dia}a las {hhmm} (antes, a las {antes:%H:%M}).'
            + ''.join(f'\nOjo: {x}.' for x in notas))


ORDEN = ['fuera', 'hora', 'caption', 'portada']
QUE = {'caption': 'cambiar el caption', 'portada': 'cambiar la portada', 'hora': 'cambiar la hora', 'fuera': 'quitarlo'}


def pasajero(x):
    """¿Un fallo que se arregla solo (red, Zernio 5xx o 429, claude cortado)? Esos se reintentan."""
    if isinstance(x, ErrorAccion):
        return False
    if isinstance(x, zernio.ErrorZernio):
        return x.status >= 500 or x.status == 429
    return isinstance(x, (RuntimeError, OSError, TimeoutError))


def estado_post(h, ahora, dry, fx):
    """(estado, hora, url del Reel) del post ahora mismo. En dry-run, simulado (fx: estado_post)."""
    cuando = zernio.a_local(h['programado_para'])
    if dry or h.get('simulado'):
        return (fx or {}).get('estado_post') or ('scheduled' if cuando > ahora else 'published'), cuando, None
    if not h.get('post_id'):
        return 'desconocido', cuando, None
    p = zernio.post(h['post_id'])
    if p is None:
        return 'borrado', cuando, None
    ig = next((x for x in p.get('platforms') or [] if x.get('platform') == 'instagram'), {})
    return p.get('status'), zernio.cuando_de(p) or cuando, ig.get('platformPostUrl')


def procesar(est, h, msg, ahora, dry, sin_correo, fx=None):
    """Una respuesta del dueño a un aviso: la entiende, la aplica (si llega a tiempo) y le contesta en el hilo."""
    c = C()
    texto = (msg.get('texto') or '').strip()
    ruta = h.get('manifiesto')
    m = R.releer(ruta) if ruta and Path(ruta).exists() else {}
    quien = m.get('video') or h.get('post_id') or '?'
    log(f'{quien}: contesta el dueño: {texto[:80]!r}')
    estado, cuando, url_ig = estado_post(h, ahora, dry, fx)
    lineas, adjuntos, via = [], [], 'tarde'
    pendiente = False
    if h.get('estado') == 'fuera' or estado == 'borrado':
        lineas.append('Ese Reel ya no está programado para hoy (lo quitaste o se borró en Zernio): no he cambiado nada. '
                      f'Está en la cola: lo coloca la próxima tanda (o a mano: python3 -m motor.rutina --cuenta '
                      f'{c.nombre} --programar --solo {m.get("nn") or "NN"}).')
    elif estado in ('published', 'publishing', 'partial') or cuando <= ahora + timedelta(minutes=TARDE_MIN):
        ya = 'ya ha salido' if estado in ('published', 'partial') or cuando <= ahora else 'está saliendo ahora mismo'
        r0 = interpretar(texto)
        era_fuera = bool(r0 and r0[0][:1] == [{'tipo': 'fuera'}])
        lineas.append(f'Tu respuesta ha llegado tarde: el Reel {ya} (a las {cuando:%H:%M})'
                      + (f': {url_ig}' if url_ig else '') + '. No he cambiado nada. '
                      + ('Si no querías que saliera, se quita a mano en Instagram.' if era_fuera
                         else 'Si quieres cambiar algo, hazlo a mano en Instagram.'))
    else:
        r = interpretar(texto)
        respuesta = ''
        if r is None:
            acciones, respuesta = con_claude(h, m, texto, ahora, dry, fx)
            via = 'claude'
        else:
            acciones, via = r
        acciones = sorted(acciones, key=lambda a: ORDEN.index(a['tipo']))   # la hora antes: el resto ya la dice bien
        if not acciones and via == 'ok':
            lineas.append(f'Perfecto: sale tal cual a las {cuando:%H:%M}.')
        for a in acciones:
            try:
                if a['tipo'] == 'fuera':
                    lineas.append(aplicar_fuera(h, m, dry))
                elif a['tipo'] == 'caption':
                    lineas.append(aplicar_caption(h, m, a['caption'], dry))
                elif a['tipo'] == 'portada':
                    lineas.append(aplicar_portada(h, m, a['texto'], dry, adjuntos))
                elif a['tipo'] == 'hora':
                    lineas.append(aplicar_hora(h, m, a['hora'], a.get('dia'), ahora, dry))
            except Exception as x:  # noqa: BLE001
                if pasajero(x):
                    raise
                lineas.append(f'No he podido {QUE[a["tipo"]]}: {x}')
        if respuesta:
            lineas.insert(0, respuesta)
        if not acciones and via == 'claude' and not respuesta:
            lineas.append('No he entendido qué quieres cambiar, así que no he tocado nada. Dímelo con una de estas: '
                          '"fuera", "cambia el caption: …", "cambia la portada: <texto>" o "cámbialo a las 21:00".')
        pendiente = h.get('estado') != 'fuera'
    cuando = zernio.a_local(h['programado_para'])
    if pendiente:
        lineas.append(f'Si quieres cambiar algo más, contesta otra vez antes de las {cuando:%H:%M}.')
    cuerpo = '\n\n'.join(lineas) + '\n'
    asunto = h['asunto'] if h['asunto'].lower().startswith('re:') else f'Re: {h["asunto"]}'
    responde_a = (h.get('ids') or [None])[-1]
    if dry or sin_correo:
        print(f'\n# respuesta en el hilo (In-Reply-To {responde_a}) · entendida por {via}', flush=True)
        correo.enviar(asunto, cuerpo, dry=True, c=c, responde_a=responde_a, adjuntos=adjuntos)
        mid = None
    else:
        mid = correo.enviar(asunto, cuerpo, c=c, responde_a=responde_a, adjuntos=adjuntos)
    if mid:
        h.setdefault('ids', []).append(mid)
    h.setdefault('historial', []).append({'respuesta': msg.get('message_id'), 'via': via, 'texto': texto[:500],
                                          'cuando': datetime.now(R.ZONA).isoformat(timespec='seconds'),
                                          'hecho': [x.splitlines()[0][:200] for x in lineas]})
    return cuerpo


# ── --respuestas ──────────────────────────────────────────────────────────────────────────────────────

def ventana(c):
    """(desde, hasta) en HH:MM: del aviso de la mañana a la última franja + 2 h (respuestas tardías: se contesta)."""
    ultima = max((h for v in c._franjas.values() for h in v), default='20:00')
    hh, mm = map(int, ultima.split(':'))
    fin = min(23 * 60 + 59, hh * 60 + mm + 120)
    return str(c.aviso_manana or '10:00'), f'{fin // 60:02d}:{fin % 60:02d}'


def _simular_hilos(dia):
    hilos = []
    for e in posts_del_dia(dia, True)[0]:
        asunto = f'{C().marca} · hoy a las {e["cuando"]:%H:%M}: {titulo_corto(e["m"], e["caption"])}'
        h = hilo_de(e, dia, asunto, mid_simulado(e))
        h['simulado'] = True
        hilos.append(h)
    return hilos


def respuestas(dry, fixtures=None, leer_bandeja=False, ahora=None, forzar=False, sin_correo=False):
    c = C()
    fx = json.loads(Path(fixtures).read_text(encoding='utf-8')) if fixtures else None
    if fx and not dry:
        raise SystemExit('--fixtures solo vale con --dry-run (las respuestas simuladas nunca tocan Zernio ni el correo)')
    if fx and fx.get('ahora') and ahora is None:
        ahora = zernio.a_local(fx['ahora'])
    ahora = ahora or datetime.now(R.ZONA)
    if c.aviso_manana is None:
        log('publicacion.aviso_manana es null: sin aviso del día no hay respuestas que mirar'); return
    desde, hasta = ventana(c)
    if not dry and not forzar and not (desde <= f'{ahora:%H:%M}' <= hasta):
        return                                    # fuera de su horario: ni se mira el buzón
    with candado(dry):
        est = cargar()
        limite = (ahora.date() - timedelta(days=1)).isoformat()
        hilos = [h for h in est['hilos'] if h.get('dia', '') >= limite and h.get('ids')
                 and zernio.a_local(h['programado_para']) + timedelta(hours=12) > ahora]
        if fx:
            dia = date.fromisoformat(fx['dia']) if fx.get('dia') else ahora.date()
            hilos = [h for h in hilos if h['dia'] == dia.isoformat()] or _simular_hilos(dia)
            if not hilos:
                log(f'dry-run: el {dia} no hay nada que avisar, así que no hay hilos'); return
            print(f'# dry-run con {fixtures}: {len(fx.get("respuestas") or [])} respuestas simuladas contra '
                  + ', '.join(f'{h["video"] or h["post_id"]} ({zernio.a_local(h["programado_para"]):%H:%M}, '
                              f'hilo {h["ids"][0]})' for h in hilos), flush=True)
            for i, r in enumerate(fx.get('respuestas') or [], 1):
                base = next((h for h in hilos if r.get('video') and h.get('video') == r['video']), hilos[0])
                h = copy.deepcopy(base)                 # cada respuesta, sola contra el hilo tal como quedó el aviso
                msg = {'message_id': r.get('message_id') or f'<prueba-{i}@local>', 'hilo': h['ids'][-1],
                       'texto': correo.limpiar(r.get('texto') or '')}
                cuando = zernio.a_local(r['ahora']) if r.get('ahora') else ahora
                print(f'\n\n######## prueba {i} · {cuando:%d-%m %H:%M} · el dueño contesta: {msg["texto"][:100]!r}',
                      flush=True)
                procesar(est, h, msg, cuando, True, True, r)
            return
        if not hilos:
            log('ningún aviso abierto'); return
        ids = [i for h in hilos for i in h['ids']]
        if dry and not leer_bandeja:
            cmd = correo.comando_leer(c, ids, 3)
            log('dry-run: no leo el buzón (con --leer-bandeja lo lee, solo lectura). Leería: '
                + (shlex.join(cmd) if cmd else f'IMAP de la cuenta, hilos {", ".join(ids)}'))
            return
        try:
            mensajes = correo.leer_respuestas(ids, dias=3, c=c)
        except Exception as x:  # noqa: BLE001 · el buzón caído no rompe nada: la siguiente pasada lo vuelve a mirar
            log(f'no he podido leer las respuestas: {x}'); return
        por_id = {i: h for h in hilos for i in h['ids']}
        nuevas = [x for x in mensajes if x['message_id'] not in est['vistos'] and x.get('hilo') in por_id]
        if not nuevas:
            log(f'sin respuestas nuevas ({len(hilos)} avisos abiertos)'); return
        for msg in sorted(nuevas, key=lambda x: x.get('fecha') or ''):
            h = por_id[msg['hilo']]
            try:
                procesar(est, h, msg, datetime.now(R.ZONA), dry, sin_correo)
            except Exception as x:  # noqa: BLE001 · pasajero: se reintenta en la siguiente pasada (un solo aviso)
                n = est['fallidos'].get(msg['message_id'], 0) + 1
                est['fallidos'][msg['message_id']] = n
                log(f'{h.get("video")}: no he podido aplicar la respuesta ({n}/{REINTENTOS}): {x}')
                if not dry and (n == 1 or n >= REINTENTOS):
                    cuerpo = (f'No he podido aplicar lo que me pides: {str(x)[:300]}\n\n'
                              + ('Lo reintento solo en la siguiente pasada; si sale, te llega aquí lo que he hecho.'
                                 if n < REINTENTOS else 'Lo he intentado varias veces y lo dejo: hazlo a mano en Zernio '
                                 'o vuelve a contestarme.') + '\n')
                    try:
                        mid = correo.enviar(f'Re: {h["asunto"]}', cuerpo, c=c, responde_a=h['ids'][-1])
                        if mid:
                            h['ids'].append(mid)
                    except RuntimeError as y:
                        log(f'tampoco he podido avisar: {y}')
                if n >= REINTENTOS:
                    est['vistos'].append(msg['message_id'])
                guardar(est, dry)
                continue
            est['vistos'].append(msg['message_id'])
            est['fallidos'].pop(msg['message_id'], None)
            guardar(est, dry)
            espejo(h, dry)
