#!/usr/bin/env python3
"""LA RUTINA DE LA FÁBRICA (común a todas las cuentas; 4-nov-2026). Corre sola en el Mac
(launchd en Mac, Programador de tareas en Windows: motor/plist.py), no en la nube. Todo lo de la cuenta sale de cuentas/<nombre>/cuenta.yaml (motor/cuenta.py).

    python3 -m motor.rutina --cuenta ejemplo --semana [--dry-run]

  --semana      el día de la tanda (publicacion.tanda). Todo, en este orden:
                  1 preflight (motor/preflight.py: disco de datos, enchufado, plantilla, venvs, claude, claves, correo,
                    stock y que ningún personaje, voz ni secreto esté dentro del repo)
                  2 regla del ritmo (desde publicacion.ritmo.desde_semana: ¿1 o 2 al día? motor/ritmo.py)
                  3 magnet + caption + portada de los finales que aún no los tengan
                  4 programar en Zernio la SEMANA SIGUIENTE (del día después de la tanda a la tanda siguiente) con lo
                    que ya está listo, sin pisar las franjas ocupadas
                  5 si el stock baja de guiones.stock_minimo_semanas: radar → escribir → revisar (radar.radar,
                    guiones.escribir, guiones.revisar); solo los aprobados entran en el stock. Si fallan, sigue con el
                    stock y avisa
                  6 producir la tanda que se publicará la semana de después (N+1): elegir → video.py
                  7 magnet + caption + portada de lo producido
                  8 correo resumen («Fábrica · <marca>», motor/correo.py) y bitácora (rutas.bitacora_vault, si la hay)
  --diario      correo de lo publicado hoy (publicacion.aviso_diario): GET de los posts publicados del día en Zernio,
                con el enlace al Reel, la palabra y los leads nuevos por recurso si el embudo los cuenta
                (embudo.recuento). Solo lee; nunca lleva emails de leads.
  --aviso-dia   el aviso del día con veto por correo (publicacion.aviso_manana, 10:00 por defecto; motor/avisos.py): un
                correo por cada Reel programado hoy en Zernio con la hora, el enlace al vídeo, la PALABRA y la guía que
                reciben al comentarla, el caption tal cual y la portada. Si el dueño no contesta, sale tal cual. Con
                --dia AAAA-MM-DD, otro día; con --forzar, aunque ya se mandara.
  --respuestas  cada publicacion.respuestas_cada_min (15) entre el aviso y la última franja + 2 h: lee lo que el dueño
                contesta a esos correos y lo aplica ANTES de la hora («fuera», «cambia el caption: …», «cambia la
                portada: …», «cámbialo a las 21:00» o en sus palabras, con un claude -p que solo elige entre esas
                acciones) y le contesta en el mismo hilo. Con --fixtures <json> lee respuestas simuladas en vez del
                buzón (pruebas); --ahora "AAAA-MM-DD HH:MM" simula la hora (solo con --dry-run).
  --videos      solo producir (con --solo NN,MM: esos guiones; sin --solo: la tanda que toca)
  --magnets     solo magnet + caption (motor/contenido.py) y su página en la web (POST /api/recursos)
  --textos      las respuestas del bot propias de cada vídeo (embudo.textos_por_video, motor/textos_video.py) sobre
                magnets ya hechos, y el recurso otra vez a la web (upsert: el código no cambia). Sin --solo, los que aún
                no las tienen. Con --web-dry-run las escribe de verdad pero enseña el POST a la web sin mandarlo.
  --graficos    mete de 2 a 4 gráficos (bloques ```grafico) en magnets YA escritos, sin tocar el texto (motor/graficos.py):
                un claude -p los inserta, la puerta comprueba que el texto no ha cambiado, verificar-magnet.mjs y el revisor
                de cifras de los gráficos; si pasa, el recurso otra vez a la web (upsert: el código no cambia). Necesita
                --solo NN,MM; con --forzar rehace los que ya tienen; con --web-dry-run enseña el POST sin mandarlo.
  --portadas    solo portadas (miniaturas/portada.py --cuenta, estilo portada.estilo, --texto el de contenido.py)
  --programar   solo programar en Zernio (y POST /api/publicaciones en la web)
  --guiones     solo pedir guiones nuevos (radar → escribir → revisar) si el stock está bajo (con --forzar, aunque no lo esté)
  --retomar NN  sigue la producción a medias del vídeo NN desde su última fase OK, y después su magnet y su portada
  --estado      cómo está todo (sin llamar a nada ni escribir nada)

  --rehacer     con --videos --solo NN: rehace con el motor de hoy un vídeo que ya tiene final o manifiesto (publicado o
                programado), en <datos>/<hoy>/NN-rehecho/; el MP4 y su lado a lado se quedan ahí y no se toca el final,
                el manifiesto ni Zernio (19-nov-2026). Con --cambiar, el rehecho OK pasa a ser el final y se cambia el
                vídeo de su post de Zernio si aún no ha salido (caption, hora y portada se quedan); los rehechos van de
                videos_a_la_vez en videos_a_la_vez
  --solo NN,MM  limita cualquier modo a esos vídeos. Con --programar los pone en orden de número en las franjas
                libres desde la semana siguiente, aunque pasen de una semana.
  --dry-run     imprime lo que haría: preflight, payloads de Zernio y de la web, órdenes de vídeo y portadas, el
                correo. No llama a ninguna API, ni a claude, ni renderiza, ni escribe nada.
  --sin-correo  no manda el correo (el texto sale por pantalla). --correo lo manda también fuera de --semana/--diario.

Estado: los manifiestos de rutas.manifiestos (uno por vídeo: final, palabra, magnet, portada, caption, post de Zernio)
y <rutas.datos>/rutina.json (calendario del ritmo por semana, el ritmo vigente e historial de la regla). La producción
de cada vídeo guarda su estado en <rutas.datos>/<fecha>/<NN>/. Estructura: lock con caducidad, sin reposo (motor/plataforma.py), preflight, bitácora y aviso por correo; los
`claude -p` van por motor/claude_headless.py (espera al límite y relevo).
"""
import argparse
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

MOTOR = Path(__file__).resolve().parent
RAIZ = MOTOR.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import correo  # noqa: E402
from motor import cuenta as _cuenta  # noqa: E402
from motor import alarma  # noqa: E402
from motor import elegir  # noqa: E402
from motor import preflight as _preflight  # noqa: E402
from motor import ritmo  # noqa: E402
from motor import web  # noqa: E402
from motor import zernio  # noqa: E402
from motor import plataforma  # noqa: E402

HOME = Path.home()
LOCK_HORAS = 20            # la tanda entera ronda las 8-10 h de voces y render, más las esperas al límite del plan
PY = plataforma.python()   # el de numpy y Pillow (motor y miniaturas)
PORTADA = RAIZ / 'miniaturas' / 'portada.py'
ESTADOS_LISTOS = ('contenido_ok', 'recurso_publicado')
SIN_PROGRAMAR = ('final', 'contenido_ok', 'recurso_publicado', 'aplazado')

# lo de la cuenta: lo pone configurar() en main() (o quien importe este módulo) desde cuenta.yaml
C = None                   # la Cuenta
CFG = {}                   # lo que la rutina mira de la cuenta, con el ritmo vigente (por_dia) del estado
ZONA = None                # ZoneInfo de publicacion.zona
FABRICA = FINALES = MANIFIESTOS = GUIONES = ESTADO = LOCK = BITACORA_VAULT = None
RETOMAS_AUTO = 2
MARCA = ''


def configurar(c):
    """Pone los globales de la rutina con la cuenta. El ritmo vigente (por_dia) es el del estado si lo cambió la regla
    y cuenta.yaml no se ha tocado desde entonces; si alguien cambia publicacion.por_dia a mano, manda el yaml."""
    global C, CFG, ZONA, FABRICA, FINALES, MANIFIESTOS, GUIONES, ESTADO, LOCK, BITACORA_VAULT, RETOMAS_AUTO, MARCA
    C = _cuenta.usar(c)
    ZONA = ZoneInfo(c.zona)
    FABRICA = c.ruta('datos')
    FINALES = c.ruta('finales')
    MANIFIESTOS = c.ruta('manifiestos')
    GUIONES = c.ruta('guiones')
    ESTADO = FABRICA / 'rutina.json'
    LOCK = FABRICA / '.rutina.lock'
    BITACORA_VAULT = c.ruta('bitacora_vault') if c.tiene_ruta('bitacora_vault') else None
    RETOMAS_AUTO = c.retomas_auto
    MARCA = c.marca
    CFG = {'por_dia': c.por_dia, 'margen_horas': c.margen_horas, 'saltar': list(c.saltar),
           'videos_a_la_vez': c.videos_a_la_vez, 'stock_minimo_semanas': c.stock_minimo_semanas,
           'intentos_contenido': c.intentos_contenido, 'modelos': dict(c.modelos), **ritmo.cfg_de(c),
           'divulgativos_en_reserva': getattr(c, 'divulgativos_en_reserva', False),
           'reserva_minima': getattr(c, 'reserva_minima', 7)}
    CFG['por_dia'] = por_dia_vigente(cargar_estado())
    return c


def por_dia_vigente(est):
    """El ritmo de ahora: el que dejó la regla en el estado (si cuenta.yaml sigue con el mismo por_dia que entonces)
    o el de cuenta.yaml."""
    r = ((est or {}).get('ritmo') or {}).get('por_dia')
    if isinstance(r, dict) and r.get('yaml') == C.por_dia and r.get('valor'):
        return int(r['valor'])
    return int(C.por_dia)

ENV = dict(os.environ)
ENV = plataforma.con_path(ENV)


DIAS = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']
DIAS_LARGOS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']


def cuando_txt(t, fmt='%d-%m %H:%M'):
    """«jue 05-11 20:00»: el día de la semana en español, sin depender del locale del Mac."""
    return f'{DIAS[t.weekday()]} {t.strftime(fmt)}'


def log(*a):
    print(datetime.now().strftime('%Y-%m-%d %H:%M'), *a, flush=True)


def sh(cmd, timeout=600, **kw):
    try:
        p = subprocess.run(plataforma.orden(cmd, ENV) if isinstance(cmd, list) else cmd, capture_output=True, text=True,
                           timeout=timeout, env=ENV, cwd=str(RAIZ), **kw)
    except FileNotFoundError as x:            # sin el programa en el PATH: que lo diga el preflight, no un traceback
        return 127, '', str(x)
    except subprocess.TimeoutExpired:
        return 124, '', f'timeout ({timeout}s)'
    return p.returncode, p.stdout or '', p.stderr or ''


# ── Estado y manifiestos ─────────────────────────────────────────────────────────────────────────────

def leer_json(ruta, defecto=None):
    try:
        return json.loads(Path(ruta).read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return defecto


def escribir_json(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + '.tmp')
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(ruta)


def cargar_estado():
    return leer_json(ESTADO, None) or {'calendario': {}, 'ritmo': {'historial': []}, 'corridas': []}


def manifiestos(solo=None):
    """[(ruta, manifiesto)] en orden de número; con solo, solo esos NN."""
    out = []
    for f in sorted(MANIFIESTOS.glob('[0-9][0-9]-*.json')):
        m = leer_json(f)
        if not isinstance(m, dict) or not m.get('nn'):
            continue
        if solo is not None and m['nn'] not in solo:
            continue
        out.append((f, m))
    return out


def releer(ruta):
    return leer_json(ruta, {})


def actualizar(ruta, **campos):
    m = releer(ruta)
    m.update(campos)
    escribir_json(ruta, m)
    return m


def caption_de(m):
    c = (m.get('contenido') or {}).get('caption') or m.get('caption')
    return c if c and Path(c).is_file() else None


def grupo_de(m, G):
    try:
        n = int(m.get('nn'))
    except (TypeError, ValueError):
        return None
    return G.get(n) if n else None


def url_magnet(m):
    if m.get('url'):
        return m['url']
    if m.get('codigo') and m.get('palabra'):
        return web.url_guia(m['codigo'])
    return None


# ── Informe (correo y bitácora) ──────────────────────────────────────────────────────────────────────

class Informe:
    def __init__(self, modo, dry):
        self.modo, self.dry = modo, dry
        self.inicio = datetime.now()
        self.programados, self.producidos, self.cuarentena, self.errores = [], [], [], []
        self.magnets, self.aplazados, self.portadas, self.avisos = [], [], [], []
        self.ritmo = None
        self.stock = None
        self.huecos = []        # franjas de los próximos días sin Reel en Zernio (motor/alarma.py)
        self.vacias = []        # franjas de la semana que programa esta corrida que se han quedado sin vídeo

    def aviso(self, texto):
        log('AVISO:', texto)
        if texto not in self.avisos:
            self.avisos.append(texto)

    def texto(self):
        L = [f'La fábrica de {MARCA} · {self.modo} · {self.inicio:%d-%m-%Y %H:%M}'
             + (' (DRY-RUN: no se ha hecho nada)' if self.dry else ''), '']
        a_mano = C.etiqueta_ia == 'manual'
        if self.huecos:
            # lo primero del correo: un hueco es un día sin Reel (11-nov-2026: iba al pie y nadie lo vio)
            L.append(f'⚠️ SIN VÍDEO: {len(self.huecos)} franja(s) de los próximos {alarma.DIAS_TANDA} días no tienen ningún '
                     'Reel programado:')
            L += [f'  - {cuando_txt(t)}' for t in self.huecos]
            L.append('  Hay que retomar los de cuarentena, arreglar los aplazados o producir más (--estado lo enseña).')
            L.append('')
        if self.programados:
            L.append(f'PROGRAMADOS EN INSTAGRAM ({len(self.programados)}):')
            for v, cuando, url in self.programados:
                L.append(f'  {cuando_txt(cuando)} · {v}' + (f' · {url}' if url and url.startswith('(') else f' · magnet {url}' if url else ' · sin magnet')
                         + (' · etiqueta IA a mano' if a_mano else ''))
            if a_mano:
                L.append('  Zernio no expone la etiqueta de IA de Instagram: ponla a mano en cada Reel en cuanto salga '
                         '(sin ella Instagram puede frenar la recomendación a no seguidores).')
            L.append('')
        if self.producidos:
            L.append(f'PRODUCIDOS ({len(self.producidos)}): ' + ', '.join(self.producidos)); L.append('')
        if self.magnets:
            L.append(f'MAGNETS OK ({len(self.magnets)}):')
            L += [f'  {v} · {url or "(sin publicar en la web)"}' for v, url in self.magnets]; L.append('')
        if self.portadas:
            L.append(f'PORTADAS ({len(self.portadas)}): ' + ', '.join(self.portadas)); L.append('')
        if self.cuarentena:
            L.append('EN CUARENTENA (no se publican; motivo en CUARENTENA.md):')
            L += [f'  {v}: {mot}' for v, mot in self.cuarentena]; L.append('')
        if self.aplazados:
            L.append('APLAZADOS (el magnet no pasó la puerta; su hueco lo ocupa otro):')
            L += [f'  {v}: {mot}' for v, mot in self.aplazados]; L.append('')
        if self.errores:
            L.append(f'ERRORES (se retoman con --retomar NN; solos, como mucho {RETOMAS_AUTO} tandas):')
            L += [f'  {v}: {mot}' for v, mot in self.errores]; L.append('')
        if self.ritmo:
            L.append(f'RITMO: {self.ritmo}'); L.append('')
        if self.stock:
            L.append(f'STOCK: {self.stock}'); L.append('')
        if self.avisos:
            L.append('AVISOS:'); L += [f'  - {a}' for a in self.avisos]; L.append('')
        L.append(f'Duración: {round((datetime.now() - self.inicio).total_seconds() / 60)} min.'
                 + ('' if self.grave() else ' No hace falta contestar: es solo para que lo sepas.'))
        return '\n'.join(L) + '\n'

    def grave(self):
        """Lo que no puede quedarse en un correo más: va con ⚠️ en el asunto (motor/alarma.py)."""
        return bool(self.huecos or self.cuarentena or self.errores)

    def asunto(self):
        partes = [f'{len(self.programados)} programados'] if self.programados else []
        if self.producidos or self.modo in ('semana', 'videos'): partes.append(f'{len(self.producidos)} producidos')
        if self.cuarentena: partes.append(f'{len(self.cuarentena)} en cuarentena')
        if self.errores: partes.append(f'{len(self.errores)} con error')
        base = f'{MARCA} · fábrica del {self.inicio:%d-%m}: ' + (', '.join(partes) or self.modo)
        if self.huecos:
            dias = len({t.date() for t in self.huecos})
            return f'⚠️ {dias} día{"s" if dias != 1 else ""} sin vídeo · ' + base
        return ('⚠️ ' + base) if self.grave() else base

    def linea(self):
        """Línea de bitácora para el vault: sin emails, ids, códigos ni URLs de magnets."""
        p = self.programados
        tramo = f' ({p[0][1]:%d-%m} → {p[-1][1]:%d-%m})' if p else ''
        return (f'{self.inicio:%Y-%m-%d} · {self.modo} · {len(p)} programados{tramo} · {len(self.producidos)} producidos'
                f' · {len(self.magnets)} magnets · {len(self.cuarentena)} cuarentena · {len(self.aplazados)} aplazados'
                f' · {len(self.errores)} errores' + (f' · ritmo: {self.ritmo}' if self.ritmo else '')
                + f' · {round((datetime.now() - self.inicio).total_seconds() / 60)} min')


def enviar(asunto, cuerpo, dry=False, sin_correo=False):
    """Por motor/correo.py (puente o SMTP del env de la cuenta), con remitente «Fábrica · <marca>»."""
    if dry or sin_correo:
        log('[correo sin mandar]', f'De: {correo.remitente(C)} · Asunto: {asunto}')
        print('\n' + cuerpo, flush=True)
        return None
    return correo.enviar(asunto, cuerpo, c=C)


NOTA_NUEVA = """---
type: registro
created: {hoy}
last_updated: {hoy}
tags: [operaciones, fabrica, bitacora, automatizacion]
status: activo
---

# Bitácora de la fábrica

> Una línea por corrida de la fábrica de {marca} (`fabrica-reels`, `python3 -m motor.rutina --cuenta {nombre}`): cuántos Reels programó y para qué días, cuántos vídeos produjo y qué quedó en cuarentena o aplazado. La escribe la rutina sola; sin emails, ids ni códigos de magnets. El detalle de cada corrida va en el correo de la tanda.

## Corridas

"""


def bitacora(linea, dry=False):
    """Una línea en el log local y otra en la nota del vault, con commit de esa ruta sola (nunca arrastra el resto
    del diff del vault). No hace push."""
    if dry:
        log('[bitácora sin escribir]', linea); return
    try:
        logs = C.ruta('logs')
        logs.mkdir(parents=True, exist_ok=True)
        with open(logs / 'bitacora.log', 'a', encoding='utf-8') as f:
            f.write(linea + '\n')
    except OSError:
        pass
    if BITACORA_VAULT is None:
        return
    try:
        hoy = f'{date.today():%Y-%m-%d}'
        t = BITACORA_VAULT.read_text(encoding='utf-8') if BITACORA_VAULT.exists() else \
            NOTA_NUEVA.format(hoy=hoy, marca=MARCA, nombre=C.nombre)
        t = re.sub(r'^last_updated: .*$', f'last_updated: {hoy}', t, count=1, flags=re.M)
        BITACORA_VAULT.parent.mkdir(parents=True, exist_ok=True)
        BITACORA_VAULT.write_text(t.rstrip() + '\n' + f'- {linea}\n', encoding='utf-8')
        vault = BITACORA_VAULT.parents[1]
        rel = str(BITACORA_VAULT.relative_to(vault))
        sh(['git', '-C', str(vault), 'add', '--', rel], timeout=60)
        rc, _, _ = sh(['git', '-C', str(vault), 'diff', '--cached', '--quiet', '--', rel], timeout=60)
        if rc == 1:
            sh(['git', '-C', str(vault), 'commit', '-q', '-m', f'Bitácora de la fábrica: {hoy}', '--', rel], timeout=60)
    except Exception as x:  # noqa: BLE001 · la bitácora nunca tumba la rutina
        log(f'no pude escribir la bitácora del vault: {x}')


# ── Preflight (motor/preflight.py) ───────────────────────────────────────────────────────────────────

def preflight(modos):
    """Devuelve (fallos, avisos) para estos modos. Lo comprueba motor/preflight.py con la cuenta."""
    return _preflight.comprobar(C, modos, por_dia=int(CFG.get('por_dia', 1)))


# ── Franjas ──────────────────────────────────────────────────────────────────────────────────────────

def franjas_de(por_dia, cfg=None):  # noqa: ARG001
    return C.franjas(por_dia)


def semana_objetivo(hoy):
    """La semana que programa la corrida de hoy: del día siguiente a la última tanda (hoy si hoy es día de tanda) al
    día de la tanda siguiente. Si launchd la lanza tarde (al día siguiente), es la misma semana. Con la tanda en
    miércoles: de jueves a miércoles. Devuelve (primer día, último día)."""
    ancla = hoy - timedelta(days=(hoy.weekday() - C.tanda_weekday) % 7)
    return ancla + timedelta(days=1), ancla + timedelta(days=7)


def jueves_de(dia):
    """El primer día (el de después de la tanda; jueves con la tanda en miércoles) de la semana de publicación de ese día."""
    return dia - timedelta(days=(dia.weekday() - (C.tanda_weekday + 1) % 7) % 7)


def por_dia_en(dia, est, cfg=None):
    """El ritmo de la semana de publicación de ese día: el del calendario o, si no está, el vigente."""
    cfg = cfg or CFG
    return int((est.get('calendario') or {}).get(jueves_de(dia).isoformat(), cfg.get('por_dia', 1)))


def huecos_libres(desde, hasta, n, ocupadas, est, ahora=None, cfg=None):
    """Hasta n franjas libres (datetime en la zona de la cuenta) desde el día `desde` hasta `hasta` (incluido; None = sin tope),
    con el ritmo de cada semana, sin las que ya pasaron (ahora + margen) ni las ocupadas (±2 min)."""
    cfg = cfg or CFG
    ahora = ahora or datetime.now(ZONA)
    margen = timedelta(hours=float(cfg.get('margen_horas', 2)))
    out, dia = [], desde
    while len(out) < n and (hasta is None or dia <= hasta) and dia <= desde + timedelta(days=120):
        for hhmm in franjas_de(por_dia_en(dia, est, cfg), cfg):
            h, mi = map(int, hhmm.split(':'))
            t = datetime(dia.year, dia.month, dia.day, h, mi, tzinfo=ZONA)
            if t < ahora + margen or any(abs((t - o).total_seconds()) <= 120 for o in ocupadas):
                continue
            out.append(t)
            if len(out) == n:
                break
        dia += timedelta(days=1)
    return out


def ocupadas_de(desde, hasta, dry, env=None):
    """Franjas ya ocupadas: las de los manifiestos y, de verdad, las de la cuenta en Zernio (lo programado a mano)."""
    horas = []
    for _, m in manifiestos():
        z = m.get('zernio') or {}
        # la de un post sin confirmar (zernio.pendiente) también: puede que ese post exista y no se le da a otro
        for p in (z.get('programado_para'), (z.get('pendiente') or {}).get('programado_para')):
            if p:
                try:
                    horas.append(zernio.a_madrid(p))
                except ValueError:
                    pass
    if not dry:
        c = zernio.cuenta(env=env)
        ini = datetime(desde.year, desde.month, desde.day, tzinfo=ZONA)
        fin = datetime(hasta.year, hasta.month, hasta.day, 23, 59, tzinfo=ZONA)
        horas += zernio.programados(c['accountId'], ini, fin, env=env)
    return horas


# ── Magnets (contenido.py + web) ─────────────────────────────────────────────────────────────────────

def dir_contenido(m):
    return Path((m.get('contenido') or {}).get('dir') or FABRICA / 'contenido' / m['video'])


def magnets(inf, dry, solo=None):
    """Magnet + caption + texto de portada de los finales con palabra que aún no los tienen, y su página en la web.
    Un aplazado se reintenta hasta produccion.intentos_contenido veces (una por tanda)."""
    from motor import contenido
    modelos = CFG.get('modelos', {})
    contenido.MODELO_ESCRITOR = modelos.get('escritor', contenido.MODELO_ESCRITOR)
    contenido.MODELO_REVISOR = modelos.get('revisor', contenido.MODELO_REVISOR)
    max_intentos = int(CFG.get('intentos_contenido', 2))
    for ruta, m in manifiestos(solo):
        if not m.get('palabra') or not m.get('final'):
            continue
        estado = m.get('estado')
        if estado == 'contenido_ok' and not dry:          # escrito pero sin página en la web: se reintenta solo eso
            publicar_recurso(ruta, inf, dry)
            continue
        intentos = int(m.get('intentos_contenido', 0))
        if estado == 'aplazado' and intentos >= max_intentos and solo is None:
            continue
        if estado not in ('final', 'aplazado'):
            continue
        if not Path(m['final']).exists():
            inf.aviso(f'{m["video"]}: el manifiesto dice final pero no está {m["final"]}'); continue
        d = dir_contenido(m)
        nn, slug = m['video'].split('-', 1)
        if dry:
            print(f'$ contenido.preparar({m["guion"]}, {nn}, {slug}, {d}, palabra={m["palabra"]}, manifiesto={ruta})'
                  f'   # magnet ({contenido.MODELO_ESCRITOR}) + caption + verificador + revisor ({contenido.MODELO_REVISOR})')
            print(f'$ web.publicar_desde_manifiesto({ruta})   # POST {web.base_web()}/api/recursos (key {m.get("recurso_key")})')
            continue
        actualizar(ruta, intentos_contenido=intentos + 1)
        log(f'{m["video"]}: magnet y caption (intento {intentos + 1})')
        try:
            r = contenido.preparar(m['guion'], nn, slug, d, palabra=m['palabra'], manifiesto=ruta)
        except Exception as x:  # noqa: BLE001
            inf.errores.append((m['video'], f'contenido.py se cayó: {str(x)[:300]}')); continue
        if r.get('estado') == 'contenido_ok':
            publicar_recurso(ruta, inf, dry)
            for a in r.get('avisos') or []:
                log(f'{m["video"]}: aviso del revisor: {str(a)[:200]}')
        else:
            inf.aplazados.append((m['video'], (r.get('motivo') or '')[:300]))


def publicar_recurso(ruta, inf, dry):
    m = releer(ruta)
    try:
        r = web.publicar_desde_manifiesto(ruta, dry_run=dry)
        inf.magnets.append((m['video'], r.get('url') if not dry else web.url_guia('<codigo>')))
        if r.get('aviso'):
            inf.aviso(f'{m["video"]}: la web dice: {r["aviso"]}')
        return True
    except Exception as x:  # noqa: BLE001 · la web caída no para la rutina: se reintenta al programar
        inf.aviso(f'{m["video"]}: no he podido publicar el magnet en la web ({str(x)[:200]}); se reintenta al programar')
        return False


def textos_videos(inf, dry, solo=None, web_dry=False):
    """--textos: las respuestas del bot de cada vídeo (motor/textos_video.py) sobre magnets ya hechos y, si su recurso
    ya estaba en la web, otra vez a la web con ellas (POST /api/recursos, upsert por key: el código no cambia)."""
    from motor import textos_video
    if not C.textos_por_video:
        inf.aviso('--textos: embudo.textos_por_video es false en cuenta.yaml; los vídeos usan los textos de la cuenta')
        return
    textos_video.MODELO = CFG.get('modelos', {}).get('escritor', textos_video.MODELO)
    for ruta, m in manifiestos(solo):
        mag = (m.get('contenido') or {}).get('magnet')
        if not m.get('palabra') or not mag or not Path(mag).exists():
            if solo is not None:
                inf.aviso(f'{m["video"]}: sin palabra o sin magnet.md: no hay textos que escribir')
            continue
        if solo is None and m.get('textos'):
            continue                                       # sin --solo, solo los que aún no los tienen
        en_web = bool(m.get('url')) or m.get('estado') in ('recurso_publicado', 'programado', 'publicado')
        if dry:
            print(f'$ textos_video.desde_manifiesto({ruta})   # {textos_video.MODELO}, prompts/textos-video.md')
            if en_web:
                print(f'$ web.publicar_desde_manifiesto({ruta})   # POST {web.base_web()}/api/recursos con textos')
            continue
        r = textos_video.desde_manifiesto(ruta, modelo=textos_video.MODELO)
        if r['estado'] != 'ok':
            inf.aviso(f'{m["video"]}: sus textos no pasan el verificador; usa los de la cuenta '
                      f'({"; ".join(r["fallos"])[:200]})')
        if en_web:
            if web_dry:
                web.publicar_desde_manifiesto(ruta, dry_run=True)
            else:
                publicar_recurso(ruta, inf, False)


def graficos_videos(inf, dry, solo, web_dry=False, forzar=False):
    """--graficos: gráficos en los magnets ya escritos de --solo (motor/graficos.py) y el recurso otra vez a la web."""
    from motor import contenido, graficos
    modelos = CFG.get('modelos', {})
    contenido.MODELO_ESCRITOR = modelos.get('escritor', contenido.MODELO_ESCRITOR)
    contenido.MODELO_REVISOR = modelos.get('revisor', contenido.MODELO_REVISOR)
    for ruta, m in manifiestos(solo):
        if m.get('estado') in ('final', 'aplazado', 'cuarentena'):
            inf.aviso(f'{m["video"]}: su magnet aún no está hecho (estado {m.get("estado")}); primero --magnets')
            continue
        try:
            r = graficos.insertar(ruta, dry=dry, web_dry=web_dry, forzar=forzar)
        except Exception as x:  # noqa: BLE001
            inf.errores.append((m['video'], f'graficos.py se cayó: {str(x)[:300]}')); continue
        if r['estado'] == 'ok':
            inf.magnets.append((m['video'], (r.get('url') or url_magnet(m) or '') + f' · {r["graficos"]} gráficos'))
            for a in r.get('avisos') or []:
                log(f'{m["video"]}: aviso de los gráficos: {str(a)[:200]}')
        elif r['estado'] == 'ya':
            log(f'{m["video"]}: ya lleva {r["graficos"]} gráficos (con --forzar se rehacen)')
        elif r['estado'] != 'dry-run':
            inf.aviso(f'{m["video"]}: sin gráficos nuevos: {r.get("motivo")}')


# ── Portadas ─────────────────────────────────────────────────────────────────────────────────────────

def estilo_elegido():
    """(estilo, provisional): portada.estilo de cuenta.yaml; provisional si no está puesto o lleva provisional: true."""
    return C.estilo_portada, C.portada_provisional


def orden_portada(m, salida, texto=None, estilo=None):
    """miniaturas/portada.py --cuenta <nombre> <proyecto | guion> --estilo --salida [--texto] [--palabra] (miniaturas/LEEME.md)."""
    estilo = estilo or estilo_elegido()[0]
    entrada = m.get('proyecto') if m.get('proyecto') and Path(m['proyecto']).is_dir() else m.get('guion')
    cmd = [PY, str(PORTADA), '--cuenta', C.nombre, str(entrada), '--estilo', estilo, '--salida', str(salida)]
    if texto:
        cmd += ['--texto', texto]
    if m.get('palabra'):
        cmd += ['--palabra', m['palabra']]
    return cmd


def hacer_portada(m, salida, texto=None, estilo=None):
    """Hace la portada y devuelve (ok, motivo). La deja en `salida`."""
    cmd = orden_portada(m, salida, texto, estilo)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    rc, out, err = sh(cmd, timeout=900)
    res = None
    for l in reversed(out.strip().splitlines()):
        try:
            res = json.loads(l); break
        except json.JSONDecodeError:
            continue
    if rc == 0 and res and res.get('ok') and Path(salida).exists():
        return True, None
    return False, str((res or {}).get('fallos') or (err or out).strip()[-200:])[:300]


def portadas(inf, dry, solo=None):
    """La portada de cada final listo con miniaturas/portada.py --cuenta, el estilo de la cuenta y, como texto, el
    portada_texto que escribió el prompt del caption (el que da ganas de tocar). Sin portada, Zernio usa el fotograma
    de 1,5 s."""
    estilo, provisional = estilo_elegido()
    if provisional:
        inf.aviso(f'las portadas van con el estilo {estilo} provisional (portada.estilo de cuenta.yaml aún sin elegir)')
    if not PORTADA.exists():
        inf.aviso(f'no está {PORTADA.relative_to(RAIZ)}: los Reels salen sin portada (fotograma de 1,5 s)')
        if not dry:
            return
    for ruta, m in manifiestos(solo):
        if not m.get('final') or m.get('estado') in ('programado', 'publicado', 'cuarentena') or (m.get('zernio') or {}).get('post_id'):
            continue
        if m.get('portada') and Path(m['portada']).exists() and solo is None:
            continue
        if m.get('palabra') and m.get('estado') not in ESTADOS_LISTOS and not dry:
            continue                                   # sin magnet OK no se programa: la portada espera
        texto = (m.get('contenido') or {}).get('portada_texto')
        salida = dir_contenido(m) / 'portada.jpg'
        cmd = orden_portada(m, salida, texto, estilo)
        if dry:
            print('$ ' + shlex.join(cmd if texto or not m.get('palabra') else cmd + ['--texto', '<portada_texto del caption>']))
            continue
        log(f'{m["video"]}: portada (estilo {estilo})')
        ok, motivo = hacer_portada(m, salida, texto, estilo)
        if ok:
            actualizar(ruta, portada=str(salida), portada_estilo=estilo)
            inf.portadas.append(m['video'])
        else:
            inf.aviso(f'{m["video"]}: la portada no pasa ({str(motivo)[:200]}); se publica con el fotograma de 1,5 s')


# ── Programar ────────────────────────────────────────────────────────────────────────────────────────

def listo(m, dry, solo=False):
    """(sí/no, motivo) para programarlo. Los de reserva (motor/reserva.py) solo salen pidiéndolos con --solo."""
    if not m.get('final') or not Path(m['final']).exists():
        return False, 'no está el MP4 final'
    if (m.get('zernio') or {}).get('post_id') or m.get('estado') in ('programado', 'publicado'):
        return False, 'ya está programado'
    if (m.get('zernio') or {}).get('pendiente'):
        return False, 'tiene un post sin confirmar en Zernio (lo lleva resolver_pendientes, en su misma franja)'
    if m.get('estado') in ('cuarentena', 'aplazado'):
        return False, m['estado']
    if m.get('estado') == 'reserva':
        if not solo:
            return False, 'reserva: solo sale con --solo NN'
        return (True, None) if caption_de(m) else (False, 'reserva sin caption')
    if m.get('palabra'):
        if m.get('estado') in ESTADOS_LISTOS and caption_de(m):
            return True, None
        return (True, 'dry-run: supongo que --magnets lo deja listo') if dry else (False, 'sin magnet ni caption OK')
    return (True, None) if caption_de(m) else (False, 'sin caption')


def registrar_pendientes(inf, dry):
    """Posts creados en Zernio cuyo registro en la web falló: se reintenta (el bot los necesita)."""
    for ruta, m in manifiestos():
        z = m.get('zernio') or {}
        if z.get('post_id') and m.get('recurso_key') and not m.get('web_registrada') and not dry:
            try:
                web.registrar_publicacion(z['post_id'], m['video'], m['palabra'], m['recurso_key'], z['programado_para'])
                actualizar(ruta, web_registrada=True)
            except Exception as x:  # noqa: BLE001
                inf.aviso(f'{m["video"]}: sigue sin registrarse en la web ({str(x)[:150]})')


def programar_uno(ruta, cuando, inf, dry):
    m = releer(ruta)
    caption = caption_de(m)
    if not caption:
        if not dry:
            raise RuntimeError('sin caption')
        caption = (f'Comenta {m["palabra"]} y te mando … [caption de contenido.py, aún sin escribir]\n\n'
                   f'{C.aviso_legal}\n')
    if m.get('palabra'):
        if not dry and m.get('estado') == 'contenido_ok':
            if not publicar_recurso(ruta, inf, dry):
                raise RuntimeError('el magnet no está en la web: sin él no se programa')
            m = releer(ruta)
        elif dry:
            mag = (m.get('contenido') or {}).get('magnet')
            if mag and Path(mag).exists():
                web.publicar_desde_manifiesto(ruta, dry_run=True)
            else:
                print(f'# {m["video"]}: aún sin magnet.md: aquí iría POST {web.base_web()}/api/recursos con key '
                      f'{m.get("recurso_key")} y la palabra {m["palabra"]}', flush=True)
    r = zernio.programar(m['final'], cuando, caption, portada=m.get('portada') if m.get('portada') and Path(m['portada']).exists() else None,
                         manifiesto=ruta, dry_run=dry)
    if m.get('recurso_key'):
        try:
            web.registrar_publicacion(r['post_id'], m['video'], m['palabra'], m['recurso_key'], r['programado_para'],
                                      dry_run=dry)
            if not dry:
                actualizar(ruta, web_registrada=True)
        except Exception as x:  # noqa: BLE001 · el post ya existe: el registro se reintenta la próxima vez
            inf.aviso(f'{m["video"]}: programado, pero no se ha registrado en la web ({str(x)[:150]}); se reintenta')
    url = (url_magnet(releer(ruta)) or '(magnet pendiente)') if m.get('palabra') else None
    # la hora real del post: si ya existía a otra hora (r['otra_hora']), la suya
    hora = zernio.a_madrid(r['programado_para']) if not dry and r.get('programado_para') else cuando
    inf.programados.append((m['video'], hora, url))
    if r.get('otra_hora'):
        inf.aviso(f'{m["video"]}: ya tenía su post en Zernio a otra hora ({cuando_txt(hora)}); me quedo con ese')
    return r


def resolver_pendientes(inf, dry, solo=None):
    """Vídeos con zernio.pendiente: su POST se quedó sin respuesta clara y el post puede existir. Se busca por su
    caption; si está, se adopta; si no y su hora no ha llegado, se reintenta EN ESA MISMA franja (con la misma
    Idempotency-Key); si su hora ya pasó, nunca se creó y vuelve a la cola. Nunca se mueve de franja a ciegas."""
    env = None if dry else web.leer_env()
    for ruta, m in manifiestos(solo):
        z = m.get('zernio') or {}
        if not z.get('pendiente') or z.get('post_id'):
            continue
        try:
            r = zernio.resolver_pendiente(ruta, dry_run=dry, env=env)
        except Exception as x:  # noqa: BLE001 · sin Zernio no se sabe: el pendiente se queda y su franja también
            inf.aviso(f'{m["video"]}: no he podido mirar su post sin confirmar ({str(x)[:150]}); sigue reservado')
            continue
        accion = r.get('accion')
        if accion == 'adoptado':
            log(f'{m["video"]}: el post sin confirmar sí estaba en Zernio ({r["programado_para"]}): adoptado')
            m = releer(ruta)
            if m.get('recurso_key'):
                try:
                    web.registrar_publicacion(r['post_id'], m['video'], m['palabra'], m['recurso_key'], r['programado_para'])
                    actualizar(ruta, web_registrada=True)
                except Exception as x:  # noqa: BLE001 · registrar_pendientes lo reintenta
                    inf.aviso(f'{m["video"]}: adoptado, pero no se ha registrado en la web ({str(x)[:150]}); se reintenta')
            inf.programados.append((m['video'], zernio.a_madrid(r['programado_para']),
                                    (url_magnet(m) or '(magnet pendiente)') if m.get('palabra') else None))
        elif accion == 'reintentar':
            log(f'{m["video"]}: su post no está en Zernio; lo reintento en su misma franja ({cuando_txt(r["cuando"])})')
            try:
                programar_uno(ruta, r['cuando'], inf, dry)
            except Exception as x:  # noqa: BLE001
                inf.errores.append((m['video'], f'no se ha podido programar en su franja reservada: {str(x)[:300]}'))
        elif accion == 'esperar':
            inf.aviso(f'{m["video"]}: post sin confirmar para el {cuando_txt(r["cuando"])}, a punto de salir: se mira '
                      'en la próxima corrida')
        elif accion == 'liberado':
            inf.aviso(f'{m["video"]}: su post sin confirmar del {cuando_txt(r["cuando"])} nunca llegó a Zernio; vuelve '
                      'a la cola')


def programar(inf, est, dry, solo=None, hoy=None):
    """Rellena las franjas libres de la semana siguiente (con --solo, las que hagan falta) con lo que está listo,
    en orden de número y sin dos del mismo grupo de tema seguidos. Devuelve los vídeos que ha programado."""
    hoy = hoy or date.today()
    jueves, miercoles = semana_objetivo(hoy)
    est.setdefault('calendario', {}).setdefault(jueves.isoformat(), int(CFG.get('por_dia', 1)))
    registrar_pendientes(inf, dry)
    resolver_pendientes(inf, dry, solo)
    G = elegir.grupos()
    candidatos, previo = [], None
    ultimo_antes = None
    for ruta, m in manifiestos():
        p = (m.get('zernio') or {}).get('programado_para')
        if p:
            t = zernio.a_madrid(p)
            if t.date() < jueves and (ultimo_antes is None or t > ultimo_antes[0]):
                ultimo_antes = (t, grupo_de(m, G))
    previo = ultimo_antes[1] if ultimo_antes else None
    for ruta, m in manifiestos(solo):
        ok, motivo = listo(m, dry, solo is not None)
        if ok:
            if motivo: log(f'{m["video"]}: {motivo}')
            candidatos.append((ruta, m))
        elif solo is not None:
            inf.aviso(f'{m["video"]}: no se programa ({motivo})')
    if CFG.get('divulgativos_en_reserva') and solo is None:
        # los vídeos hechos no se programan solos: van a la reserva (motor/reserva.py); salen con --programar --solo NN
        for ruta, m in candidatos:
            if not dry:
                actualizar(ruta, estado_antes=m.get('estado'), estado='reserva')
            log(f'{m["video"]}: a la reserva (publicacion.divulgativos_en_reserva)')
        return []
    orden, avisos = elegir.ordenar(candidatos, previo, grupo=lambda x: grupo_de(x[1], G))
    for a in avisos:
        inf.aviso('orden de temas: ' + a)
    hasta = None if solo is not None else miercoles
    fin_ocupadas = (miercoles if solo is None else jueves + timedelta(days=60))
    env = None if dry else web.leer_env()
    ocupadas = ocupadas_de(jueves, fin_ocupadas, dry, env=env)
    n_franjas = len(orden) if solo is not None else 7 * 4     # sin --solo, todas las de la semana
    franjas = huecos_libres(jueves, hasta, n_franjas, ocupadas, est)
    log(f'semana {jueves:%d-%m} → {miercoles:%d-%m}: {len(franjas)} franjas libres, {len(orden)} vídeos listos'
        + (' (dry-run: sin mirar Zernio, solo los manifiestos)' if dry else ''))
    cola = list(orden)
    hechos = []
    for cuando in franjas:
        while cola:
            ruta, m = cola.pop(0)
            if dry:
                print(f'\n# ===== {m["video"]} → {cuando_txt(cuando, "%d-%m-%Y %H:%M")} ({C.zona})', flush=True)
            try:
                r = programar_uno(ruta, cuando, inf, dry)
            except zernio.PostIncierto as x:
                # el POST salió y no se sabe si creó el post: la franja se queda para él (no se le da a otro, que se
                # quedaría con un post ajeno); la próxima corrida lo busca por su caption
                inf.errores.append((m['video'], f'post sin confirmar a las {cuando_txt(cuando)} (la franja queda para él): '
                                                f'{str(x)[:250]}'))
                break
            except Exception as x:  # noqa: BLE001 · no llegó a crear nada: su franja la ocupa el siguiente
                inf.errores.append((m['video'], f'no se ha podido programar: {str(x)[:300]}'))
                continue
            hechos.append(m['nn'])
            if r.get('otra_hora'):
                continue          # ya tenía su post a otra hora: esta franja sigue libre para el siguiente
            break
        else:
            if solo is None:
                inf.vacias.append(cuando)
                inf.aviso(f'la franja del {cuando_txt(cuando)} se queda sin vídeo (no hay nada listo)')
    if solo is None and len(orden) > len(franjas):
        log(f'quedan {len(orden) - len(hechos)} vídeos listos para la semana de después')
    return hechos


# ── Producir vídeos (video.py) ───────────────────────────────────────────────────────────────────────

def pid_vivo(pid, contiene):
    """¿Sigue vivo ese pid y es el programa que dice (para que un pid reciclado no cuente)?"""
    if not plataforma.pid_vivo(pid):
        return False
    linea = plataforma.linea_de_orden(pid)
    return True if linea is None else contiene in linea      # en Windows no se mira la línea de orden


def en_marcha(d):
    """El pid del video.py que trabaja ahora en esa producción (su candado <dir>/.lock), o None."""
    try:
        pid = (Path(d) / '.lock').read_text().strip()
    except OSError:
        return None
    return pid if pid_vivo(pid, 'video.py') else None


def a_medias(con_vivas=False):
    """Producciones empezadas que no acabaron (ni ok ni cuarentena) y no tienen final: {nn: dir del estado}. Sin
    con_vivas, fuera las que tienen un video.py vivo (si la rutina se cayó, sus hijos siguen: no se lanza otro)."""
    out = {}
    for e in sorted(FABRICA.glob('20??-??-??/[0-9][0-9]/estado.json')) if FABRICA.exists() else []:
        est = leer_json(e, {}) or {}
        nn = e.parent.name
        if est.get('resultado') in ('ok', 'cuarentena') or (e.parent / 'CUARENTENA.md').exists():
            out.pop(nn, None); continue
        if list(FINALES.glob(f'{nn}-*.mp4')) if FINALES.exists() else []:
            continue
        out[nn] = e.parent                        # la más reciente gana (glob ordenado por fecha)
    if not con_vivas:
        out = {nn: d for nn, d in out.items() if not en_marcha(d)}
    return out


def vivas():
    """{nn: (dir, pid)} de las producciones con un video.py vivo ahora mismo."""
    out = {}
    for nn, d in a_medias(con_vivas=True).items():
        pid = en_marcha(d)
        if pid:
            out[nn] = (d, pid)
    return out


RETOMAS = 'retomas-rutina.json'


def puede_retomar_sola(d, inf, dry):
    """Una producción que acabó en «error» se retoma sola como mucho RETOMAS_AUTO tandas (y cada una ocupa un
    hueco). Después se queda fuera hasta que el dueño la mire (--retomar NN no tiene tope)."""
    est = leer_json(Path(d) / 'estado.json', {}) or {}
    if est.get('resultado') != 'error':
        return True                               # cortada sin error (Mac apagado, rutina muerta): no cuenta
    r = leer_json(Path(d) / RETOMAS, {}) or {}
    n = int(r.get('n', 0))
    if n >= RETOMAS_AUTO:
        inf.aviso(f'{Path(d).name}: lleva {n} tandas en error (fase {est.get("fase_actual") or "?"}); no lo retomo '
                  f'solo. Míralo y lánzalo con python3 -m motor.rutina --cuenta {C.nombre} --retomar {Path(d).name}')
        return False
    if not dry:
        escribir_json(Path(d) / RETOMAS, {'n': n + 1, 'fechas': (r.get('fechas') or []) + [f'{date.today()}']})
    return True


def apuntar_huerfanas(inf, dry):
    """Producciones que acabaron (ok o cuarentena) sin que la rutina las apuntara en su manifiesto (la rutina se cayó
    mientras video.py seguía): se apuntan ahora, para que se programen."""
    if dry or not FABRICA.exists():
        return
    for e in sorted(FABRICA.glob('20??-??-??/[0-9][0-9]/estado.json')):
        est = leer_json(e, {}) or {}
        nn = e.parent.name
        if est.get('resultado') not in ('ok', 'cuarentena') or list(MANIFIESTOS.glob(f'{nn}-*.json')) or en_marcha(e.parent):
            continue
        g = est.get('guion_origen') or guion_de(nn)
        if not g or not Path(g).exists():
            continue
        log(f'vídeo {nn}: acabó sin apuntarse en su manifiesto (rutina caída); lo apunto')
        apuntar_video(nn, g, e.parent, inf)


def guion_de(nn):
    g = sorted(GUIONES.glob(f'{nn}-*.md'))
    return g[0] if g else None


def orden_video(guion, nn, dir_estado, retomar):
    cmd = [PY, str(MOTOR / 'video.py'), '--cuenta', C.nombre, str(guion), '--nn', nn, '--estado', str(dir_estado),
           '--modelo', CFG.get('modelos', {}).get('video', 'opus')]
    return cmd + (['--retomar'] if retomar else [])


def apuntar_video(nn, guion, dir_estado, inf):
    """Del estado.json de video.py al manifiesto del vídeo (lo que leen magnets, portadas y programar)."""
    est = leer_json(Path(dir_estado) / 'estado.json', {}) or {}
    slug = est.get('slug') or Path(guion).stem[3:]
    video = f'{nn}-{slug}'
    ruta = MANIFIESTOS / f'{video}.json'
    m = leer_json(ruta, {}) or {}
    titulo = Path(guion).read_text(encoding='utf-8').splitlines()[0].lstrip('# ').strip()
    base = {'video': video, 'nn': nn, 'proyecto': est.get('proyecto'), 'guion': str(guion), 'titulo': titulo,
            'palabra': est.get('palabra'), 'recurso_key': f'vid{nn}', 'codigo': m.get('codigo'),
            'grupo': elegir.grupos().get(int(nn)), 'duracion_s': est.get('duracion_s'), 'produccion': str(dir_estado),
            'avisos_video': est.get('avisos') or []}
    r = est.get('resultado')
    if r == 'ok':
        m.update(base, final=est.get('mp4'), estado=m.get('estado') if m.get('estado') not in (None, 'cuarentena') else 'final')
        escribir_json(ruta, m)
        inf.producidos.append(video)
    elif r == 'cuarentena':
        motivo = (est.get('cuarentena') or {}).get('motivo', '')
        m.update(base, final=None, estado='cuarentena', motivo=motivo)
        escribir_json(ruta, m)
        inf.cuarentena.append((video, motivo[:300]))
    else:
        fase = next((f for f, x in (est.get('fases') or {}).items() if x.get('estado') == 'error'), est.get('fase_actual'))
        error = ((est.get('fases') or {}).get(fase) or {}).get('error', '') if fase else ''
        inf.errores.append((video, f'se paró en la fase {fase}: {str(error)[:300]} · --retomar {nn}'))
    return r


def producir(trabajos, inf, dry):
    """trabajos = [(nn, guion, dir_estado, retomar)]. Lanza video.py, varios a la vez (config videos_a_la_vez): la
    voz va en serie por la cola de la GPU y claude -p tiene sus 2 huecos, así que se solapan dibujo, voz y render."""
    if not trabajos:
        return
    if dry:
        for nn, guion, d, ret in trabajos:
            print('$ ' + shlex.join(orden_video(guion, nn, d, ret)) + f'  > {d}/rutina-video.log')
        return
    a_la_vez = max(1, int(CFG.get('videos_a_la_vez', 3)))
    cola, vivos = list(trabajos), []
    while cola or vivos:
        while cola and len(vivos) < a_la_vez:
            nn, guion, d, ret = cola.pop(0)
            Path(d).mkdir(parents=True, exist_ok=True)
            fo = open(Path(d) / 'rutina-video.log', 'a', encoding='utf-8')
            log(f'vídeo {nn}: {"retomo" if ret else "empiezo"} ({Path(guion).name})')
            p = subprocess.Popen(orden_video(guion, nn, d, ret), stdout=fo, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, cwd=str(RAIZ), env=ENV)
            vivos.append((p, fo, nn, guion, d))
            time.sleep(5)
        time.sleep(30)
        for t in list(vivos):
            p, fo, nn, guion, d = t
            if p.poll() is None:
                continue
            fo.close(); vivos.remove(t)
            r = apuntar_video(nn, guion, d, inf)
            log(f'vídeo {nn}: {r or "a medias"}')


def cambiar_rehecho(nn, d, inf, dry):
    """--cambiar (19-nov-2026): el rehecho OK pasa a ser el
    final (el de antes se guarda como <final>.antes-<fecha>.mp4) y, si su post de Zernio aún no ha salido, se le cambia el
    vídeo; el caption, la hora y la portada se quedan. Queda apuntado en el manifiesto («rehecho»)."""
    e = leer_json(Path(d) / 'estado.json', {}) or {}
    mp4 = e.get('mp4')
    if e.get('resultado') != 'ok' or not mp4 or not Path(mp4).exists():
        inf.aviso(f'{nn}: el rehecho no está OK; no cambio nada'); return
    ruta = next(iter(sorted(MANIFIESTOS.glob(f'{nn}-*.json'))), None)
    m = leer_json(ruta, {}) if ruta else {}
    z = (m or {}).get('zernio') or {}
    if dry:
        print(f'# {nn}: {mp4} → final ({m.get("final")}) y vídeo nuevo en el post {z.get("post_id")}'); return
    final = Path(m.get('final') or FINALES / Path(mp4).name)
    antes = None
    if final.exists():
        antes = final.with_name(f'{final.stem}.antes-{date.today():%Y%m%d}.mp4')
        if not antes.exists():
            shutil.copy2(final, antes)
    final.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(mp4, final)
    reh = {'fecha': f'{datetime.now():%Y-%m-%d %H:%M}', 'produccion': str(d), 'final_antes': str(antes) if antes else None,
           'lado_a_lado': e.get('lado_a_lado'), 'zernio': None}
    if z.get('post_id') and m.get('estado') == 'programado':
        try:
            reh['zernio'] = zernio.cambiar_video(z['post_id'], final)
            inf.aviso(f'{nn}: rehecho en su post de Zernio ({z.get("programado_para")}); caption, hora y portada, los de antes')
        except Exception as x:  # noqa: BLE001
            reh['zernio_error'] = str(x)[:300]
            inf.aviso(f'⚠️ {nn}: el final ya es el rehecho, pero no he podido cambiar el vídeo en Zernio: {str(x)[:200]}')
    else:
        inf.aviso(f'{nn}: el final ya es el rehecho (no tiene post de Zernio pendiente)')
    if ruta:
        m.setdefault('rehechos', []).append(reh)
        m.update(final=str(final), proyecto=e.get('proyecto'), duracion_s=e.get('duracion_s'))
        escribir_json(ruta, m)


def rehecho_sin_cerrar(nn):
    """El <NN>-rehecho más reciente de otro día que no se ha cerrado: a medias, en cuarentena, u OK sin pasar todavía al
    final (no está en «rehechos» del manifiesto). La misma orden de --rehacer lo retoma o lo cambia ahí, en vez de empezar
    de cero en la carpeta del día nuevo (20-nov-2026: un --cambiar lanzado pasada la medianoche rehízo el 34 desde el
    principio). Si el último ya está cerrado, None: un --rehacer nuevo es otro rehecho, en la carpeta de hoy."""
    for est in sorted(FABRICA.glob(f'*/{nn}-rehecho/estado.json'), key=lambda x: x.parent.parent.name, reverse=True):
        d = est.parent
        if (leer_json(est, {}) or {}).get('resultado') != 'ok':
            return d
        ruta = next(iter(sorted(MANIFIESTOS.glob(f'{nn}-*.json'))), None)
        hechos = {r.get('produccion') for r in ((leer_json(ruta, {}) or {}).get('rehechos') or [])} if ruta else set()
        return None if str(d) in hechos else d
    return None


def rehacer(trabajos, inf, dry, cambiar=False):
    """--rehacer (19-nov-2026): vuelve a hacer un vídeo que ya tiene final o manifiesto (publicado o programado) con el
    motor de hoy, en <datos>/<hoy>/<NN>-rehecho/, con --sin-finales: el MP4 se queda en esa carpeta, junto a su lado a
    lado con el original. No toca el final, ni el manifiesto, ni Zernio: cambiar el vídeo del post lo decide el dueño."""
    def fin(nn, d):
        e = leer_json(Path(d) / 'estado.json', {}) or {}
        if e.get('resultado') == 'ok':
            if cambiar:
                cambiar_rehecho(nn, d, inf, dry)
            else:
                inf.aviso(f'{nn}: rehecho → {e.get("mp4")} · lado a lado con el original: {e.get("lado_a_lado") or "(sin original)"}. '
                          'El final, el manifiesto y el post de Zernio siguen con el vídeo de antes (--cambiar para cambiarlo).')
        else:
            inf.aviso(f'{nn}: el rehecho ha acabado en «{e.get("resultado") or "a medias"}» ({d}); se retoma con la misma orden')
    if dry:
        for nn, guion, d, ret in trabajos:
            print('$ ' + shlex.join(orden_video(guion, nn, d, ret) + ['--sin-finales']) + f'  > {d}/rutina-video.log')
            if cambiar:
                cambiar_rehecho(nn, d, inf, dry)
        return
    # varios a la vez, como la tanda (videos_a_la_vez): la voz va en serie por la GPU y claude -p tiene sus 2 huecos
    a_la_vez = max(1, int(CFG.get('videos_a_la_vez', 3)))
    cola, vivos = list(trabajos), []
    while cola or vivos:
        while cola and len(vivos) < a_la_vez:
            nn, guion, d, ret = cola.pop(0)
            Path(d).mkdir(parents=True, exist_ok=True)
            fo = open(Path(d) / 'rutina-video.log', 'a', encoding='utf-8')
            log(f'vídeo {nn}: lo rehago ({"retomo" if ret else "empiezo"}) en {d}')
            p = subprocess.Popen(orden_video(guion, nn, d, ret) + ['--sin-finales'], stdout=fo, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, cwd=str(RAIZ), env=ENV)
            vivos.append((p, fo, nn, d))
            time.sleep(5)
        time.sleep(30)
        for t in list(vivos):
            p, fo, nn, d = t
            if p.poll() is None:
                continue
            fo.close(); vivos.remove(t)
            fin(nn, d)


def videos(inf, est, dry, n=None, solo=None, hoy=None, rehechos=False, cambiar=False):
    """Produce la tanda: primero retoma lo que quedó a medias y luego elige lo nuevo (o produce los de --solo). Con
    rehechos (--rehacer), los de --solo que ya tienen final o manifiesto se rehacen aparte (rehacer())."""
    hoy = hoy or date.today()
    dir_dia = FABRICA / f'{hoy:%Y-%m-%d}'
    apuntar_huerfanas(inf, dry)
    pendientes = a_medias()
    corriendo = vivas()
    for nn, (d, pid) in sorted(corriendo.items()):
        inf.aviso(f'{nn}: ya hay un video.py trabajando en {d} (pid {pid}); no lanzo otro')
    trabajos, otra_vez = [], []
    if solo is not None:
        for nn in solo:
            if nn in corriendo:
                continue
            if rehechos and (list(FINALES.glob(f'{nn}-*.mp4')) or list(MANIFIESTOS.glob(f'{nn}-*.json'))):
                g = guion_de(nn)
                if not g:
                    inf.aviso(f'{nn}: no hay guion {nn}-*.md en {GUIONES}'); continue
                d = dir_dia / f'{nn}-rehecho'
                if not (d / 'estado.json').exists():
                    d = rehecho_sin_cerrar(nn) or d
                e = leer_json(d / 'estado.json', {}) or {}
                otra_vez.append((nn, g, d, bool(e) and e.get('resultado') != 'ok')); continue
            if nn in pendientes:
                g = leer_json(pendientes[nn] / 'estado.json', {}).get('guion_origen') or guion_de(nn)
                trabajos.append((nn, g, pendientes[nn], True)); continue
            g = guion_de(nn)
            if not g:
                inf.aviso(f'{nn}: no hay guion {nn}-*.md en {GUIONES}'); continue
            if list(FINALES.glob(f'{nn}-*.mp4')) or list(MANIFIESTOS.glob(f'{nn}-*.json')):
                inf.aviso(f'{nn}: ya tiene final o manifiesto; no lo produzco otra vez (para rehacerlo aparte: --rehacer)'); continue
            if int(nn) in set(int(x) for x in CFG.get('saltar', [])):
                inf.aviso(f'{nn}: está en guiones.saltar de cuenta.yaml, pero lo has pedido con --solo: lo produzco')
            d = dir_dia / nn
            trabajos.append((nn, g, d, (d / 'estado.json').exists()))
    else:
        for nn, d in sorted(pendientes.items()):
            if not puede_retomar_sola(d, inf, dry):
                continue
            g = leer_json(d / 'estado.json', {}).get('guion_origen') or guion_de(nn)
            trabajos.append((nn, g, d, True))
        # las que siguen vivas (de una rutina que se cayó) también son vídeos de esta tanda
        faltan = max(0, (n or 0) - len(trabajos) - len(corriendo))
        if faltan:
            G = elegir.grupos()
            ultimo = max(((zernio.a_madrid((m.get('zernio') or {})['programado_para']), grupo_de(m, G))
                          for _, m in manifiestos() if (m.get('zernio') or {}).get('programado_para')),
                         default=None, key=lambda x: x[0])
            tanda, avisos = elegir.elegir(faltan, ultimo[1] if ultimo else None)
            for a in avisos:
                inf.aviso('elegir: ' + a)
            if len(tanda) < faltan:
                inf.aviso(f'solo había {len(tanda)} guiones para {faltan} huecos: faltan guiones (radar → escribir)')
            for x in tanda:
                d = dir_dia / x['nn']
                trabajos.append((x['nn'], x['guion'], d, (d / 'estado.json').exists()))
    log(f'tanda: {len(trabajos)} vídeos ({", ".join(t[0] for t in trabajos) or "ninguno"})')
    producir(trabajos, inf, dry)
    rehacer(otra_vez, inf, dry, cambiar=cambiar)
    return [t[0] for t in trabajos]


def retomar(nn, inf, dry):
    viva = vivas().get(nn)
    if viva:
        raise SystemExit(f'El {nn} ya tiene un video.py trabajando en {viva[0]} (pid {viva[1]}): no lanzo otro.')
    d = a_medias().get(nn)
    if d is None:
        dirs = sorted(FABRICA.glob(f'20??-??-??/{nn}/estado.json'))
        if not dirs:
            raise SystemExit(f'No hay producción del {nn} en {FABRICA}/<fecha>/{nn}/')
        d = dirs[-1].parent
    g = leer_json(d / 'estado.json', {}).get('guion_origen') or guion_de(nn)
    producir([(nn, g, d, True)], inf, dry)


# ── Ritmo ────────────────────────────────────────────────────────────────────────────────────────────

def poner_ritmo(por_dia, est):
    """El ritmo nuevo va al estado (rutina.json), no a cuenta.yaml: el yaml es del repo y lo cambia el dueño a mano.
    Se apunta con el por_dia del yaml de ese momento, así un cambio a mano en el yaml manda (por_dia_vigente)."""
    est.setdefault('ritmo', {'historial': []})['por_dia'] = {'valor': int(por_dia), 'yaml': int(C.por_dia),
                                                             'desde': f'{date.today()}'}
    CFG['por_dia'] = int(por_dia)


def aplicar_ritmo(inf, est, dry, hoy=None):
    """La regla del ritmo para la tanda de hoy (se publica la semana de después de la que se programa hoy)."""
    hoy = hoy or date.today()
    jueves, _ = semana_objetivo(hoy)
    actual = int(CFG.get('por_dia', 1))
    est.setdefault('calendario', {}).setdefault(jueves.isoformat(), actual)
    d = ritmo.evaluar(hoy, actual, CFG, est.get('ritmo'), dry_run=dry)
    sig = jueves + timedelta(days=7)
    nuevo = int(d.get('por_dia', actual))
    inf.ritmo = f'semana {d.get("semana")} · {actual} al día → {nuevo} al día desde el {sig:%d-%m}. {d.get("motivo")}'
    log('ritmo:', inf.ritmo)
    if dry:
        return actual
    r = est.setdefault('ritmo', {'historial': []})
    r.setdefault('historial', []).append({'fecha': str(hoy), 'semana': d.get('semana'), 'de': actual, 'a': nuevo,
                                          'motivo': d.get('motivo'), 'caidas': d.get('caidas')})
    if d.get('bajada'):
        r['ultima_bajada'] = d['bajada']
    if d.get('base_1_al_dia'):
        r['base_1_al_dia'] = d['base_1_al_dia']
    est['calendario'][sig.isoformat()] = nuevo
    if d.get('cambia') and nuevo != actual:
        poner_ritmo(nuevo, est)
    return nuevo


# ── Guiones nuevos (radar → escribir) ────────────────────────────────────────────────────────────────

def faltan_guiones(por_dia, forzar=False):
    """Cuántos guiones pedir: los que faltan para guiones.stock_minimo_semanas a este ritmo (0 si sobra stock)."""
    s = elegir.stock()
    minimo = math.ceil(float(CFG.get('stock_minimo_semanas', 3)) * 7 * por_dia)
    n = max(0, minimo - len(s))
    if forzar and not n:
        n = 7 * por_dia
    return min(n, 14), len(s)


def guiones_nuevos(inf, dry, por_dia, forzar=False):
    """Si el stock baja del mínimo: radar.radar.ejecutar_radar (reels del nicho → fichas) → guiones.escribir.escribir
    (fichas → guiones «pendiente de revisión» en rutas.guiones) → guiones.revisar.revisar (otro claude los compara con el
    original, los arregla y da el veredicto). Solo entran en el stock los aprobados: a los que no, revisar les pone
    «NO APROBADO» en la línea de estado y motor/elegir.py no los coge. Si algo falla, la tanda sigue con el stock que
    haya y el correo lo dice."""
    n, hay = faltan_guiones(por_dia, forzar)
    if not n:
        return
    log(f'— guiones nuevos: hay {hay} en el stock ({hay / (7 * por_dia):.1f} semanas); pido {n}')
    try:
        from guiones import comun as g_comun
        from guiones.escribir import escribir
        from guiones.revisar import revisar
        from radar.radar import CODIGO, ejecutar_radar
    except Exception as x:  # noqa: BLE001
        inf.aviso(f'guiones nuevos: no puedo cargar radar/ o guiones/ ({str(x)[:150]}); la tanda sigue con el stock '
                  f'({hay} guiones)')
        return
    cuenta_g = g_comun.Cuenta(C)          # la vista de radar/ y guiones/ sobre la cuenta ya cargada
    modelos = CFG.get('modelos') or {}
    paso = 'radar'
    try:
        # 1. radar (siempre con Chrome: si no tiene la sesión de Instagram, se escribe con las fichas que ya hubiera)
        r = ejecutar_radar(cuenta_g, dry_run=dry)
        if not r.get('ok'):
            cod = r.get('codigo')
            if cod == CODIGO.get('sin_reels'):
                inf.aviso('radar: no hay reels nuevos que analizar; escribo con las fichas que ya había')
            elif cod in (CODIGO.get('chrome'), CODIGO.get('sesion'), 20, 21):
                inf.aviso(f'radar: {r.get("mensaje_correo") or r.get("motivo")}; escribo con las fichas que ya había')
            else:
                inf.aviso(f'guiones nuevos: el radar ha fallado ({r.get("motivo")}: {str(r.get("mensaje_correo"))[:200]}); '
                          f'la tanda sigue con el stock ({hay} guiones)')
                return
        # 2. escribir (pendientes de revisión: aún no son stock)
        paso = 'escribir'
        hechos = escribir(cuenta_g, n=n, modelo=modelos.get('escritor', 'opus'), dry_run=dry)
        escritos = [h for h in hechos if Path(h['archivo']).exists()]
        if not dry:
            log(f'guiones nuevos: {len(escritos)} escrito(s) de {len(hechos)}')
        # 3. revisar todos los pendientes de revisión (los de ahora y los que se quedaran de otra tanda)
        paso = 'revisar'
        res = revisar(cuenta_g, dry_run=dry)     # opus, como dice guiones/revisar.py
    except SystemExit as x:              # los scripts salen con sys.exit y un mensaje claro
        inf.aviso(f'guiones nuevos: {paso} se ha parado ({str(x)[:200]}); la tanda sigue con el stock ({hay} guiones)')
        return
    except Exception as x:  # noqa: BLE001
        inf.aviso(f'guiones nuevos: {paso} ha fallado ({type(x).__name__}: {str(x)[:200]}); la tanda sigue con el '
                  f'stock ({hay} guiones)')
        return
    if dry:
        return
    buenos = [Path(r['archivo']).name for r in res if r.get('aprobado')]
    malos = [Path(r['archivo']).name for r in res if r.get('aprobado') is False]
    _, ahora = faltan_guiones(por_dia)
    log(f'guiones nuevos: {len(buenos)} aprobado(s), {len(malos)} no; el stock pasa de {hay} a {ahora}')
    if buenos:
        inf.aviso(f'guiones nuevos: {len(buenos)} escrito(s) y aprobado(s) solos en {GUIONES} (entran en el stock): '
                  + ', '.join(buenos))
    if malos:
        inf.aviso(f'guiones nuevos: {len(malos)} NO aprobado(s) por el revisor (fuera del stock hasta que alguien los '
                  'arregle y quite la marca «NO APROBADO» de su línea de estado): ' + ', '.join(malos))


# ── Correo diario (lo publicado hoy) ─────────────────────────────────────────────────────────────────────

def texto_caption(m):
    cap = caption_de(m)
    return Path(cap).read_text(encoding='utf-8') if cap else None


def diario(dry, dia=None):
    """(asunto, cuerpo) del correo de lo publicado el día: lo publicado según Zernio (solo lectura), casado con su
    manifiesto (por post_id o por la huella del caption) para la palabra; los leads nuevos por recurso si el embudo
    los cuenta. Lo que estaba programado para hoy y no consta como publicado, aparte. Nunca lleva emails."""
    hoy = dia or datetime.now(ZONA).date()
    avisos = []
    por_id, por_huella, previstos = {}, {}, []
    for _, m in manifiestos():
        z = m.get('zernio') or {}
        if z.get('post_id'):
            por_id[z['post_id']] = m
        t = texto_caption(m)
        if t:
            por_huella[zernio.huella(t)] = m
        if z.get('programado_para'):
            cuando = zernio.a_local(z['programado_para'])
            if cuando.date() == hoy:
                previstos.append((cuando, m))
    publicados = []
    if dry:
        print(f'# GET {zernio._api(C.env)}/posts?status=published&platform=instagram (solo lectura), los de la cuenta '
              f'{C.zernio_account_id} publicados el {hoy}, casados con su manifiesto por post_id o por el caption', flush=True)
        publicados = [{'post_id': (m.get('zernio') or {}).get('post_id'), 'url': '(dry-run: enlace del Reel)',
                       'publicado': c, 'content': None} for c, m in sorted(previstos, key=lambda x: x[0])]
    else:
        try:
            publicados = zernio.publicados(hoy, env=C.env)
        except Exception as x:  # noqa: BLE001 · sin Zernio, el correo lo dice
            avisos.append(f'no he podido leer los posts publicados en Zernio ({str(x)[:200]})')
    # los leads de las 24 h que acaban a la hora del aviso de ese día (de aviso a aviso: no se pierde ninguno entre dos
    # correos); si aún no es esa hora, hasta ahora
    hh, mm = map(int, str(C.aviso_diario or '21:30').split(':'))
    hasta = datetime(hoy.year, hoy.month, hoy.day, hh, mm, tzinfo=ZONA)
    hasta = min(hasta, datetime.now(ZONA).replace(microsecond=0))
    desde = datetime(hoy.year, hoy.month, hoy.day, hh, mm, tzinfo=ZONA) - timedelta(days=1)
    recuento = None
    try:
        recuento = web.recuento_leads(desde, hasta, dry_run=dry)
    except Exception as x:  # noqa: BLE001
        avisos.append(f'no he podido leer el recuento de leads de la web ({str(x)[:150]})')
    por_recurso = (recuento or {}).get('recursos') or {}
    L, vistos = [], set()
    for p in publicados:
        m = por_id.get(p.get('post_id')) or (por_huella.get(zernio.huella(p['content'])) if p.get('content') else None) or {}
        if m.get('video'):
            vistos.add(m['video'])
        palabra = m.get('palabra') or ('(sin magnet)' if m else '(no es de la fábrica)')
        leads = ''
        if recuento is not None and m.get('recurso_key'):
            leads = f' · {por_recurso.get(m["recurso_key"], 0)} leads nuevos'
        L.append(f'  {p["publicado"]:%H:%M} · {m.get("video") or p.get("post_id") or "?"} · {palabra} · '
                 f'{p.get("url") or "(Instagram aún no ha dado el enlace)"}{leads}')
    sin = [(c, m) for c, m in sorted(previstos, key=lambda x: x[0]) if m.get('video') not in vistos]
    fecha = f'{DIAS[hoy.weekday()]} {hoy:%d-%m}'
    C_ = [f'{MARCA} · lo publicado el {fecha}' + (' (DRY-RUN: no se ha llamado a nada)' if dry else ''), '']
    C_.append(f'PUBLICADOS HOY ({len(L)}):' if L else 'HOY NO CONSTA NINGÚN REEL PUBLICADO.')
    C_ += L
    C_.append('')
    if sin and not dry:
        C_.append('PROGRAMADOS PARA HOY QUE NO CONSTAN COMO PUBLICADOS (mira Zernio; los reintentos los hace la web):')
        C_ += [f'  {c:%H:%M} · {m["video"]}' for c, m in sin]
        C_.append('')
    rango = f'de {cuando_txt(desde)} a {cuando_txt(hasta)}'
    if recuento is None and dry:
        C_.append(f'LEADS ({rango}): (dry-run: GET {C.recuento_leads or "sin embudo.recuento"})')
    elif recuento is None:
        C_.append('Leads por recurso: la web no expone el recuento (embudo.recuento sin poner, o la web aún no tiene '
                  'el módulo del embudo).')
    else:
        extra = []
        if recuento.get('personas_nuevas') is not None:
            extra.append(f'{recuento["personas_nuevas"]} personas nuevas')
        if recuento.get('bajas'):
            extra.append(f'{recuento["bajas"]} bajas')
        C_.append(f'LEADS ({rango}): {recuento["total"]} nuevos' + (f' ({", ".join(extra)})' if extra else ''))
        for d in recuento.get('detalle') or []:
            C_.append(f'  {d["key"]} · {d.get("palabra") or "-"} · {d["nuevos"]}')
    if L and C.etiqueta_ia == 'manual':
        C_.append('Etiqueta de IA: ponla a mano en cada Reel de hoy si aún no la tiene.')
    if avisos:
        C_ += ['', 'AVISOS:'] + [f'  - {a}' for a in avisos]
    C_ += ['', 'No hace falta contestar: es solo para que lo sepas.']
    asunto = f'{MARCA} · publicado el {hoy:%d-%m}: {len(L)} Reel' + ('' if len(L) == 1 else 's')
    return asunto, '\n'.join(C_) + '\n'


# ── Modos ────────────────────────────────────────────────────────────────────────────────────────────

def listos_sin_programar(excluir=()):
    """Vídeos con final que aún no están programados (listos o a falta de magnet), sin contar los de excluir."""
    n = 0
    for _, m in manifiestos():
        if m['nn'] in excluir or not m.get('final') or (m.get('zernio') or {}).get('post_id'):
            continue
        if m.get('estado') in ('final', 'contenido_ok', 'recurso_publicado'):
            n += 1
    return n


def semana(args, inf, est):
    hoy = date.today()
    dry = args.dry_run
    aplicar_ritmo(inf, est, dry, hoy)
    apuntar_huerfanas(inf, dry)
    log('— magnets y portadas de los finales que aún no los tienen')
    magnets(inf, dry)
    portadas(inf, dry)
    log('— programar la semana siguiente')
    hechos = programar(inf, est, dry, hoy=hoy)
    jueves, _ = semana_objetivo(hoy)
    sig = jueves + timedelta(days=7)
    por_dia_sig = por_dia_en(sig, est)
    guiones_nuevos(inf, dry, por_dia_sig)
    # 12-nov-2026: si esta semana se ha quedado con franjas vacías (la del 11-nov encontró 0 listos y dejó seis días
    # sin Reel), la tanda produce también para ellas y, al acabar, las rellena con lo recién hecho
    vacias = list(inf.vacias)
    necesarios = 7 * por_dia_sig - listos_sin_programar(excluir=set(hechos)) + len(vacias)
    if CFG.get('divulgativos_en_reserva'):
        # los vídeos hechos van a la reserva (motor/reserva.py): solo se produce lo que falte para tenerla llena
        en_reserva = sum(1 for _, m in manifiestos() if m.get('estado') == 'reserva')
        necesarios = max(0, CFG['reserva_minima'] - en_reserva - listos_sin_programar(excluir=set(hechos)))
        log(f'— reserva: {en_reserva} vídeos (mínimo {CFG["reserva_minima"]}): ' +
            (f'produzco {necesarios}' if necesarios else 'no hace falta producir'))
    log(f'— producir la tanda de la semana del {sig:%d-%m} ({por_dia_sig} al día)'
        + (f' y {len(vacias)} para los huecos de esta semana' if vacias else '') + f': {max(0, necesarios)} vídeos nuevos')
    nuevos = videos(inf, est, dry, n=max(0, necesarios), hoy=hoy)
    if nuevos and dry:
        print(f'# después de producirlos: magnet, caption y portada de {", ".join(nuevos)} (como arriba)', flush=True)
    elif nuevos:
        log('— magnets y portadas de lo producido')
        magnets(inf, dry)
        portadas(inf, dry)
        if vacias:
            log('— rellenar los huecos de esta semana con lo recién producido')
            inf.vacias = []
            # los avisos de franja vacía de la primera pasada: los que sigan vacías los vuelve a poner esta
            inf.avisos = [a for a in inf.avisos if 'se queda sin vídeo' not in a]
            programar(inf, est, dry, hoy=hoy)


def estado_texto():
    est = cargar_estado()
    hoy = date.today()
    jueves, miercoles = semana_objetivo(hoy)
    L = [f'Cuenta: {C.nombre} · {C.marca} · {C.yaml}']
    L.append(f'Config: {CFG.get("por_dia")} al día · franjas {", ".join(franjas_de(CFG.get("por_dia", 1)))} · '
             f'inicio {CFG.get("inicio")} (semana {ritmo.semana_de(hoy, CFG.get("inicio", hoy))}) · saltar {CFG.get("saltar")}')
    cal = est.get('calendario') or {}
    if cal:
        L.append('Calendario del ritmo: ' + ', '.join(f'{k}: {v}/día' for k, v in sorted(cal.items())[-6:]))
    h = (est.get('ritmo') or {}).get('historial') or []
    if h:
        L.append(f'Última regla del ritmo ({h[-1]["fecha"]}): {h[-1]["motivo"]}')
    if LOCK.exists():
        edad = (time.time() - LOCK.stat().st_mtime) / 3600
        L.append(f'Lock: {"EN MARCHA" if edad < LOCK_HORAS else "caducado"} (hace {edad:.1f} h, pid {LOCK.read_text().strip()})')
    else:
        L.append('Lock: libre')
    vol = _preflight.volumen_de(FABRICA)
    if vol:
        L.append(f'Disco {vol}: {"montado" if os.path.ismount(vol) else "NO MONTADO"}')
    estilo, prov = estilo_elegido()
    L.append(f'Portadas: estilo {estilo}' + (' (provisional: aún sin elegir)' if prov else ''))
    L.append('')
    L.append(f'Vídeos ({MANIFIESTOS}):')
    for _, m in manifiestos():
        z = m.get('zernio') or {}
        cuando = cuando_txt(zernio.a_madrid(z['programado_para'])) if z.get('programado_para') else ''
        if (z.get('pendiente') or {}).get('programado_para') and not z.get('post_id'):
            cuando = f'SIN CONFIRMAR {cuando_txt(zernio.a_madrid(z["pendiente"]["programado_para"]))}'
        L.append(f'  {m["nn"]}  {m["video"]:<28} {str(m.get("palabra") or "-"):<10} {m.get("estado", "?"):<18} '
                 f'{"portada" if m.get("portada") else "sin portada":<12} {cuando}')
    pend = a_medias(con_vivas=True)
    if pend:
        L.append('')
        L.append('Producciones a medias (--retomar NN):')
        for nn, d in sorted(pend.items()):
            e = leer_json(d / 'estado.json', {}) or {}
            pid = en_marcha(d)
            n = (leer_json(d / RETOMAS, {}) or {}).get('n', 0)
            L.append(f'  {nn}  fase {e.get("fase_actual")} · resultado {e.get("resultado")} · {d}'
                     + (f' · EN MARCHA (pid {pid})' if pid else '') + (f' · retomada sola {n} vez/veces' if n else ''))
    s = elegir.stock()
    por_dia = int(CFG.get('por_dia', 1))
    L.append('')
    L.append(f'Stock: {len(s)} guiones ({len(s) / (7 * por_dia):.1f} semanas a {por_dia} al día)')
    ocup = [zernio.a_madrid(p) for _, m in manifiestos()
            for p in ((m.get('zernio') or {}).get('programado_para'), ((m.get('zernio') or {}).get('pendiente') or {}).get('programado_para')) if p]
    libres = huecos_libres(jueves, miercoles, 28, ocup, est)
    L.append(f'Semana siguiente ({jueves:%d-%m} → {miercoles:%d-%m}): {len(libres)} franjas libres según los manifiestos'
             + (': ' + ', '.join(cuando_txt(t) for t in libres) if libres else ''))
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser(description='La rutina de la fábrica (tanda semanal y aviso diario)',
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--semana', action='store_true')
    ap.add_argument('--diario', action='store_true')
    ap.add_argument('--videos', action='store_true')
    ap.add_argument('--portadas', action='store_true')
    ap.add_argument('--magnets', action='store_true')
    ap.add_argument('--textos', action='store_true', help='las respuestas del bot de cada vídeo sobre magnets ya hechos')
    ap.add_argument('--web-dry-run', action='store_true', help='con --textos o --graficos: los escribe de verdad, pero el '
                    'POST a la web solo se enseña')
    ap.add_argument('--graficos', action='store_true', help='gráficos en magnets ya escritos (con --solo NN,MM)')
    ap.add_argument('--programar', action='store_true')
    ap.add_argument('--guiones', action='store_true')
    ap.add_argument('--forzar', action='store_true', help='con --guiones: pide guiones aunque el stock llegue; con '
                    '--aviso-dia: lo manda aunque ya saliera; con --respuestas: fuera de su horario')
    ap.add_argument('--retomar', metavar='NN')
    ap.add_argument('--estado', action='store_true')
    ap.add_argument('--solo', metavar='NN,MM')
    ap.add_argument('--cambiar', action='store_true', help='con --rehacer: el rehecho OK pasa a ser el final y se cambia el vídeo de su post de Zernio si aún no ha salido')
    ap.add_argument('--rehacer', action='store_true', help='con --videos --solo NN: rehace aparte (en <datos>/<hoy>/NN-rehecho, '
                    'sin tocar el final, el manifiesto ni Zernio) los que ya tienen final o manifiesto')
    ap.add_argument('--n', type=int, help='con --videos sin --solo: cuántos (por defecto, los de una semana)')
    ap.add_argument('--aviso-dia', action='store_true', help='el aviso del día con veto por correo (motor/avisos.py)')
    ap.add_argument('--respuestas', action='store_true', help='aplica lo que el dueño contesta a los avisos del día')
    ap.add_argument('--vigia', action='store_true', help='la alarma de huecos: avisa por correo si en los '
                    'próximos días hay franjas sin Reel (motor/alarma.py; también la lanza --aviso-dia)')
    ap.add_argument('--fixtures', help='con --respuestas: JSON con respuestas simuladas (no lee el buzón)')
    ap.add_argument('--leer-bandeja', action='store_true', help='con --respuestas --dry-run: lee el buzón (solo lectura)')
    ap.add_argument('--ahora', help='con --dry-run: simula la hora («AAAA-MM-DD HH:MM», zona de la cuenta)')
    ap.add_argument('--dia', help='con --diario o --aviso-dia: otro día (AAAA-MM-DD)')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--sin-correo', action='store_true')
    ap.add_argument('--correo', action='store_true', help='manda el resumen también fuera de --semana/--diario')
    args = ap.parse_args()
    configurar(_cuenta.cargar_o_salir(args.cuenta))
    solo = None
    if args.solo:
        solo = {f'{int(x):02d}' for x in re.split(r'[,\s]+', args.solo.strip()) if x}
    if args.estado:
        print(estado_texto()); return
    dry = args.dry_run
    alarma.R = sys.modules[__name__]          # con python3 -m, esta rutina es __main__: alarma usa ESTA, ya configurada
    if args.vigia and not (args.aviso_dia or args.respuestas):
        alarma.vigia(dry, sin_correo=args.sin_correo, forzar=args.forzar); return
    if args.aviso_dia or args.respuestas:
        # el aviso del día y sus respuestas: sin el candado de la tanda (que dura horas), con el suyo propio
        from motor import avisos
        avisos.R = sys.modules[__name__]      # con python3 -m, esta rutina es __main__: avisos usa ESTA, ya configurada
        ahora = None
        if args.ahora:
            if not dry:
                ap.error('--ahora solo vale con --dry-run')
            ahora = zernio.a_local(args.ahora)
        try:
            if args.aviso_dia:
                try:
                    avisos.aviso_dia(dry, date.fromisoformat(args.dia) if args.dia else None, forzar=args.forzar,
                                     sin_correo=args.sin_correo, ahora=ahora)
                finally:
                    # la alarma de huecos va con el aviso de las 10:00, cada día: un día sin Reel se sabe con días de
                    # margen, no cuando ya ha pasado (12-nov-2026)
                    if not args.dia:
                        alarma.vigia(dry, sin_correo=args.sin_correo, ahora=ahora)
            if args.respuestas:
                avisos.respuestas(dry, fixtures=args.fixtures, leer_bandeja=args.leer_bandeja, ahora=ahora,
                                  forzar=args.forzar, sin_correo=args.sin_correo)
        except avisos.Ocupado as x:
            log(str(x))
        return
    if args.diario:
        # el aviso diario solo lee (Zernio y la web): sin candado, sin estado y sin bitácora
        mandar = not args.sin_correo
        fallos, avisos = _preflight.comprobar(C, ['diario'], por_dia=int(CFG.get('por_dia', 1)))
        for x in fallos + avisos:
            log('preflight:', x)
        asunto, cuerpo = diario(dry, date.fromisoformat(args.dia) if args.dia else None)
        try:
            enviar(asunto, cuerpo, dry=dry, sin_correo=not mandar)
        except RuntimeError as x:
            log(f'no he podido mandar el correo diario: {x}')
            print('\n' + cuerpo, flush=True)
            sys.exit(1)
        return
    modos = [m for m in ('semana', 'videos', 'magnets', 'portadas', 'programar', 'guiones', 'textos', 'graficos') if getattr(args, m)]
    if 'graficos' in modos and not solo:
        ap.error('--graficos necesita --solo NN,MM (los vídeos cuyos magnets quieres con gráficos)')
    if args.retomar:
        modos.append('retomar')
    if not modos:
        ap.error('falta el modo: --semana, --diario, --aviso-dia, --respuestas, --videos, --portadas, --magnets, --textos, '
                 '--programar, --guiones, --retomar NN o --estado')
    if 'semana' in modos:
        modos = ['semana', 'videos', 'magnets', 'portadas', 'programar', 'guiones']
    inf = Informe('semana' if 'semana' in modos else '+'.join(modos), dry)

    if not dry:
        vol = _preflight.volumen_de(FABRICA)
        if vol is None or os.path.ismount(vol):          # nunca crear la carpeta de datos con el disco sin montar
            FABRICA.mkdir(parents=True, exist_ok=True)
        if LOCK.exists() and time.time() - LOCK.stat().st_mtime < LOCK_HORAS * 3600:
            log('otra rutina de la fábrica de esta cuenta sigue en marcha; salgo'); return
        if FABRICA.exists():
            LOCK.write_text(str(os.getpid()))
    # que el equipo no se duerma mientras corre (caffeinate en Mac, SetThreadExecutionState en Windows); en dry-run no
    cafe = None if dry else plataforma.despierto()
    if cafe:
        cafe.__enter__()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    mandar = ('semana' in modos or args.correo) and not args.sin_correo
    reanudar = f'cd {RAIZ} && python3 -m motor.rutina --cuenta {C.nombre}'
    try:
        fallos, avisos = preflight(modos)
        for a in avisos:
            inf.aviso(a)
        if fallos:
            log('PREFLIGHT:', '; '.join(fallos))
            if not dry:
                cuerpo = ('La fábrica no ha arrancado. Lo que falla:\n\n' + '\n'.join(f'  - {f}' for f in fallos)
                          + '\n\nSin la tanda de hoy no se producen los vídeos de la semana que viene: si no se arregla, '
                          f'habrá días sin Reel. Cuando esté arreglado: {reanudar} --semana\n')
                if mandar:
                    alarma.avisar(f'⚠️ {MARCA} · la fábrica no ha arrancado ({date.today():%d-%m})', cuerpo)
                bitacora(f'{date.today()} · {inf.modo} · NO ARRANCÓ · ' + '; '.join(fallos)[:300])
                sys.exit(1)
            for f in fallos:
                inf.aviso(f'PREFLIGHT (en real no arrancaría): {f}')
            log('(dry-run: sigo para enseñar lo que haría)')
        est = cargar_estado()
        por_dia = int(CFG.get('por_dia', 1))
        if 'semana' in modos:
            semana(args, inf, est)
        else:
            if 'guiones' in modos:
                guiones_nuevos(inf, dry, por_dia, forzar=args.forzar)
            if args.retomar:
                nn = f'{int(args.retomar):02d}'
                retomar(nn, inf, dry)
                solo = (solo or set()) | {nn}
                magnets(inf, dry, solo={nn}); portadas(inf, dry, solo={nn})
            if 'videos' in modos:
                videos(inf, est, dry, n=args.n or 7 * por_dia, solo=solo, rehechos=args.rehacer, cambiar=args.cambiar)
            if 'magnets' in modos:
                magnets(inf, dry, solo=solo)
            if 'textos' in modos:
                textos_videos(inf, dry, solo=solo, web_dry=args.web_dry_run)
            if 'graficos' in modos:
                graficos_videos(inf, dry, solo, web_dry=args.web_dry_run, forzar=args.forzar)
            if 'portadas' in modos:
                portadas(inf, dry, solo=solo)
            if 'programar' in modos:
                programar(inf, est, dry, solo=solo)
        s = elegir.stock()
        inf.stock = f'{len(s)} guiones ({len(s) / (7 * int(CFG.get("por_dia", 1))):.1f} semanas)'
        if not dry:
            est.setdefault('corridas', []).append({'fecha': f'{datetime.now():%Y-%m-%d %H:%M}', 'modo': inf.modo,
                                                   'programados': len(inf.programados), 'producidos': len(inf.producidos)})
            est['corridas'] = est['corridas'][-60:]
            escribir_json(ESTADO, est)
        if 'semana' in modos or 'programar' in modos:
            try:
                inf.huecos = alarma.huecos(alarma.DIAS_TANDA, dry=dry, est=est)
            except Exception as x:  # noqa: BLE001
                inf.aviso(f'no he podido comprobar si quedan días sin Reel ({str(x)[:150]}): míralo en Zernio')
        if mandar or dry:
            (alarma.avisar if inf.grave() else enviar)(inf.asunto(), inf.texto(), dry=dry, sin_correo=not mandar)
        else:
            print('\n' + inf.texto(), flush=True)
        bitacora(inf.linea(), dry=dry)
    except SystemExit:
        raise
    except Exception:                              # que un fallo del script nunca muera en silencio
        tb = traceback.format_exc()
        log('FALLO del script:\n' + tb)
        if not dry:
            try:
                if mandar:
                    alarma.avisar(f'⚠️ {MARCA} · se ha caído la fábrica ({date.today():%d-%m})',
                           f'El script se ha caído (no Claude). Lo hecho hasta aquí está en los manifiestos y en '
                           f'{FABRICA}/<fecha>/.\n\n{tb[-2500:]}\nRetomar: {reanudar} --estado y después --semana '
                           f'(lo hecho no se repite) o --retomar NN.\n\n' + inf.texto())
                bitacora(f'{date.today()} · {inf.modo} · FALLO DEL SCRIPT · {tb.strip().splitlines()[-1][:200]}')
            except Exception as x:  # noqa: BLE001
                log(f'tampoco pude avisar: {x}')
        sys.exit(1)
    finally:
        if not dry:
            try:
                if LOCK.exists() and LOCK.read_text().strip() == str(os.getpid()):
                    LOCK.unlink()
            except OSError:
                pass
        if cafe:
            cafe.__exit__(None, None, None)


if __name__ == '__main__':
    main()
