#!/usr/bin/env python3
"""Revisor estricto e independiente de los guiones de la cuenta, sin nadie delante.

Para cada guion pendiente de revisión: pasa check.py, lanza un `claude -p` (opus) que no lo ha escrito y que lo compara
con el reel original (hook exacto, mismo orden de ideas, analogías), con la receta de su dinámica y con las reglas
comunes, comprueba con WebSearch las dos cifras clave y lo ARREGLA en el archivo; luego se vuelve a pasar check.py.

Uso:
    python3 guiones/revisar.py --cuenta ejemplo                 # los «pendiente de revisión» de rutas.guiones
    python3 guiones/revisar.py --cuenta ejemplo 52-split.md     # esos (aunque ya estén revisados)
    python3 guiones/revisar.py --yaml /tmp/c.yaml --dir /tmp/g --dry-run

Veredictos en <rutas.datos>/revision/<fecha>/<guion>.json y resumen.json.
Un guion que NO aprueba se queda en su sitio con «NO APROBADO por el revisor el <fecha>» al principio de su línea de
estado: motor/elegir.py no lo coge para producir (ni los «pendiente de revisión») hasta que alguien lo arregle y quite la
marca. Los guiones de antes (sin esas marcas) siguen siendo stock aunque no cumplan el check nuevo.
Interfaz para motor/: revisar(cuenta, archivos=None, ...) -> [ {archivo, aprobado, check, veredicto} ].
"""
import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from guiones import comun  # noqa: E402
from guiones.check import ficha_de, leer, revisar_archivo  # noqa: E402
from guiones.comun import (CHECK, POST_RE, PROMPTS, RAIZ, archivos_guion, argumentos_cuenta, cargar_cuenta,  # noqa: E402
                           fecha_larga, log, rellenar)
from guiones.escribir import (HERRAMIENTAS, bloque_personajes, capturas_de, leer_fichas, receta,  # noqa: E402
                              transcripcion_de)


def pendientes(dirs):
    out = []
    for f in archivos_guion(*dirs, recursivo=False):
        g, _ = leer(f)
        if g['estado'] and 'pendiente de revisi' in g['estado'].lower():
            out.append(f)
    return out


MARCA_NO_APROBADO = 'NO APROBADO por el revisor'


def marcar_no_aprobado(archivo, fecha=None):
    """Pone «NO APROBADO por el revisor el <fecha> (…)» al principio de la línea de estado del guion (el primer párrafo
    bajo el título): así motor/elegir.py no lo mete en el stock. Idempotente."""
    archivo = Path(archivo)
    lineas = archivo.read_text(encoding='utf-8').split('\n')
    i = next((k for k, l in enumerate(lineas) if l.startswith('# ')), None)
    if i is None:
        return False
    k = next((k for k in range(i + 1, len(lineas)) if lineas[k].strip()), None)
    if k is None or lineas[k].startswith('## '):
        lineas.insert(i + 1, '')
        k = i + 2
        lineas.insert(k, '')
    if MARCA_NO_APROBADO.lower() in lineas[k].lower():
        return False
    lineas[k] = (f'{MARCA_NO_APROBADO} el {fecha or fecha_larga()} (no entra en el stock hasta que se arregle y se quite '
                 f'esta marca): {lineas[k].strip()}')
    archivo.write_text('\n'.join(lineas), encoding='utf-8')
    return True


def texto_check(r):
    lineas = [f'{"OK" if r["ok"] else "MAL"} · {r["palabra"]} · {r["palabras_habladas"]} palabras habladas']
    lineas += [f'ERROR {e}' for e in r['errores']] + [f'aviso {w}' for w in r['avisos']]
    return '\n'.join(lineas)


def revisar_uno(cuenta, archivo, fichas, modelo, dry_run, timeout, dir_out):
    archivo = Path(archivo)
    g, _ = leer(archivo)
    chk = revisar_archivo(archivo, cuenta)
    dinamica = chk['dinamica']
    _, ref = ficha_de(g, 'REFERENCIA')
    ids = POST_RE.findall(ref or '')
    ficha = next((f for f in fichas if f['postId'] in ids), None) or ({'postId': ids[0]} if ids else None)
    trans = transcripcion_de(ficha) if ficha else '(no hay referencia en la ficha)'
    caps = capturas_de(ficha) if ficha else []
    estado = g['estado'] or ''
    hoy = fecha_larga()
    estado_rev = (re.sub(r'v\d+, pendiente de revisi[oó]n\.?', f'revisado el {hoy}.', estado)
                  if 'pendiente de revisi' in estado.lower() else f'{estado.rstrip(".")}; revisado el {hoy}.')
    v, comun_txt, receta_txt = receta(cuenta, dinamica, estado)
    veredicto = dir_out / f'{archivo.stem}.json'
    check_cmd = f'python3 {CHECK} {" ".join(cuenta.args_cli())} {archivo}'
    prompt = rellenar((PROMPTS / 'PROMPT-revisar.md').read_text(encoding='utf-8'), {
        **v, 'ARCHIVO': str(archivo), 'VEREDICTO': str(veredicto), 'PERSONAJES': bloque_personajes(cuenta, dinamica),
        'RECETA': receta_txt, 'COMUN': comun_txt, 'REFERENCIA': (ref or '(sin referencia)').strip(),
        'TRANSCRIPCION': trans, 'CAPTURAS': ', '.join(caps) or '(no hay)', 'CHECK': texto_check(chk),
        'CHECK_CMD': check_cmd, 'ESTADO_REVISADO': estado_rev, 'FECHA': hoy,
    })
    add_dirs = {str(RAIZ), str(cuenta.guiones), str(dir_out), str(Path(trans).parent) if Path(trans).exists() else None,
                *[str(Path(c).parent) for c in caps], *[str(p['ruta']) for p in cuenta.personajes if p['ruta']]}
    log(f'reviso {archivo.name} ({dinamica}, check: {len(chk["errores"])} errores)')
    r = comun.lanzar(prompt, f'revisar-{archivo.stem[:20]}', dir_out / 'trazas', cwd=archivo.parent, salida=veredicto,
                     modelo=modelo, herramientas=HERRAMIENTAS, add_dirs=add_dirs, timeout=timeout, dry_run=dry_run)
    if dry_run:
        return {'archivo': str(archivo), 'aprobado': None, 'check_antes': chk}
    despues = revisar_archivo(archivo, cuenta)
    ver = r.datos if isinstance(r.datos, dict) else {}
    aprobado = bool(ver.get('aprobado')) and despues['ok'] and r.ok
    if not aprobado and archivo.exists():
        marcar_no_aprobado(archivo, hoy)      # fuera del stock (motor/elegir.py)
    log(f'  → {archivo.name}: {"aprobado" if aprobado else "NO aprobado"} · check {len(despues["errores"])} errores · '
        f'{len(ver.get("cambios", []))} cambios')
    return {'archivo': str(archivo), 'aprobado': aprobado, 'veredicto': ver, 'check_antes': chk, 'check': despues,
            'traza': str(r.traza), 'error': '' if r.ok else r.error[-500:]}


def revisar(cuenta, archivos=None, dirs=(), modelo='opus', paralelo=2, dry_run=False, timeout=2700):
    dirs = [cuenta.guiones, *[Path(d) for d in dirs]]
    archivos = [Path(a) for a in archivos] if archivos else pendientes(dirs)
    log(f'{len(archivos)} guiones a revisar')
    if not archivos:
        return []
    fichas = leer_fichas(cuenta)
    dir_out = cuenta.datos / 'revision' / date.today().isoformat()
    if not dry_run:
        dir_out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(1, paralelo)) as ex:
        res = list(ex.map(lambda a: revisar_uno(cuenta, a, fichas, modelo, dry_run, timeout, dir_out), archivos))
    if not dry_run:
        (dir_out / 'resumen.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos_cuenta(ap)
    ap.add_argument('archivos', nargs='*')
    ap.add_argument('--dir', action='append', default=[], help='otra carpeta donde buscar pendientes (pruebas)')
    ap.add_argument('--modelo', default='opus')
    ap.add_argument('--paralelo', type=int, default=2)
    a = ap.parse_args()
    cuenta = cargar_cuenta(a.cuenta, a.yaml)
    res = revisar(cuenta, a.archivos, a.dir, a.modelo, a.paralelo, a.dry_run)
    print(json.dumps([{'archivo': r['archivo'], 'aprobado': r['aprobado']} for r in res], ensure_ascii=False))
    sys.exit(0 if all(r['aprobado'] is not False for r in res) else 1)


if __name__ == '__main__':
    main()
