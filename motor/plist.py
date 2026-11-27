#!/usr/bin/env python3
"""LOS PLIST DE LAUNCHD de una cuenta, a partir de cuenta.yaml. Los genera; NO los instala.

    python3 -m motor.plist --cuenta ejemplo                      # los imprime (tanda, aviso diario, aviso del día y respuestas)
    python3 -m motor.plist --cuenta ejemplo --salida <carpeta>   # los escribe en esa carpeta (fuera del repo)

Cuatro trabajos por cuenta:
  <prefijo>.<nombre>.semana      publicacion.tanda (día y hora)  → python3 -m motor.rutina --cuenta <nombre> --semana
  <prefijo>.<nombre>.diario      publicacion.aviso_diario (cada día; si es null, no se genera)
                                                                 → python3 -m motor.rutina --cuenta <nombre> --diario
  <prefijo>.<nombre>.aviso       publicacion.aviso_manana (10:00 por defecto; null, no se genera)
                                                                 → python3 -m motor.rutina --cuenta <nombre> --aviso-dia
  <prefijo>.<nombre>.respuestas  cada publicacion.respuestas_cada_min (15) del aviso a la última franja + 2 h (va con el
                                 aviso)                          → python3 -m motor.rutina --cuenta <nombre> --respuestas
Con el Python del Framework 3.11, la raíz del repo como carpeta de trabajo y los logs en ~/Library/Logs/fabrica/.
launchd usa la hora local del Mac: si publicacion.zona no es la del Mac, se avisa.
Instalar (a mano, cuando toque): cp <plist> ~/Library/LaunchAgents/ && launchctl bootstrap gui/$(id -u) <plist>.
"""
import argparse
import os
import plistlib
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402

PY = os.environ.get('FABRICA_PYTHON') or '/Library/Frameworks/Python.framework/Versions/3.11/bin/python3'
if not os.path.exists(PY):
    PY = sys.executable
PREFIJO = 'com.fabrica.reels'


def trabajo(c, modo, intervalo, prefijo=PREFIJO, orden=None, modulo='motor.rutina'):
    """El dict del plist de un trabajo (modo: semana | diario | aviso | respuestas; orden: la opción de la rutina, si no
    es --<modo>). `intervalo` es un dict de StartCalendarInterval o una lista de ellos."""
    home = Path.home()
    logs = home / 'Library/Logs/fabrica'
    py = PY if os.path.exists(PY) else sys.executable
    return {
        'Label': f'{prefijo}.{c.nombre}.{modo}',
        'ProgramArguments': [py, '-m', modulo, '--cuenta', c.nombre] + ([orden or f'--{modo}'] if modulo == 'motor.rutina' else []),
        'WorkingDirectory': str(RAIZ),
        'EnvironmentVariables': {
            'PATH': f'{home}/.local/bin:/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/3.11/bin:'
                    '/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',
            'HOME': str(home), 'USER': home.name, 'LOGNAME': home.name, 'PYTHONUNBUFFERED': '1',
            'FABRICA_CUENTA': c.nombre,
        },
        'StartCalendarInterval': intervalo,
        'StandardOutPath': str(logs / f'{c.nombre}-{modo}.log'),
        'StandardErrorPath': str(logs / f'{c.nombre}-{modo}.err'),
        'RunAtLoad': False,
    }


def horas_respuestas(c):
    """[{Hour, Minute}] cada publicacion.respuestas_cada_min desde el aviso de la mañana (el primero, un paso después) hasta
    la última franja + 2 h (la misma ventana que mira la rutina: motor/avisos.py ventana())."""
    from motor import avisos
    desde, hasta = avisos.ventana(c)
    a = int(desde[:2]) * 60 + int(desde[3:]) + c.respuestas_cada_min
    b = int(hasta[:2]) * 60 + int(hasta[3:])
    return [{'Hour': x // 60, 'Minute': x % 60} for x in range(a, b + 1, c.respuestas_cada_min)]


def generar(c, prefijo=PREFIJO):
    """{nombre de archivo: bytes del plist}, y los avisos."""
    avisos = []
    h, m = map(int, c.tanda_hora.split(':'))
    # launchd: 0 = domingo … 6 = sábado; Python: 0 = lunes
    out = {f'{prefijo}.{c.nombre}.semana.plist':
           plistlib.dumps(trabajo(c, 'semana', {'Weekday': (c.tanda_weekday + 1) % 7, 'Hour': h, 'Minute': m}, prefijo))}
    if c.aviso_diario:
        h, m = map(int, str(c.aviso_diario).split(':'))
        out[f'{prefijo}.{c.nombre}.diario.plist'] = plistlib.dumps(trabajo(c, 'diario', {'Hour': h, 'Minute': m}, prefijo))
    if c.aviso_manana:
        h, m = map(int, str(c.aviso_manana).split(':'))
        out[f'{prefijo}.{c.nombre}.aviso.plist'] = plistlib.dumps(
            trabajo(c, 'aviso', {'Hour': h, 'Minute': m}, prefijo, orden='--aviso-dia'))
        out[f'{prefijo}.{c.nombre}.respuestas.plist'] = plistlib.dumps(
            trabajo(c, 'respuestas', horas_respuestas(c), prefijo))
    zona_mac = os.path.realpath('/etc/localtime').split('zoneinfo/')[-1] if os.path.exists('/etc/localtime') else time.tzname[0]
    if zona_mac and zona_mac != c.zona:
        avisos.append(f'el Mac está en {zona_mac} y la cuenta en {c.zona}: launchd usa la hora del Mac')
    return out, avisos


def main():
    ap = argparse.ArgumentParser(description='Genera (sin instalar) los plist de launchd de una cuenta')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--salida', help='carpeta donde escribirlos (fuera del repo); sin ella, se imprimen')
    ap.add_argument('--prefijo', default=PREFIJO)
    ap.add_argument('--dry-run', action='store_true', help='solo imprime (es lo que hace sin --salida)')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    plists, avisos = generar(c, a.prefijo)
    for x in avisos:
        print('aviso:', x, file=sys.stderr)
    if not a.salida or a.dry_run:
        for nombre, datos in plists.items():
            print(f'<!-- {nombre} -->')
            print(datos.decode())
        return
    salida = Path(os.path.expanduser(a.salida))
    if _cuenta.dentro_del_repo(salida):
        sys.exit(f'{salida} está dentro del repo: los plist llevan rutas de este Mac, escríbelos fuera')
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, datos in plists.items():
        (salida / nombre).write_bytes(datos)
        print(f'escrito {salida / nombre}')
    print('Sin instalar. Para instalarlos: cp <plist> ~/Library/LaunchAgents/ && launchctl bootstrap gui/$(id -u) <plist>'
          ' (y mkdir -p ~/Library/Logs/fabrica)')


if __name__ == '__main__':
    main()
