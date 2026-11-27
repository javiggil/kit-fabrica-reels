#!/usr/bin/env python3
"""LA REGLA DEL RITMO de la fábrica: ¿1 o 2 Reels al día? (plan del 4-nov-2026, Fase 6).

Arranca a publicacion.por_dia de cuenta.yaml. Desde publicacion.ritmo.desde_semana (contando desde publicacion.inicio),
el día de la tanda:
  - reciente = los Reels publicados en los últimos 9 días que ya tienen 2 días de vida (unos 7);
  - a 1 al día, la referencia son los de las 2 semanas anteriores a esos; si NINGUNA métrica cae más de
    umbral_caida (15 %), sube a 2 al día y guarda esa referencia (la «de 1 al día») para compararse después;
  - a 2 al día, la referencia es la guardada al subir; si ALGUNA métrica cae más de umbral_caida, vuelve a 1 y no
    lo vuelve a probar hasta pasadas semanas_tras_bajar;
  - si faltan datos (menos de min_reels a cada lado, o sin alcance), no cambia.
Las métricas son medianas por Reel de: alcance, % de no seguidores, retención (tasa de finalización o tiempo medio
visto) y compartidos, de GET /v1/analytics?platform=instagram de Zernio. Si Zernio no da una de ellas, se compara con
las que haya (el alcance es obligatorio). Con publicacion.ritmo_auto: false no cambia nunca.

El cambio vale para la tanda que se produce ese día, que se publica la semana N+1 (rutina.py lo apunta en su
calendario y en el estado; cuenta.yaml no se toca); la semana que ya está programada no se toca.

    python3 -m motor.ritmo --cuenta ejemplo              # qué haría hoy (lee analytics de Zernio: solo lectura)
    python3 -m motor.ritmo --cuenta ejemplo --dry-run    # sin llamar a nada
"""
import argparse
import json
import statistics
import sys
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402

METRICAS = ('alcance', 'no_seguidores', 'retencion', 'compartidos')


def cfg_de(c, hoy=None):
    """Lo que necesita la regla, sacado de la cuenta: {inicio, ritmo{auto, desde_semana, umbral_caida, …}}."""
    return {'inicio': str(c.inicio or hoy or date.today()), 'ritmo': dict(c.ritmo)}


def semana_de(hoy, inicio):
    """Semana de vida de la cuenta (1 = la del primer Reel)."""
    return (date.fromisoformat(str(hoy)) - date.fromisoformat(str(inicio))).days // 7 + 1


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _busca(d, trozos):
    """El primer número cuyo nombre de clave (en minúsculas y sin _ ni -) contiene todos los trozos, en cualquier
    nivel. Zernio cambia los nombres según la conexión: así no se depende de uno solo."""
    if not isinstance(d, dict):
        return None
    for k, v in d.items():
        kk = str(k).lower().replace('_', '').replace('-', '')
        if all(t in kk for t in trozos) and _num(v) is not None:
            return _num(v)
    for v in d.values():
        if isinstance(v, dict):
            r = _busca(v, trozos)
            if r is not None:
                return r
    return None


def metricas_de(post):
    """De un post de analytics: {alcance, no_seguidores (0-1), retencion, compartidos} con None donde no hay dato."""
    a = post.get('analytics') if isinstance(post.get('analytics'), dict) else post
    alcance = _num(a.get('reach'))
    nf = _busca(a, ('nonfollower',))
    if nf is not None and nf > 1 and alcance:
        nf = nf / alcance                       # viene en cuentas, no en proporción
    if nf is not None and nf > 1:
        nf = None
    ret = _busca(a, ('completionrate',))
    if ret is None:
        ret = _busca(a, ('avgwatchtime',))     # ms: vale para comparar medianas entre semanas
    return {'alcance': alcance, 'no_seguidores': nf, 'retencion': ret, 'compartidos': _num(a.get('shares'))}


def medianas(posts):
    """{métrica: (mediana, n)} con los posts que tienen ese dato."""
    out = {}
    for m in METRICAS:
        vals = [p[m] for p in posts if p.get(m) is not None]
        out[m] = (statistics.median(vals), len(vals)) if vals else (None, 0)
    return out


def comparar(base, reciente, umbral, min_reels):
    """Caída relativa de cada métrica (positiva = cae). Devuelve (caidas, motivo_si_faltan_datos)."""
    mb, mr = medianas(base), medianas(reciente)
    caidas = {}
    for m in METRICAS:
        (vb, nb), (vr, nr) = mb[m], mr[m]
        if vb and vr is not None and nb >= min_reels and nr >= min_reels:
            caidas[m] = round(1 - vr / vb, 3)
    if 'alcance' not in caidas:
        return caidas, (f'faltan datos: {mr["alcance"][1]} Reels recientes y {mb["alcance"][1]} de referencia con '
                        f'alcance (hacen falta {min_reels} a cada lado)')
    return caidas, None


def decidir(hoy, por_dia, base, reciente, cfg, estado_ritmo=None):
    """La regla. base/reciente son listas de metricas_de(). Devuelve {por_dia, cambia, motivo, caidas, guardar_base}."""
    r = cfg.get('ritmo', {})
    umbral = float(r.get('umbral_caida', 0.15))
    minimo = int(r.get('min_reels', 5))
    maximo = int(r.get('max_por_dia', 2))
    est = estado_ritmo or {}
    semana = semana_de(hoy, cfg.get('inicio', hoy))
    igual = lambda motivo, **x: {'por_dia': por_dia, 'cambia': False, 'motivo': motivo, 'semana': semana, **x}
    if not r.get('auto', True):
        return igual('la regla automática está apagada (cuenta.yaml publicacion.ritmo_auto)')
    if semana < int(r.get('desde_semana', 3)):
        return igual(f'semana {semana}: la regla empieza en la semana {r.get("desde_semana", 3)}')
    caidas, falta = comparar(base, reciente, umbral, minimo)
    if falta:
        return igual(falta, caidas=caidas)
    peores = {m: c for m, c in caidas.items() if c > umbral}
    texto = ', '.join(f'{m} {-c:+.0%}' for m, c in caidas.items())
    if por_dia >= maximo or por_dia > 1:
        if peores:
            return {'por_dia': 1, 'cambia': True, 'semana': semana, 'caidas': caidas, 'bajada': str(hoy),
                    'motivo': f'a {por_dia} al día cae frente a la referencia de 1 al día ({texto}): vuelve a 1'}
        return igual(f'a {por_dia} al día aguanta frente a la referencia de 1 al día ({texto})', caidas=caidas)
    if peores:
        return igual(f'cae más de un {umbral:.0%} ({texto}): sigue a 1 al día', caidas=caidas)
    bajada = est.get('ultima_bajada')
    espera = int(r.get('semanas_tras_bajar', 2))
    if bajada and (date.fromisoformat(str(hoy)) - date.fromisoformat(bajada)).days < 7 * espera:
        return igual(f'aguanta ({texto}), pero bajó el {bajada}: espera {espera} semanas antes de volver a probar',
                     caidas=caidas)
    return {'por_dia': min(maximo, 2), 'cambia': True, 'semana': semana, 'caidas': caidas, 'guardar_base': True,
            'motivo': f'ninguna métrica cae más de un {umbral:.0%} ({texto}): sube a 2 al día'}


# ── Datos de Zernio (solo lectura) ───────────────────────────────────────────────────────────────────

def posts_analytics(desde, hasta, env=None):
    """Posts de Instagram de la cuenta publicados entre desde y hasta (fechas), con su publishedAt."""
    from motor import web, zernio
    c = _cuenta.actual()
    env = env or web.leer_env()
    q = {'platform': 'instagram', 'fromDate': str(desde), 'toDate': str(hasta), 'limit': 100,
         'accountId': c.zernio_account_id}
    if c.zernio_profile_id:
        q['profileId'] = c.zernio_profile_id
    out, pagina = [], 1
    while pagina <= 10:
        r = zernio.zernio('GET', '/analytics?' + urllib.parse.urlencode({**q, 'page': pagina}), env=env)
        posts = r.get('posts') or []
        for p in posts:
            cuenta = p.get('accountId')
            cuenta = cuenta.get('_id') if isinstance(cuenta, dict) else cuenta
            if cuenta and cuenta != c.zernio_account_id:
                continue                      # por si Zernio no filtra por accountId: solo los de la cuenta
            out.append(p)
        pag = r.get('pagination') or {}
        if len(posts) < 100 or not pag or (pag.get('pages') and pagina >= pag['pages']):
            break
        pagina += 1
    return out


def ventanas(hoy):
    """(desde, hasta) de lo reciente y de la referencia a 1 al día."""
    hoy = date.fromisoformat(str(hoy))
    rec = (hoy - timedelta(days=9), hoy - timedelta(days=2))
    ref = (rec[0] - timedelta(days=14), rec[0] - timedelta(days=1))
    return rec, ref


def _en(posts, desde, hasta):
    out = []
    for p in posts:
        try:
            d = datetime.fromisoformat(str(p.get('publishedAt')).replace('Z', '+00:00')).astimezone(timezone.utc).date()
        except ValueError:
            continue
        if desde <= d <= hasta:
            out.append(metricas_de(p))
    return out


def evaluar(hoy, por_dia, cfg, estado_ritmo=None, dry_run=False, env=None):
    """Aplica la regla con los datos de Zernio. Nunca revienta: si algo falla, no cambia."""
    estado_ritmo = estado_ritmo or {}
    semana = semana_de(hoy, cfg.get('inicio', hoy))
    if dry_run:
        return {'por_dia': por_dia, 'cambia': False, 'semana': semana,
                'motivo': 'dry-run: no se consultan las analytics de Zernio; el ritmo no cambia'}
    if semana < int(cfg.get('ritmo', {}).get('desde_semana', 3)) or not cfg.get('ritmo', {}).get('auto', True):
        return decidir(hoy, por_dia, [], [], cfg, estado_ritmo)
    try:
        rec, ref = ventanas(hoy)
        posts = posts_analytics(ref[0], rec[1], env=env)
        reciente = _en(posts, *rec)
        if por_dia > 1 and estado_ritmo.get('base_1_al_dia'):
            base = estado_ritmo['base_1_al_dia']
        else:
            base = _en(posts, *ref)
        d = decidir(hoy, por_dia, base, reciente, cfg, estado_ritmo)
        if d.get('guardar_base'):
            d['base_1_al_dia'] = base + reciente     # la referencia de 1 al día para cuando se compare a 2
        return d
    except Exception as x:  # noqa: BLE001 · sin datos, no se cambia nada
        return {'por_dia': por_dia, 'cambia': False, 'semana': semana,
                'motivo': f'no he podido leer las analytics de Zernio ({str(x)[:200]}): el ritmo no cambia'}


def main():
    ap = argparse.ArgumentParser(description='La regla del ritmo (1 o 2 Reels al día)')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--hoy', default=str(date.today()))
    ap.add_argument('--por-dia', type=int, help='el ritmo actual (por defecto, publicacion.por_dia)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    d = evaluar(a.hoy, a.por_dia or c.por_dia, cfg_de(c, a.hoy), dry_run=a.dry_run)
    d.pop('base_1_al_dia', None)
    print(json.dumps(d, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
