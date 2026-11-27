#!/usr/bin/env python3
"""Gráficos en magnets YA escritos (decisión 4-nov-2026). Los magnets nuevos ya los traen (prompts/magnet.md y la doctrina, regla 8); esto
es para los que se escribieron antes. Lo llama la rutina:

    python3 -m motor.rutina --cuenta ejemplo --graficos --solo 01,03 [--web-dry-run] [--dry-run]

Por cada vídeo:
  1 la doctrina otra vez (con la regla de los gráficos) y una copia del magnet tal cual (magnet.antes-graficos.md);
  2 un `claude -p` (prompts/graficos.md, solo Read y Edit) INSERTA de 2 a 4 bloques ```grafico donde ayudan, sin
    tocar el texto;
  3 la puerta: quitando los bloques, el magnet tiene que ser el mismo de antes letra por letra; después
    verificar-magnet.mjs entero (con --min-graficos) y el revisor de cifras de los gráficos (prompts/revisor-graficos.md,
    abre las fuentes con WebFetch);
  4 si algo falla, UNA ronda de arreglo; si sigue fallando, el magnet vuelve a ser el de antes y no se toca la web;
  5 si pasa, el recurso otra vez a la web (POST /api/recursos, upsert por key: el código y la URL no cambian) y el
    manifiesto apunta `graficos` (cuántos y cuándo).
Un magnet que ya lleva gráficos válidos se salta (con --forzar se le quitan y se hacen otra vez).
"""
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import contenido  # noqa: E402
from motor import web  # noqa: E402
from motor.claude_headless import ejecutar  # noqa: E402

PROMPTS = contenido.PROMPTS
MAX_GRAFICOS = 4
HERR_GRAFISTA = ['Read', 'Edit', 'Glob', 'Grep']          # solo puede editar el magnet; ni Write ni Bash
TIMEOUT = 40 * 60

BLOQUE = re.compile(r'^[ ]{0,3}```[ \t]*gr[aá]fico[ \t]*\n.*?^[ ]{0,3}```[ \t]*$\n?', re.M | re.S)


def log(msg):
    print(f'[{datetime.now():%H:%M:%S}] {msg}', flush=True)


def sin_graficos(texto):
    """El magnet sin sus bloques ```grafico y con las líneas en blanco de más juntadas: lo que tiene que quedar igual."""
    t = BLOQUE.sub('', texto)
    t = '\n'.join(l.rstrip() for l in t.replace('\r\n', '\n').split('\n'))
    return re.sub(r'\n{3,}', '\n\n', t).strip() + '\n'


def cuantos(texto):
    return len(BLOQUE.findall(texto))


def _arreglos(fallos):
    if not fallos:
        return ''
    lista = '\n'.join(f'- {f}' for f in fallos)
    return ('## ARREGLO (segunda y última ronda)\n\nLos gráficos que ya hay en el magnet NO pasaron la puerta. Arregla '
            'exactamente esto (cambia, quita o mueve solo los bloques ```grafico; el texto, ni tocarlo):\n\n'
            f'{lista}\n\nSi un dato no se puede confirmar en su fuente, quita ese dato o ese gráfico. Si una fuente no '
            'deja leerse, no cuenta como fallo.')


def revisar(dir_, base):
    salida = Path(dir_) / 'revision-graficos.json'
    if salida.exists():
        salida.unlink()
    r = ejecutar(PROMPTS / 'revisor-graficos.md', {**contenido.C().placeholders(), **base, 'SALIDA': salida},
                 cwd=dir_, add_dirs=[], modelo=contenido.MODELO_REVISOR, permisos='acceptEdits', salida_esperada=salida,
                 timeout=TIMEOUT, herramientas=contenido.HERR_REVISOR)
    datos = contenido.leer_json(salida)
    if not isinstance(datos, dict) or 'veredicto' not in datos:
        return {'veredicto': 'fallo', 'fallos': ['el revisor de los gráficos no dejó un revision-graficos.json válido'],
                'avisos': [], '_claude': contenido._resumen_claude(r)}
    return datos


def insertar(ruta_manifiesto, dry=False, web_dry=False, forzar=False, sin_revisor=False):
    """Gráficos en el magnet de un manifiesto. Devuelve {estado: ok|ya|fallo|sin_magnet, video, graficos, motivo,
    url, avisos}."""
    ruta_manifiesto = Path(ruta_manifiesto)
    m = contenido.leer_json(ruta_manifiesto, {}) or {}
    video = m.get('video', ruta_manifiesto.stem)
    res = {'video': video, 'graficos': 0, 'motivo': None, 'url': m.get('url'), 'avisos': []}
    mag = Path((m.get('contenido') or {}).get('magnet') or '')
    if not m.get('palabra') or not mag.name or not mag.exists():
        return {**res, 'estado': 'sin_magnet', 'motivo': 'sin palabra o sin magnet.md (pasa antes por --magnets)'}
    dir_ = mag.parent
    original = mag.read_text(encoding='utf-8')
    nn = m.get('nn') or video.split('-', 1)[0]
    key = m.get('recurso_key') or f'vid{nn}'
    codigo = m.get('codigo')
    palabra = m['palabra']
    guion = dir_ / 'guion.md'
    if not guion.exists():
        guion = Path(m['guion'])

    en_web = bool(m.get('url')) or m.get('estado') in ('recurso_publicado', 'programado', 'publicado')
    if dry:
        if cuantos(original) and not forzar:
            print(f'# {video}: ya lleva {cuantos(original)} bloques ```grafico: se comprueban y, si valen, no se rehacen')
        print(f'$ claude -p prompts/graficos.md   # {contenido.MODELO_ESCRITOR}, solo Edit sobre {mag}')
        print(f'$ node verificar-magnet.mjs {mag} … --min-graficos {contenido.MIN_GRAFICOS}   # y el texto, idéntico')
        if not sin_revisor:
            print(f'$ claude -p prompts/revisor-graficos.md   # {contenido.MODELO_REVISOR} con WebFetch → revision-graficos.json')
        if en_web:
            print(f'$ web.publicar_desde_manifiesto({ruta_manifiesto})   # POST {web.base_web()}/api/recursos (key {key})')
        return {**res, 'estado': 'dry-run'}

    if cuantos(original) and not forzar:
        v0 = contenido.verificar(dir_, guion, palabra, key, codigo)
        if v0.get('ok') and v0.get('graficos', 0) >= contenido.MIN_GRAFICOS:
            res = {**res, 'estado': 'ya', 'graficos': v0['graficos'], 'motivo': 'ya lleva gráficos válidos'}
            # se metieron con --web-dry-run (o la web falló): ahora sí, a la web
            if en_web and not web_dry and not (m.get('graficos') or {}).get('web', True):
                rw = web.publicar_desde_manifiesto(ruta_manifiesto)
                res['url'] = rw.get('url') or res['url']
                contenido.actualizar_manifiesto(ruta_manifiesto, graficos={**(m.get('graficos') or {}), 'web': True,
                                                                          'fecha_web': f'{datetime.now():%Y-%m-%d %H:%M}'})
                log(f'{video}: ya tenía sus {v0["graficos"]} gráficos; republicado en la web')
                res['estado'] = 'ok'
            return res
    base_texto = sin_graficos(original) if cuantos(original) else original

    copia = dir_ / 'magnet.antes-graficos.md'
    if not copia.exists():
        shutil.copyfile(mag, copia)
    if base_texto != original:
        mag.write_text(base_texto, encoding='utf-8')
    ficha = contenido.leer_ficha(guion)
    base = {'DOCTRINA': contenido.doctrina(dir_), 'MAGNET': mag, 'FICHA': ficha['texto'],
            'MIN_GRAFICOS': contenido.MIN_GRAFICOS, 'MAX_GRAFICOS': MAX_GRAFICOS}

    def volver(motivo):
        mag.write_text(original, encoding='utf-8')
        log(f'{video}: sin gráficos ({motivo[:300]}); el magnet se queda como estaba')
        return {**res, 'estado': 'fallo', 'motivo': motivo[:600]}

    fallos = None
    for ronda in (1, 2):
        log(f'{video}: {"metiendo los gráficos" if ronda == 1 else "ronda de arreglo de los gráficos"} ({contenido.MODELO_ESCRITOR})')
        r = ejecutar(PROMPTS / 'graficos.md', {**contenido.C().placeholders(), **base, 'ARREGLOS': _arreglos(fallos)},
                     cwd=dir_, add_dirs=[], modelo=contenido.MODELO_ESCRITOR, permisos='acceptEdits',
                     timeout=TIMEOUT, herramientas=HERR_GRAFISTA)
        nuevo = mag.read_text(encoding='utf-8')
        if sin_graficos(nuevo) != sin_graficos(base_texto):
            # ha tocado el texto: se descarta esta ronda entera
            fallos = ['has cambiado el texto del magnet (solo se pueden añadir bloques ```grafico): '
                      'el magnet ha vuelto a como estaba; mete los gráficos otra vez sin tocar nada más']
            mag.write_text(base_texto, encoding='utf-8')
            log(f'{video}: el grafista tocó el texto; ronda {ronda} descartada')
            continue
        v = contenido.verificar(dir_, guion, palabra, key, codigo)
        log(f'{video}: verificador {"OK" if v.get("ok") else "NO PASA"} · {v.get("graficos", 0)} gráficos '
            f'({len(v.get("fallos", []))} fallos)')
        fallos = [f['detalle'] for f in v.get('fallos', [])]
        rev = None
        if not fallos and not sin_revisor:
            log(f'{video}: revisor de los gráficos ({contenido.MODELO_REVISOR}, abre las fuentes)')
            rev = revisar(dir_, base)
            log(f'{video}: revisor {rev.get("veredicto")} ({len(rev.get("fallos") or [])} fallos, {len(rev.get("avisos") or [])} avisos)')
            fallos = [f'revisor: {f}' for f in rev.get('fallos') or []]
            res['avisos'] = rev.get('avisos') or []
        for nombre in ('verificacion.json', 'revision-graficos.json'):
            if (dir_ / nombre).exists():
                (dir_ / nombre.replace('.json', f'-graficos-ronda{ronda}.json')).write_text((dir_ / nombre).read_text())
        if not fallos:
            res['graficos'] = v.get('graficos', 0)
            break
        if r is not None and not getattr(r, 'ok', True) and not cuantos(nuevo):
            log(f'{video}: claude no dejó gráficos (ronda {ronda}): {contenido._resumen_claude(r)}')
    else:
        return volver('no pasa la puerta tras la ronda de arreglo: ' + '; '.join(fallos or ['?']))

    # pasa: el recurso otra vez a la web (upsert por key; el código no cambia)
    if en_web:
        try:
            if web_dry:
                web.publicar_desde_manifiesto(ruta_manifiesto, dry_run=True)
            else:
                rw = web.publicar_desde_manifiesto(ruta_manifiesto)
                res['url'] = rw.get('url') or res['url']
                if rw.get('codigo') and codigo and rw['codigo'] != codigo:
                    res['avisos'].append(f'la web devolvió otro código ({rw["codigo"]}); manda el de la web')
        except Exception as x:  # noqa: BLE001 · la web caída: el magnet ya tiene sus gráficos; se reintenta
            res['avisos'].append(f'no he podido republicar en la web ({str(x)[:200]}); repite --graficos --solo {nn} '
                                 'o python3 -m motor.web recurso --manifiesto …')
            contenido.actualizar_manifiesto(ruta_manifiesto, graficos={'n': res['graficos'], 'web': False,
                                                                      'fecha': f'{datetime.now():%Y-%m-%d %H:%M}'})
            return {**res, 'estado': 'ok'}
    contenido.actualizar_manifiesto(ruta_manifiesto, graficos={
        'n': res['graficos'], 'web': bool(en_web and not web_dry), 'revisado': not sin_revisor,
        'fecha': f'{datetime.now():%Y-%m-%d %H:%M}'})
    log(f'{video}: {res["graficos"]} gráficos' + (' y republicado en la web' if en_web and not web_dry else ''))
    return {**res, 'estado': 'ok'}


def main():
    import argparse
    from motor import cuenta as _cuenta
    ap = argparse.ArgumentParser(description='Gráficos en el magnet de un vídeo (lo normal: rutina --graficos --solo NN)')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--manifiesto', required=True)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--web-dry-run', action='store_true')
    ap.add_argument('--forzar', action='store_true')
    ap.add_argument('--sin-revisor', action='store_true')
    a = ap.parse_args()
    _cuenta.cargar_o_salir(a.cuenta)
    r = insertar(a.manifiesto, dry=a.dry_run, web_dry=a.web_dry_run, forzar=a.forzar, sin_revisor=a.sin_revisor)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r['estado'] in ('ok', 'ya', 'dry-run') else 1)


if __name__ == '__main__':
    main()
