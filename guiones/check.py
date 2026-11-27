#!/usr/bin/env python3
"""Check determinista de un guion (sin IA, sin red): estructura, ficha, filas válidas, palabra de COMENTA única en la
cuenta, palabras habladas y palabras prohibidas. Lo usan escribir.py y revisar.py, y el propio Claude al escribir.

Uso:
    python3 guiones/check.py --cuenta ejemplo                      # todos los NN-*.md de rutas.guiones
    python3 guiones/check.py --cuenta ejemplo 52-split.md [...]    # esos archivos
    python3 guiones/check.py --yaml /tmp/c.yaml --dir /tmp/g --json archivo.md

--dir añade carpetas donde buscar otros guiones de la cuenta (para que la palabra no se repita).
Sale con 1 si algún archivo tiene errores. Los avisos no hacen fallar.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from guiones.comun import (DINAMICAS, archivos_guion, argumentos_cuenta, cargar_cuenta, caras_de,  # noqa: E402
                           inventario, sin_tildes)

SECCIONES = ['FICHA', 'HOOK', 'CUERPO', 'COMENTA', 'SIGUENOS']
OPCIONALES = {'SIGUENOS'}        # Decisión 22-nov-2026: el final, corto; el síguenos, si va, es una frase de remate
FICHA_OBLIGATORIA = ['REFERENCIA', 'HOOK DEL ORIGINAL', 'NUESTRO HOOK', 'CAMBIOS EN EL HOOK', 'ANALOGIAS DEL ORIGINAL',
                     'PALABRA DE COMENTA', 'LEAD MAGNET', 'LO QUE PROMETE EL COMENTA', 'FUENTES']
COMENTA_RE = re.compile(r'(?i:\bcomenta)\s+[«"]?([A-ZÁÉÍÓÚÜÑ0-9]{2,})\b')
# Decisión 19-nov-2026: los primeros 10 s los dice solo el que explica. Una voz típica dice de 35 a 51 palabras en 10 s
# (mediana 42, medido en los proyectos 010-032): con 50 delante, el otro entra pasados los 10 s.
PALABRAS_SOLO_EXPLICA = 50
CIFRA_RE = re.compile(r'\d+(?:[.,]\d+)?\s*(?:%|€|\$|£|EUR\b|USD\b)|\d{1,3}(?:\.\d{3})+')


def norm(s):
    return sin_tildes(s).upper().strip()


def palabras(s):
    return [w for w in re.split(r'\s+', re.sub(r'[^\wÁÉÍÓÚÜÑáéíóúüñ%€$\s-]', ' ', s)) if w and re.search(r'\w', w)]


def oraciones(s):
    return [o.strip() for o in re.split(r'(?<=[.!?…])\s+', s) if o.strip()]


def campo(pantalla, nombre):
    pantalla = re.sub(r'"[^"]*"|“[^”]*”', '""', pantalla)   # lo que va entre comillas (el TEXTO) no cuenta
    m = re.search(r'(?<![A-ZÁÉÍÓÚÑ])' + nombre + r':\s*(.+?)\s*(?:\.\s|\.$|$)', pantalla)
    return m.group(1).strip() if m else None


def leer(path):
    """Parte el guion en título, estado, leyenda, ficha (etiqueta → texto) y filas por sección."""
    lineas = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    g = {'titulo': None, 'estado': None, 'leyenda': None, 'secciones': [], 'ficha': {}, 'ficha_txt': {}, 'filas': {}}
    i = next((k for k, l in enumerate(lineas) if l.startswith('# ')), None)
    if i is None:
        return g, lineas
    g['titulo'] = lineas[i][2:].strip()
    parrafos, k = [], i + 1
    while k < len(lineas) and not lineas[k].startswith('## '):
        if lineas[k].strip():
            parrafos.append(lineas[k].strip())
        k += 1
    g['estado'] = parrafos[0] if parrafos else None
    g['leyenda'] = ' '.join(parrafos[1:]) if len(parrafos) > 1 else None
    actual, etiqueta = None, None
    for l in lineas[k:]:
        if l.startswith('## '):
            actual = norm(l[3:])
            g['secciones'].append(actual)
            g['filas'].setdefault(actual, [])
            continue
        if actual == 'FICHA':
            m = re.match(r'^- \*\*([^*]+)\*\*\s*(.*)$', l)
            if m:
                etiqueta = norm(m.group(1)).rstrip(':').strip()
                g['ficha'][etiqueta] = m.group(2).lstrip(':').strip()
                g['ficha_txt'][etiqueta] = [l]
            elif etiqueta and l.strip():
                g['ficha_txt'][etiqueta].append(l)
        elif actual and l.lstrip().startswith('|'):
            if re.match(r'^\s*\|\s*-', l) or ('VOZ' in l and 'PANTALLA' in l and len(l) < 40):
                continue
            g['filas'][actual].append(l)
    return g, lineas


def ficha_de(g, prefijo):
    for k, v in g['ficha'].items():
        if k.startswith(prefijo):
            return k, v
    return None, None


def revisar_archivo(path, cuenta, otros_dirs=()):
    path = Path(path)
    errores, avisos = [], []
    E, A = errores.append, avisos.append
    g, _ = leer(path)

    # ---- título, estado y leyenda
    if not g['titulo'] or not re.match(r'Guion \d+ · .+', g['titulo']):
        E('el título tiene que ser «# Guion NN · <tema>»')
    if not g['estado']:
        E('falta la línea de estado bajo el título')
    elif 'NO SE PUBLICA' in norm(g['estado']):
        E('el estado no puede llevar «no se publica»')
    if cuenta.aviso_legal and norm(cuenta.aviso_legal) not in norm(g['leyenda'] or ''):
        E(f'la leyenda bajo el título no lleva el aviso legal: «{cuenta.aviso_legal}»')

    # ---- secciones
    presentes = [s for s in g['secciones'] if s in SECCIONES]
    for s in SECCIONES:
        if s not in g['secciones'] and s not in OPCIONALES:
            E(f'falta la sección «## {s.title() if s != "SIGUENOS" else "SÍGUENOS"}»')
    if presentes != [s for s in SECCIONES if s in presentes]:
        E(f'las secciones van en este orden: Ficha, HOOK, CUERPO, COMENTA, SÍGUENOS (están: {", ".join(g["secciones"])})')
    otras = [s for s in g['secciones'] if s not in SECCIONES]
    if otras:
        E(f'secciones de más (solo van Ficha, HOOK, CUERPO, COMENTA, SÍGUENOS): {", ".join(otras)}')

    # ---- ficha
    for clave in FICHA_OBLIGATORIA:
        if ficha_de(g, clave)[0] is None:
            E(f'a la ficha le falta «{clave.capitalize()}»')
    _, din = ficha_de(g, 'DINAMICA')
    dinamica = next((d for d in DINAMICAS if din and norm(din).lower().startswith(d.upper().lower())), None)
    if din is None:
        A('la ficha no dice la dinámica («- **Dinámica:** …»): uso la de la cuenta')
    dinamica = dinamica or cuenta.dinamica
    k, _ = ficha_de(g, 'LEAD MAGNET')
    if k:
        n = sum(1 for l in g['ficha_txt'][k] if re.match(r'^\s+\d+\.\s', l))
        if not 5 <= n <= 8:
            E(f'el índice del lead magnet tiene {n} puntos (van de 5 a 8)')
    k, _ = ficha_de(g, 'FUENTES')
    if k and 'http' not in ' '.join(g['ficha_txt'][k]):
        E('las fuentes de la ficha no llevan ninguna URL')
    _, pal_ficha = ficha_de(g, 'PALABRA DE COMENTA')
    pal_ficha = re.match(r'[«"]?([^\s(«»".,;]+)', pal_ficha or '')
    pal_ficha = pal_ficha.group(1) if pal_ficha else None

    # ---- personajes de la dinámica
    explica, otro = cuenta.reparto(dinamica)
    en_juego = [p for p in (explica, otro) if p]
    por_et = {p['etiqueta']: p for p in en_juego}
    planos_ok = set(por_et) | ({'los dos'} if otro else set())
    caras = {p['etiqueta']: caras_de(p) for p in en_juego}
    if any(c is None for c in caras.values()):
        A('no sé las caras de algún personaje (sin rig, caras.json ni «Caras:» en la CARTA): no las compruebo')

    # ---- filas
    voz_total, texto_todo, ultimo = [], [], None
    antes_del_otro, entro_otro = 0, False     # palabras del que explica antes de la primera fila (o plano) del otro
    seguidas = []                              # filas seguidas con mote o insulto, alternando quién habla
    motes = [sin_tildes(x).lower() for x in getattr(cuenta, 'insultos', []) or []]
    filas_con_mote = []                        # Decisión 22-nov-2026: como mucho dos piques, y con información
    for sec in SECCIONES[1:]:
        filas = g['filas'].get(sec, [])
        if sec in g['secciones'] and not filas:
            E(f'la sección {sec} no tiene filas')
        for n, l in enumerate(filas, 1):
            celdas = [c.strip() for c in l.strip().strip('|').split('|')]
            donde = f'{sec} fila {n}'
            if len(celdas) != 2:
                E(f'{donde}: tiene {len(celdas)} columnas (van VOZ | PANTALLA, sin «|» dentro)')
                continue
            voz, pantalla = celdas
            m = re.match(r'^([A-Za-z0-9ÁÉÍÓÚÑ]+):\s*(.+)$', voz)
            if not m or m.group(1) not in por_et:
                E(f'{donde}: la VOZ tiene que empezar por {" o ".join(e + ":" for e in por_et)}')
                continue
            et, dicho = m.group(1), m.group(2)
            ultimo = et
            voz_total.append(dicho)
            texto_todo.append(dicho + ' ' + pantalla)
            sin_comillas = re.sub(r'"[^"]*"|“[^”]*”', '""', pantalla)
            for c in ('ESCENA', 'TEXTO', 'PLANO', 'CARA'):
                if c + ':' not in sin_comillas:
                    E(f'{donde}: a la PANTALLA le falta {c}:')
            plano = campo(pantalla, 'PLANO')
            if plano is not None:
                if plano not in planos_ok:
                    E(f'{donde}: PLANO «{plano}» no vale (vale {", ".join(sorted(planos_ok))})')
                elif plano != 'los dos' and plano != et:
                    E(f'{donde}: habla {et} y el PLANO es {plano}')
            for nombre, quien in (('CARA', et), ('ESCUCHA', next((e for e in por_et if e != et), None))):
                v = campo(pantalla, nombre)
                if v is None:
                    continue
                if quien is None:
                    A(f'{donde}: ESCUCHA en un guion de un solo personaje')
                    continue
                validas = caras.get(quien)
                for cara in [sin_tildes(x).strip().lower() for x in v.split('>')]:
                    if validas is not None and cara not in validas:
                        E(f'{donde}: {nombre} «{cara}» no es una cara de {por_et[quien]["nombre"]} ({", ".join(sorted(validas))})')
            if otro and not entro_otro and sec in ('HOOK', 'CUERPO'):
                if et != explica['etiqueta'] or plano == 'los dos':
                    entro_otro = True
                    if antes_del_otro < PALABRAS_SOLO_EXPLICA:
                        E(f'{donde}: {por_et[et]["nombre"] if et != explica["etiqueta"] else "los dos"} entra con solo '
                          f'{antes_del_otro} palabras de {explica["nombre"]} delante: los primeros 10 s son solo de '
                          f'{explica["nombre"]} (hacen falta {PALABRAS_SOLO_EXPLICA}; Decisión 19-nov-2026)')
                else:
                    antes_del_otro += len(palabras(dicho))
            pica = any(re.search(r'(?<![a-z])' + re.escape(m) + r'(?![a-z])', sin_tildes(dicho).lower()) for m in motes)
            if pica and otro:
                filas_con_mote.append(donde)
            if otro and et != explica['etiqueta'] and re.match(r'^[¿¡«"]*(Ojo, que|Hombre,|Bueno, tampoco)', dicho):
                A(f'{donde}: «{dicho[:40]}…» suena a rebajar la idea del vídeo (Decisión 22-nov-2026: eso no se hace más)')
            if pica and otro and (not seguidas or seguidas[-1][0] != et):
                seguidas.append((et, donde))
                if len(seguidas) == 3:
                    E(f'{donde}: tercera réplica con pique seguida ({", ".join(d for _, d in seguidas)}): cada pique es una '
                      f'frase de cada uno y listo (decisión 19-nov-2026)')
            elif not pica:
                seguidas = []
            if sec == 'HOOK' and et != explica['etiqueta']:
                E(f'{donde}: el hook lo dice siempre {explica["nombre"]} ({explica["etiqueta"]}:)')
            for o in oraciones(dicho):
                np = len(palabras(o))
                if np < 4:
                    A(f'{donde}: oración de {np} palabras («{o}»): la voz sintética las dice mal')
                if sec != 'HOOK' and re.match(r'^[¿¡«"]*Y\b', o):
                    A(f'{donde}: oración que empieza por «Y» («{o[:40]}…»): la voz sintética la come')
                if re.match(r'^[¿¡«"]*Tú\b', o):
                    A(f'{donde}: oración que empieza por «Tú»: ponle «Pues» delante')
            if sec in ('HOOK', 'CUERPO') and CIFRA_RE.search(pantalla) and 'FUENTE' not in norm(pantalla):
                A(f'{donde}: hay cifra en pantalla sin «Fuente»')

    # ---- COMENTA: una palabra, la de la ficha, única en la cuenta
    voz_comenta = ' '.join(c for l in g['filas'].get('COMENTA', []) for c in [l.strip().strip('|').split('|')[0]])
    dichas = {norm(w).replace(' ', '') for w in COMENTA_RE.findall(voz_comenta)}
    dichas = {re.sub(r'[^A-Z0-9]', '', w) for w in dichas}
    palabra = None
    if not dichas:
        E('en COMENTA no se pide comentar una palabra en mayúsculas («comenta PALABRA»)')
    elif len(dichas) > 1:
        E(f'en COMENTA se piden varias palabras ({", ".join(sorted(dichas))}): va UNA')
    else:
        palabra = dichas.pop()
        if pal_ficha and cuenta.normalizar_palabra(pal_ficha) != palabra:
            E(f'la palabra de la ficha ({pal_ficha}) no es la que se dice en COMENTA ({palabra})')
        pant = ' '.join(l.strip().strip('|').split('|')[-1] for l in g['filas'].get('COMENTA', []))
        if palabra not in re.sub(r'[^A-Z0-9 ]', '', norm(pant)):
            A(f'la PANTALLA de COMENTA no enseña la palabra {palabra}')
    palabra = palabra or (cuenta.normalizar_palabra(pal_ficha) if pal_ficha else None)
    otras_secciones = ' '.join(c for s in ('HOOK', 'CUERPO', 'SIGUENOS') for l in g['filas'].get(s, [])
                               for c in [l.strip().strip('|').split('|')[0]])
    if COMENTA_RE.search(otras_secciones):
        E('se pide comentar fuera de la sección COMENTA')
    if palabra:
        dirs = [d for d in [cuenta.guiones, path.parent, *otros_dirs] if d]
        for otro_g in inventario(*dirs):
            if Path(otro_g['archivo']).resolve() == path.resolve() or not otro_g['palabra']:
                continue
            if cuenta.normalizar_palabra(otro_g['palabra']) == palabra:
                E(f'la palabra {palabra} ya la usa {Path(otro_g["archivo"]).name}')

    # ---- SÍGUENOS
    if len(filas_con_mote) > 4:
        A(f'{len(filas_con_mote)} filas con mote o insulto ({", ".join(filas_con_mote)}): como mucho dos piques por vídeo, '
          f'y cada uno con información (decisión 22-nov-2026)')
    if len(palabras(voz_comenta)) > 35:
        A(f'el COMENTA tiene {len(palabras(voz_comenta))} palabras: en una fila y corto, que la gente se salta el final')
    filas_sig = g['filas'].get('SIGUENOS', [])
    voz_sig = ' '.join(l.strip().strip('|').split('|')[0] for l in filas_sig)
    if len(filas_sig) > 1 or len(palabras(voz_sig)) > 18:
        A(f'el SÍGUENOS tiene {len(filas_sig)} filas y {len(palabras(voz_sig))} palabras: si va, es una sola frase de remate '
          f'(decisión 22-nov-2026)')
    if 'SIGUENOS PARA MAS' in norm(voz_sig):
        E('«síguenos para más» no vale: el síguenos lleva un chascarrillo del tema')
    if filas_sig and otro and ultimo and ultimo != otro['etiqueta'] and dinamica in ('dupla-mal', 'dupla-bien'):
        A(f'la última frase no es de {otro["nombre"]} (la receta le da el remate)')

    # ---- palabras habladas y prohibidas
    n_pal = sum(len(palabras(v)) for v in voz_total)
    dur = float(cuenta.estilo.get('duracion_max_s') or 90)
    # Decisión 22-nov-2026: entre 110 y 150 palabras, sin pasar de duracion_max_s (45 s por defecto)
    if n_pal < 90:
        E(f'{n_pal} palabras habladas: muy corto')
    elif n_pal > max(dur * 3.6, 165):
        E(f'{n_pal} palabras habladas: no cabe en {dur:.0f} s')
    elif n_pal > 150 or n_pal < 110:
        A(f'{n_pal} palabras habladas (lo normal, 110-150)')
    todo = sin_tildes(' '.join(texto_todo)).lower()
    for p in cuenta.prohibidas:
        if re.search(r'(?<![a-z0-9])' + re.escape(sin_tildes(p).lower()) + r'(?![a-z0-9])', todo):
            E(f'palabra prohibida en voz o pantalla: «{p}»')

    return {'archivo': str(path), 'ok': not errores, 'errores': errores, 'avisos': avisos, 'dinamica': dinamica,
            'palabra': palabra, 'palabras_habladas': n_pal}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos_cuenta(ap)
    ap.add_argument('archivos', nargs='*')
    ap.add_argument('--dir', action='append', default=[], help='otra carpeta con guiones de la cuenta')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    cuenta = cargar_cuenta(a.cuenta, a.yaml)
    archivos = [Path(x) for x in a.archivos] or archivos_guion(cuenta.guiones, recursivo=False)
    res = [revisar_archivo(f, cuenta, a.dir) for f in archivos]
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        for r in res:
            print(f'{"OK   " if r["ok"] else "MAL  "} {Path(r["archivo"]).name} · {r["dinamica"]} · '
                  f'{r["palabra"] or "sin palabra"} · {r["palabras_habladas"]} palabras')
            for e in r['errores']:
                print('   ERROR', e)
            for w in r['avisos']:
                print('   aviso', w)
    sys.exit(0 if all(r['ok'] for r in res) else 1)


if __name__ == '__main__':
    main()
