"""EL CALCO DEL MOVIMIENTO (decisión 19-nov-2026): los golpes de zoom y los
movimientos de cámara salen SOLO donde el original tiene uno. Si el original apenas se mueve, el nuestro apenas se mueve.

La fábrica (motor/movimiento.py del paquete) mide el original y lo alinea por frase con el guion, y deja
original/movimiento.json en el proyecto. Aquí, con los tiempos de la voz buena (escenas-plan.json), cada movimiento del
original pasa a nuestra línea de tiempo y se convierte en un golpe:
  - un movimiento (o un zoom de corte) del original justo cuando empieza una escena nuestra → golpe de ENTRADA (zoom seco
    de lo que dure el del original, entre 4 y 12 fotogramas);
  - dentro de una escena → ESCALÓN de zoom, sobre la palabra que cae más cerca (a 0,3 s como mucho); seco si en el
    original es un corte de un fotograma, con su duración si es un movimiento.
Un corte seco del original a otro plano no es un golpe: es un cambio de escena, y las nuestras ya cortan.
Nunca en el hook (sus filas: su texto gigante es la animación principal) ni sobre vídeo real. La onda y las chispas
de la plantilla van solo con los golpes de entrada; un escalón es un cambio de plano y va seco, como en el original. Lo usa construir.py (plan_golpes) y
deja original/mapa.json para el lado a lado del QA."""
import json, os

FPS = 30
CABEZA = ('COMENTA', 'SÍGUENOS', 'SIGUENOS')      # bloques que el original no tiene


def carga(P):
    ruta = os.path.join(P, 'original', 'movimiento.json')
    if not os.path.exists(ruta):
        return None
    d = json.load(open(ruta, encoding='utf-8'))
    return None if d.get('sin_original') else d


def tiempos_filas(plan):
    return {f['n']: (f['s'], f['e']) for e in plan for f in e['filas']}


def anclas(mov, plan, dur_u):
    """[(segundo del original, segundo nuestro)] crecientes en los dos."""
    T = tiempos_filas(plan)
    bloque = {f['n']: (f.get('bloque') or '').upper() for f in mov.get('filas') or []}
    dur_o = float(mov['duracion'])
    cola = [T[n][0] for n in T if bloque.get(n, '').startswith(CABEZA)]
    fin_cuerpo = min(cola) if cola else dur_u
    pts = [(0.0, 0.0)]
    fr = mov.get('frases') or []
    if mov.get('parejas'):
        grupos = []
        for j, n in mov['parejas']:
            if n not in T or j >= len(fr):
                continue
            if grupos and grupos[-1][2] == n:
                grupos[-1][1] = max(grupos[-1][1], fr[j]['e'])
            else:
                grupos.append([fr[j]['s'], fr[j]['e'], n])
        for os_, oe, n in grupos:
            pts += [(os_, T[n][0]), (oe, T[n][1])]
        o, u = pts[-1]
        pts.append((dur_o, fin_cuerpo if u < fin_cuerpo else min(dur_u, u + (dur_o - o))))
    else:
        hook = [T[n][1] for n in T if bloque.get(n) == 'HOOK']
        if mov.get('hook_hasta_s') and hook:
            pts.append((float(mov['hook_hasta_s']), max(hook)))
        pts.append((dur_o, fin_cuerpo))
    out = []
    for o, u in sorted(pts, key=lambda p: (p[0], p[1])):
        if not out or (o - out[-1][0] >= 0.1 and u - out[-1][1] >= 0.05):
            out.append((round(o, 3), round(u, 3)))
    return out


def mapea(t, A):
    if t < A[0][0] or t > A[-1][0]:
        return None
    for (o0, u0), (o1, u1) in zip(A, A[1:]):
        if o0 <= t <= o1:
            return u0 + (t - o0) * (u1 - u0) / (o1 - o0)
    return None


def golpes(mov, plan, R, es_video):
    """(golpes, eventos mapeados, anclas). golpes = [{id, tipo: entrada|paso, t, d, f, nivel?, o, de}]."""
    A = anclas(mov, plan, float(R['duracion']))
    ev = []
    for e in mov.get('eventos') or []:
        x = dict(e, u=None if mapea(e['t'], A) is None else round(mapea(e['t'], A), 3))
        ev.append(x)
    T = tiempos_filas(plan)
    hook = [T[f['n']][1] for f in mov.get('filas') or [] if (f.get('bloque') or '').upper() == 'HOOK' and f['n'] in T]
    fin_hook = max(hook) if hook else plan[0]['e']      # el hook son sus filas, no la escena 0 entera
    G, ultimo, nivel = [], {}, {}
    for e in ev:
        if e['u'] is None or e['tipo'] == 'corte':
            continue
        u0 = mapea(e['t0'], A)
        u0 = e['u'] if u0 is None else u0
        # justo antes de un corte nuestro, el movimiento es la entrada de la escena que empieza
        k = next((i for i, x in enumerate(plan) if i and abs(u0 - x['s']) <= 0.4), None)
        if k is None:
            k = next((i for i, x in enumerate(plan) if x['s'] <= u0 < x['e']), None)
        if k is None or e['u'] < fin_hook + 0.3:
            continue
        esc = plan[k]
        if es_video(esc) or esc['e'] - esc['s'] < 0.7:
            continue
        d_o = max(1.0 / FPS, e['t1'] - e['t0'])
        f = round(min(1.0, max(0.45, (e.get('escala', 1.0) - 1) / 0.3 if e['tipo'] == 'zoom' else 0.5 + (e['fuerza'] - 10) / 25)), 2)
        de = f'{e["tipo"]} del original en {e["t"]:.2f} s'
        if k and abs(u0 - esc['s']) <= 0.4:
            if any(g['id'] == esc['id'] for g in G):
                continue
            d = min(12, max(4, round(d_o * FPS))) / FPS
            G.append({'id': esc['id'], 'tipo': 'entrada', 't': round(esc['s'] + d, 3), 'd': round(d, 3), 'f': f,
                      'o': e['t'], 'de': de})
            ultimo[esc['id']] = esc['s'] + d
            continue
        u = e['u']
        if not max(esc['s'], fin_hook) + 0.3 < u < esc['e'] - 0.3 or u - ultimo.get(esc['id'], -9) < 0.5:
            continue
        cerca = [p['s'] for p in R['palabras'] if max(esc['s'], fin_hook) + 0.3 < p['s'] < esc['e'] - 0.3 and abs(p['s'] - u) <= 0.3]
        if cerca:
            u = min(cerca, key=lambda s: abs(s - u))
        d = 1.0 / FPS if e['tipo'] == 'zoom' else min(0.6, d_o)
        ahora = nivel.get(esc['id'], 1.0)
        if e.get('direccion') == 'dentro':
            nuevo = 1.06 if ahora == 1.0 else 1.12           # más cerca, como el suyo
        elif e.get('direccion') == 'fuera':
            if ahora == 1.0:
                continue                                     # más lejos que el plano entero no se puede: no se inventa otro
            nuevo = 1.0
        else:
            nuevo = 1.06 if ahora == 1.0 else 1.0
        nivel[esc['id']] = nuevo
        G.append({'id': esc['id'], 'tipo': 'paso', 't': round(u, 3), 'd': round(d, 3), 'f': 0.45,
                  'nivel': nuevo, 'o': e['t'], 'de': de})
        ultimo[esc['id']] = u
    return sorted(G, key=lambda g: g['t']), ev, A


def guarda_mapa(P, mov, A, ev, G, plan):
    n = {k: sum(1 for e in ev if e['tipo'] == k) for k in ('movimiento', 'zoom', 'corte')}
    d = {'alineado': mov.get('alineado'), 'anclas': A, 'eventos': ev, 'golpes': G,
         'inicios_escena': [e['s'] for e in plan],
         'resumen': f'{len(G)} golpes copiados de {n["movimiento"]} movimientos y {n["zoom"]} zooms de corte del original '
                    f'({n["corte"]} cortes secos, que no llevan golpe)'}
    os.makedirs(os.path.join(P, 'original'), exist_ok=True)
    json.dump(d, open(os.path.join(P, 'original', 'mapa.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return d['resumen']
