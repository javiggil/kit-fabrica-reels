#!/usr/bin/env python3
"""Contenido de un vídeo: el lead magnet, el caption, el texto de la portada y su revisión (común a todas las cuentas).

No hay OK humano: la puerta es `motor/verificar-magnet.mjs` (con el aviso legal y las prohibidas de cuenta.yaml) más
un revisor independiente
(`claude -p` con Sonnet y WebFetch) que abre cada fuente. Si algo falla hay UNA ronda de arreglo; si sigue
fallando, el vídeo queda aplazado y su hueco lo ocupa otro con el magnet OK.

    preparar(guion, nn, slug, dir) → dir/magnet.md, caption.txt, portada.json, revision.json, contenido.json
                                    y, con embudo.textos_por_video, textos.json (las respuestas del bot de ese vídeo,
                                    motor/textos_video.py; si no pasan, el vídeo usa las de la cuenta)

El código de 12 hex de la URL del magnet se genera UNA vez y se guarda en el manifiesto del vídeo antes de
escribir nada: no cambia nunca (si la web ya tenía la key con otro código, manda el de la web; ver web.py).

Los prompts son motor/prompts/{magnet,caption,revisor}.md con los marcadores de la cuenta ({{MARCA}}, {{AVISO_LEGAL}},
{{PROHIBIDAS}}, {{REGLAS_PORTADA}}…); la doctrina (prompts/doctrina-magnet.md) se rellena con la cuenta y se deja en la
carpeta del vídeo (doctrina.md), que es la que leen los tres.

Uso:
    python3 -m motor.contenido --cuenta ejemplo --manifiesto <NN-slug>.json --dir <carpeta>
    python3 -m motor.contenido ... --solo-verificar      # vuelve a pasar la puerta sin escribir nada
    python3 -m motor.contenido ... --sin-revisor         # solo el verificador (para probar prompts deprisa)
"""
import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

MOTOR = Path(__file__).resolve().parent
RAIZ = MOTOR.parent
PROMPTS = MOTOR / 'prompts'
VERIFICADOR = MOTOR / 'verificar-magnet.mjs'
NODE = os.environ.get('NODE') or shutil.which('node') or 'node'
MODELO_ESCRITOR = os.environ.get('FABRICA_MODELO_ESCRITOR', 'opus')
MODELO_REVISOR = os.environ.get('FABRICA_MODELO_REVISOR', 'sonnet')
TIMEOUT_ESCRITOR = 40 * 60
TIMEOUT_REVISOR = 40 * 60
# Los gráficos de cada magnet (bloques ```grafico, embudo/modulo/graficos.ts): la puerta pide al menos estos
MIN_GRAFICOS = int(os.environ.get('FABRICA_MIN_GRAFICOS', '2'))
# El escritor solo lee y escribe en su carpeta; el revisor, además, abre las fuentes (WebFetch). Sin Bash ni git.
HERR_ESCRITOR = ['Read', 'Write', 'Edit', 'Glob', 'Grep']
HERR_REVISOR = ['Read', 'Write', 'Glob', 'Grep', 'WebFetch']

if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402
from motor.claude_headless import ejecutar, rellenar  # noqa: E402


def C():
    return _cuenta.actual()


# ── Utilidades ───────────────────────────────────────────────────────────────────────────────────────

def normalizar(palabra):
    """La misma que la web: mayúsculas, sin tildes, sin puntuación ni espacios de más (MILLÓN == MILLON)."""
    return _cuenta.normalizar_palabra(palabra)


def doctrina(dir_):
    """prompts/doctrina-magnet.md rellena con la cuenta, en dir_/doctrina.md (la leen escritor, caption y revisor)."""
    ruta = Path(dir_) / 'doctrina.md'
    ruta.write_text(rellenar((PROMPTS / 'doctrina-magnet.md').read_text(encoding='utf-8'), C().placeholders()),
                    encoding='utf-8')
    return ruta


def log(msg):
    print(f'[{datetime.now():%H:%M:%S}] {msg}', flush=True)


def leer_json(ruta, defecto=None):
    try:
        return json.loads(Path(ruta).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(ruta, datos):
    ruta = Path(ruta)
    tmp = ruta.with_suffix(ruta.suffix + '.tmp')
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(ruta)


def leer_ficha(guion):
    """La ficha del guion: palabra de COMENTA, título e índice del lead magnet, lo que promete el comenta,
    las URLs de las fuentes y el texto entero de la ficha (para pegarlo en los prompts)."""
    lineas = Path(guion).read_text(encoding='utf-8').splitlines()
    ini = next((i for i, l in enumerate(lineas) if re.match(r'^##\s+Ficha', l, re.I)), 0)
    fin = next((i for i, l in enumerate(lineas) if i > ini and l.startswith('## ')), len(lineas))
    ficha = lineas[ini:fin]
    texto = '\n'.join(ficha)
    m = re.search(r'\*\*Palabra de COMENTA:\*\*\s*([A-ZÁÉÍÓÚÜÑ0-9]+)', texto)
    palabra = m.group(1) if m else None
    m = re.search(r'\*\*Lead magnet:\*\*\s*«([^»]+)»', texto)
    titulo = m.group(1) if m else None
    indice = []
    i_lead = next((i for i, l in enumerate(ficha) if '**Lead magnet:**' in l), None)
    if i_lead is not None:
        for l in ficha[i_lead + 1:]:
            m = re.match(r'^\s+(\d+)\.\s+(.*)$', l)
            if m:
                indice.append(m.group(2).strip())
            elif l.startswith('- **'):
                break
    m = re.search(r'\*\*(?:Lo que promete el comenta|Qué promete el COMENTA)[^*]*\*\*\s*(.*)', texto, re.I)
    promesa = m.group(1).strip() if m else None
    urls = []
    i_f = next((i for i, l in enumerate(ficha) if re.match(r'^- \*\*Fuentes', l, re.I)), None)
    if i_f is not None:
        for j, l in enumerate(ficha[i_f:]):
            if j and l.startswith('- **'):
                break
            for u in re.findall(r'https?://[^\s)»>,]+', l):
                u = re.sub(r'[.;:)\]]+$', '', u)
                if u not in urls:
                    urls.append(u)
    titulo_guion = lineas[0].lstrip('# ').strip() if lineas else ''
    return {'titulo_guion': titulo_guion, 'palabra': palabra, 'titulo': titulo, 'indice': indice,
            'promesa': promesa, 'urls': urls, 'texto': texto}


def limpiar_guion(texto):
    """Quita las líneas de guiones.quitar_lineas de la cuenta (p. ej. una línea de estado que diga que el vídeo no se
    publica), para que ningún `claude -p` se niegue a escribir para un vídeo que cree privado."""
    return C().quitar_lineas(texto).rstrip('\n') + '\n'


def asegurar_codigo(manifiesto):
    """El código de 12 hex del magnet: si el manifiesto ya lo tiene, ese; si no, uno nuevo que se guarda YA,
    antes de escribir nada, para que un corte a mitad no genere otro."""
    datos = leer_json(manifiesto, {})
    codigo = datos.get('codigo')
    if codigo and re.fullmatch(r'[0-9a-f]{12}', codigo):
        return codigo
    codigo = secrets.token_hex(6)
    datos['codigo'] = codigo
    escribir_json(manifiesto, datos)
    log(f'código nuevo del magnet guardado en {Path(manifiesto).name}')
    return codigo


def actualizar_manifiesto(manifiesto, **campos):
    if not manifiesto:
        return
    datos = leer_json(manifiesto, {})
    datos.update(campos)
    escribir_json(manifiesto, datos)


# ── La puerta ────────────────────────────────────────────────────────────────────────────────────────

def verificar(dir_, guion, palabra, key, codigo, min_graficos=None):
    """verificar-magnet.mjs → dict {ok, salida, graficos, fallos, avisos}. Deja verificacion.json en dir_."""
    dir_ = Path(dir_)
    cmd = [NODE, str(VERIFICADOR), str(dir_ / 'magnet.md'), str(guion)]
    if (dir_ / 'caption.txt').exists():
        cmd.append(str(dir_ / 'caption.txt'))
    c = C()
    cmd += ['--palabra', palabra, '--key', key, '--codigo', codigo, '--aviso', c.aviso_legal,
            '--prohibidas', json.dumps(c.prohibidas, ensure_ascii=False), '--json',
            '--min-graficos', str(MIN_GRAFICOS if min_graficos is None else min_graficos)]
    # los nombres que el público no lee (cuenta.yaml → nombre_publico): magnet, gráficos, caption y portada
    if getattr(c, 'nombres_prohibidos', None):
        cmd += ['--nombres-prohibidos', json.dumps(c.nombres_prohibidos, ensure_ascii=False)]
    portada = (leer_json(dir_ / 'portada.json', {}) or {}).get('portada_texto')
    if portada:
        cmd += ['--portada', portada]
    if not (dir_ / 'magnet.md').exists():
        r = {'ok': False, 'salida': 1, 'fallos': [{'tipo': 'formato', 'detalle': 'no hay magnet.md'}], 'avisos': []}
    else:
        p = subprocess.run(cmd, capture_output=True, text=True)
        try:
            r = json.loads(p.stdout)
        except json.JSONDecodeError:
            r = {'ok': False, 'salida': p.returncode, 'avisos': [],
                 'fallos': [{'tipo': 'formato', 'detalle': f'el verificador no devolvió JSON: {p.stderr[-300:]}'}]}
    escribir_json(dir_ / 'verificacion.json', r)
    return r


def es_del_caption(detalle):
    return 'caption' in detalle


# ── Los pasos con claude -p ──────────────────────────────────────────────────────────────────────────

def _texto_arreglos(fallos, que):
    if not fallos:
        return ''
    lista = '\n'.join(f'- {f}' for f in fallos)
    return (f'## ARREGLO (segunda y última ronda)\n\nYa hay un {que} en el fichero de salida que NO pasó la '
            f'puerta. Léelo y arregla exactamente esto, sin recortar ni reescribir lo que está bien '
            f'(amplía si hace falta):\n\n{lista}\n\nSi un fallo es una cifra que la fuente no dice, cámbiala '
            f'por lo que dice la fuente o quítala (y que el texto siga teniendo sentido). Si una fuente no '
            f'deja leerse, no cuenta como fallo.')


def escribir_magnet(dir_, base, arreglos=None):
    salida = Path(dir_) / 'magnet.md'
    r = ejecutar(PROMPTS / 'magnet.md', {**C().placeholders(), **base, 'SALIDA': salida,
                 'ARREGLOS': _texto_arreglos(arreglos, 'magnet')},
                 cwd=dir_, add_dirs=[], modelo=MODELO_ESCRITOR, permisos='acceptEdits',
                 salida_esperada=salida, timeout=TIMEOUT_ESCRITOR, herramientas=HERR_ESCRITOR)
    return salida.exists(), r


def escribir_caption(dir_, base, arreglos=None):
    """El caption y el texto de la portada en caption.json; de ahí salen caption.txt y portada.json."""
    salida = Path(dir_) / 'caption.json'
    r = ejecutar(PROMPTS / 'caption.md', {**C().placeholders(), **base, 'SALIDA': salida, 'MAGNET': Path(dir_) / 'magnet.md',
                 'ARREGLOS': _texto_arreglos(arreglos, 'caption')},
                 cwd=dir_, add_dirs=[], modelo=MODELO_ESCRITOR, permisos='acceptEdits',
                 salida_esperada=salida, timeout=TIMEOUT_ESCRITOR, herramientas=HERR_ESCRITOR)
    datos = leer_json(salida)
    if not datos or not datos.get('caption'):
        return False, r
    caption = datos['caption'].replace('\r', '').strip() + '\n'
    (Path(dir_) / 'caption.txt').write_text(caption)
    escribir_json(Path(dir_) / 'portada.json', {'portada_texto': (datos.get('portada_texto') or '').strip(),
                                               'palabras_busqueda': datos.get('palabras_busqueda') or []})
    return True, r


def revisar(dir_, base):
    salida = Path(dir_) / 'revision.json'
    if salida.exists():
        salida.unlink()
    r = ejecutar(PROMPTS / 'revisor.md', {**C().placeholders(), **base, 'SALIDA': salida, 'MAGNET': Path(dir_) / 'magnet.md',
                 'CAPTION': Path(dir_) / 'caption.txt'},
                 cwd=dir_, add_dirs=[], modelo=MODELO_REVISOR, permisos='acceptEdits',
                 salida_esperada=salida, timeout=TIMEOUT_REVISOR, herramientas=HERR_REVISOR)
    datos = leer_json(salida)
    if not isinstance(datos, dict) or 'veredicto' not in datos:
        return {'veredicto': 'fallo', 'fallos': ['el revisor no dejó un revision.json válido'], 'avisos': [],
                'caption': {'estado': 'ok'}, '_claude': _resumen_claude(r)}
    return datos


def _resumen_claude(r):
    """rc y error de una llamada, venga del claude_headless de verdad (Resultado) o del respaldo (dict)."""
    if isinstance(r, dict):
        return {'rc': r.get('rc'), 'error': (r.get('error') or '')[-300:]}
    return {'rc': getattr(r, 'rc', None), 'error': (getattr(r, 'error', '') or '')[-300:]}


def _fallos_de(verif, revision):
    """Reparte los fallos entre el magnet y el caption."""
    f_magnet, f_caption = [], []
    for f in verif.get('fallos', []):
        (f_caption if es_del_caption(f['detalle']) else f_magnet).append(f['detalle'])
    if revision is not None:
        cap = revision.get('caption') or {}
        if cap.get('estado') == 'fallo':
            f_caption.append(f"revisor: {cap.get('nota') or 'el caption no casa con el magnet'}")
        for f in revision.get('fallos', []):
            if not (cap.get('estado') == 'fallo' and 'caption' in f.lower()):
                f_magnet.append(f'revisor: {f}')
    return f_magnet, f_caption


def textos_del_video(dir_, guion, ficha, palabra, manifiesto):
    """motor/textos_video.py con el título de la guía ya escrita. Nunca aplaza el vídeo."""
    from motor import textos_video, web
    try:
        titulo = web.leer_magnet(Path(dir_) / 'magnet.md')[0].get('title')
    except Exception:  # noqa: BLE001
        titulo = ficha.get('titulo')
    return textos_video.generar(dir_, guion, ficha, palabra, titulo, manifiesto=manifiesto, modelo=MODELO_ESCRITOR)


# ── preparar ─────────────────────────────────────────────────────────────────────────────────────────

def preparar(guion, nn, slug, dir, palabra=None, manifiesto=None, sin_revisor=False, solo_verificar=False):
    """Magnet + caption + portada_texto + revisión de un vídeo. Devuelve el resumen (también en
    dir/contenido.json) con estado 'contenido_ok' o 'aplazado' y lo apunta en el manifiesto."""
    dir_ = Path(dir)
    dir_.mkdir(parents=True, exist_ok=True)
    nn = f'{int(nn):02d}'
    key = f'vid{nn}'
    video = f'{nn}-{slug}' if not str(slug).startswith(nn) else str(slug)
    ficha = leer_ficha(guion)
    palabra = palabra or ficha['palabra']
    resumen = {'video': video, 'key': key, 'palabra': palabra, 'dir': str(dir_), 'fecha': f'{datetime.now():%Y-%m-%d %H:%M}'}

    def acabar(estado, motivo=None, **extra):
        resumen.update(estado=estado, motivo=motivo, **extra)
        escribir_json(dir_ / 'contenido.json', resumen)
        actualizar_manifiesto(manifiesto, estado=estado, contenido={
            'dir': str(dir_), 'magnet': str(dir_ / 'magnet.md'), 'caption': str(dir_ / 'caption.txt'),
            'portada_texto': (leer_json(dir_ / 'portada.json', {}) or {}).get('portada_texto'),
            'textos': str(dir_ / 'textos.json') if (dir_ / 'textos.json').exists() else None,
            'motivo': motivo, 'avisos': resumen.get('avisos', []), 'fecha': resumen['fecha']})
        log(f'{video}: {estado}' + (f' · {motivo}' if motivo else ''))
        return resumen

    if not ficha['palabra'] or not ficha['indice']:
        return acabar('aplazado', 'la ficha del guion no trae palabra de COMENTA o índice del lead magnet')
    if normalizar(palabra) != normalizar(ficha['palabra']):
        return acabar('aplazado', f'el proyecto dice {palabra} y la ficha {ficha["palabra"]}: lo decide el dueño')

    codigo = asegurar_codigo(manifiesto) if manifiesto else (leer_json(dir_ / 'contenido.json', {}) or {}).get('codigo') or secrets.token_hex(6)
    resumen['codigo'] = codigo
    guion_limpio = dir_ / 'guion.md'
    guion_limpio.write_text(limpiar_guion(Path(guion).read_text(encoding='utf-8')), encoding='utf-8')

    base = {'DOCTRINA': doctrina(dir_), 'GUION': guion_limpio, 'FICHA': ficha['texto'],
            'PALABRA': palabra, 'KEY': key, 'CODIGO': codigo, 'VIDEO': video,
            'FECHA': f'{datetime.now():%Y-%m-%d}'}

    if solo_verificar:
        v = verificar(dir_, guion_limpio, palabra, key, codigo)
        rev = leer_json(dir_ / 'revision.json')
        fm, fc = _fallos_de(v, rev)
        resumen['avisos'] = v.get('avisos', []) + ((rev or {}).get('avisos') or [])
        return acabar('contenido_ok' if not fm + fc else 'aplazado', '; '.join(fm + fc)[:600] or None)

    f_magnet = f_caption = None   # None = primera ronda (escribir todo)
    for ronda in (1, 2):
        if ronda == 2:
            log(f'{video}: ronda de arreglo ({len(f_magnet)} del magnet, {len(f_caption)} del caption)')
        if ronda == 1 or f_magnet:
            log(f'{video}: escribiendo el magnet ({MODELO_ESCRITOR})')
            ok, r = escribir_magnet(dir_, base, f_magnet if ronda == 2 else None)
            if not ok:
                return acabar('aplazado', f'claude no dejó magnet.md (ronda {ronda}): {_resumen_claude(r)}')
        if ronda == 1 or f_caption:
            log(f'{video}: escribiendo el caption y la portada')
            ok, r = escribir_caption(dir_, base, f_caption if ronda == 2 else None)
            if not ok:
                return acabar('aplazado', f'claude no dejó caption.json (ronda {ronda}): {_resumen_claude(r)}')
        v = verificar(dir_, guion_limpio, palabra, key, codigo)
        log(f'{video}: verificador {"OK" if v.get("ok") else "NO PASA"} ({len(v.get("fallos", []))} fallos)')
        rev = None
        if not sin_revisor:
            log(f'{video}: revisor independiente ({MODELO_REVISOR}, abre las fuentes)')
            rev = revisar(dir_, base)
            log(f'{video}: revisor {rev.get("veredicto")} ({len(rev.get("fallos") or [])} fallos, {len(rev.get("avisos") or [])} avisos)')
        for nombre in ('verificacion.json', 'revision.json'):
            if (dir_ / nombre).exists():
                (dir_ / nombre.replace('.json', f'-ronda{ronda}.json')).write_text((dir_ / nombre).read_text())
        f_magnet, f_caption = _fallos_de(v, rev)
        resumen['rondas'] = ronda
        resumen['avisos'] = v.get('avisos', []) + ((rev or {}).get('avisos') or [])
        if not f_magnet and not f_caption:
            # las respuestas del bot propias de este vídeo (embudo.textos_por_video): si no pasan, los de la cuenta
            tv = textos_del_video(dir_, guion_limpio, ficha, palabra, manifiesto)
            return acabar('contenido_ok', None, revisado=not sin_revisor, textos=tv['estado'])
    return acabar('aplazado', 'no pasa la puerta tras la ronda de arreglo: ' + '; '.join(f_magnet + f_caption)[:600])


def main():
    ap = argparse.ArgumentParser(description='Magnet + caption + portada de un vídeo')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--manifiesto', required=True, help='<rutas.manifiestos>/<NN-slug>.json')
    ap.add_argument('--dir', required=True, help='carpeta de salida')
    ap.add_argument('--sin-revisor', action='store_true')
    ap.add_argument('--solo-verificar', action='store_true')
    a = ap.parse_args()
    _cuenta.cargar_o_salir(a.cuenta)
    m = leer_json(a.manifiesto)
    if not m:
        sys.exit(f'No puedo leer el manifiesto {a.manifiesto}')
    if not m.get('palabra'):
        sys.exit(f'{m.get("video")} no lleva magnet')
    nn, slug = m['video'].split('-', 1)
    r = preparar(m['guion'], nn, slug, a.dir, palabra=m['palabra'], manifiesto=a.manifiesto,
                 sin_revisor=a.sin_revisor, solo_verificar=a.solo_verificar)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r['estado'] == 'contenido_ok' else 1)


if __name__ == '__main__':
    main()
