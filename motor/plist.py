#!/usr/bin/env python3
"""LA PROGRAMACIÓN DE UNA CUENTA, a partir de cuenta.yaml: los plist de launchd (Mac), las tareas del Programador de
tareas (Windows) o las líneas de crontab (Linux). Los genera; NO los instala.

    python -m motor.plist --cuenta ejemplo                      # los imprime (los de este sistema)
    python -m motor.plist --cuenta ejemplo --salida <carpeta>   # los escribe en esa carpeta (fuera del repo)
    python -m motor.plist --cuenta ejemplo --sistema win32      # los de otro sistema: darwin | win32 | linux

Cuatro trabajos por cuenta (mismo horario en todos los sistemas):
  semana      publicacion.tanda (día y hora)  → python -m motor.rutina --cuenta <nombre> --semana
  diario      publicacion.aviso_diario (cada día; si es null, no se genera) → … --diario
  aviso       publicacion.aviso_manana (10:00 por defecto; null, no se genera) → … --aviso-dia
  respuestas  cada publicacion.respuestas_cada_min (15) del aviso a la última franja + 2 h (va con el aviso) → … --respuestas
Con el Python del motor (motor/plataforma.py: FABRICA_PYTHON, el 3.11 de python.org en Mac o el que ejecuta esto), la
raíz del repo como carpeta de trabajo y los logs en ~/Library/Logs/fabrica/ (Mac), %LOCALAPPDATA%\\fabrica\\logs
(Windows) o ~/.local/state/fabrica/logs (Linux). La programación usa la hora local del equipo: si publicacion.zona no es
la del equipo, se avisa.

Instalar (a mano, cuando toque):
  Mac:     mkdir -p ~/Library/Logs/fabrica && cp <plist> ~/Library/LaunchAgents/ && launchctl bootstrap gui/$(id -u) <plist>
  Windows: ejecuta instalar-tareas.cmd de la carpeta de salida (schtasks /Create /XML … por cada tarea); quitar-tareas.cmd
           las borra.
  Linux:   añade las líneas de crontab.txt con `crontab -e`.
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

from motor import plataforma  # noqa: E402

PY = plataforma.python()
PREFIJO = 'com.fabrica.reels'


def trabajo(c, modo, intervalo, prefijo=PREFIJO, orden=None, modulo='motor.rutina'):
    """El dict del plist de un trabajo (modo: semana | diario | aviso | respuestas; orden: la opción de la rutina, si no
    es --<modo>). `intervalo` es un dict de StartCalendarInterval o una lista de ellos."""
    home = Path.home()
    logs = home / 'Library/Logs/fabrica'
    py = PY
    return {
        'Label': f'{prefijo}.{c.nombre}.{modo}',
        'ProgramArguments': [py, '-m', modulo, '--cuenta', c.nombre] + ([orden or f'--{modo}'] if modulo == 'motor.rutina' else []),
        'WorkingDirectory': str(RAIZ),
        'EnvironmentVariables': {
            'PATH': ':'.join([*plataforma.rutas_extra(), str(Path(py).parent), '/usr/local/bin', '/usr/bin', '/bin',
                              '/usr/sbin', '/sbin']),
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


def generar_mac(c, prefijo=PREFIJO):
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


# ── Windows: el Programador de tareas ───────────────────────────────────────────────────────────────────────────
DIAS_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']   # Python: 0 = lunes


def _horarios(c):
    """[(modo, orden, disparador)] con el mismo horario que los plist. disparador: ('semana', dia, 'HH:MM'),
    ('dia', 'HH:MM') o ('cada', 'HH:MM', minutos, 'HH:MM' de la última)."""
    out = [('semana', '--semana', ('semana', c.tanda_weekday, c.tanda_hora))]
    if c.aviso_diario:
        out.append(('diario', '--diario', ('dia', str(c.aviso_diario))))
    if c.aviso_manana:
        out.append(('aviso', '--aviso-dia', ('dia', str(c.aviso_manana))))
        hs = horas_respuestas(c)
        if hs:
            ini, fin = hs[0], hs[-1]
            out.append(('respuestas', '--respuestas', ('cada', f'{ini["Hour"]:02d}:{ini["Minute"]:02d}', c.respuestas_cada_min,
                                                         f'{fin["Hour"]:02d}:{fin["Minute"]:02d}')))
    return out


def logs_windows():
    base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    return f'{base}\\fabrica\\logs'


def _xml(texto):
    return (str(texto).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;'))


def tarea_xml(c, modo, orden, disp, prefijo=PREFIJO, py=None):
    """El XML de una tarea del Programador de tareas (schtasks /Create /XML <archivo> /TN <nombre>)."""
    py = py or PY
    log = f'{logs_windows()}\\{c.nombre}-{modo}.log'
    hoy = '2026-01-01'
    if disp[0] == 'semana':
        trigger = (f'<CalendarTrigger><StartBoundary>{hoy}T{disp[2]}:00</StartBoundary><Enabled>true</Enabled>'
                   f'<ScheduleByWeek><DaysOfWeek><{DIAS_EN[disp[1]]} /></DaysOfWeek><WeeksInterval>1</WeeksInterval>'
                   '</ScheduleByWeek></CalendarTrigger>')
    elif disp[0] == 'dia':
        trigger = (f'<CalendarTrigger><StartBoundary>{hoy}T{disp[1]}:00</StartBoundary><Enabled>true</Enabled>'
                   '<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>')
    else:
        _, ini, cada, fin = disp
        mins = (int(fin[:2]) * 60 + int(fin[3:])) - (int(ini[:2]) * 60 + int(ini[3:])) + 1
        trigger = (f'<CalendarTrigger><Repetition><Interval>PT{cada}M</Interval><Duration>PT{max(mins, cada)}M</Duration>'
                   '<StopAtDurationEnd>false</StopAtDurationEnd></Repetition>'
                   f'<StartBoundary>{hoy}T{ini}:00</StartBoundary><Enabled>true</Enabled>'
                   '<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>')
    # cmd /c para mandar la salida al log (el Programador de tareas no la guarda); -X utf8: UTF-8 aunque Windows
    # esté en cp1252; -u: sin búfer
    args = f'/c ""{py}" -X utf8 -u -m motor.rutina --cuenta {c.nombre} {orden} >> "{log}" 2>&1"'
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>fabrica-reels · {_xml(c.nombre)} · {modo}</Description></RegistrationInfo>
  <Triggers>{trigger}</Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>cmd.exe</Command><Arguments>{_xml(args)}</Arguments><WorkingDirectory>{_xml(RAIZ)}</WorkingDirectory></Exec>
  </Actions>
</Task>
"""


def generar_windows(c, prefijo=PREFIJO):
    """{nombre de archivo: bytes}: un .xml por tarea (UTF-16, como lo exporta Windows), instalar-tareas.cmd y quitar-tareas.cmd."""
    out, instalar, quitar = {}, ['@echo off', 'rem Instala las tareas de fabrica-reels de la cuenta ' + c.nombre,
                                f'if not exist "{logs_windows()}" mkdir "{logs_windows()}"', 'cd /d "%~dp0"'], \
        ['@echo off', 'rem Quita las tareas de fabrica-reels de la cuenta ' + c.nombre]
    for modo, orden, disp in _horarios(c):
        nombre = f'{prefijo}.{c.nombre}.{modo}'
        out[f'{nombre}.xml'] = ('\ufeff' + tarea_xml(c, modo, orden, disp, prefijo)).encode('utf-16-le')
        tn = f'fabrica-reels\\{c.nombre}-{modo}'
        instalar.append(f'schtasks /Create /F /TN "{tn}" /XML "{nombre}.xml"')
        quitar.append(f'schtasks /Delete /F /TN "{tn}"')
    out['instalar-tareas.cmd'] = ('\r\n'.join(instalar) + '\r\n').encode('utf-8')
    out['quitar-tareas.cmd'] = ('\r\n'.join(quitar) + '\r\n').encode('utf-8')
    return out, [f'el Programador de tareas usa la hora de Windows: comprueba que el equipo está en {c.zona}']


def generar_linux(c, prefijo=PREFIJO):
    """{'crontab.txt': bytes}: las líneas para `crontab -e`."""
    logs = Path.home() / '.local' / 'state' / 'fabrica' / 'logs'
    lineas = [f'# fabrica-reels · {c.nombre} (crontab -e; mkdir -p {logs})']
    for modo, orden, disp in _horarios(c):
        cmd = f'cd {RAIZ} && {PY} -u -m motor.rutina --cuenta {c.nombre} {orden} >> {logs}/{c.nombre}-{modo}.log 2>&1'
        if disp[0] == 'semana':
            h, m = disp[2].split(':'); lineas.append(f'{int(m)} {int(h)} * * {(disp[1] + 1) % 7} {cmd}')
        elif disp[0] == 'dia':
            h, m = disp[1].split(':'); lineas.append(f'{int(m)} {int(h)} * * * {cmd}')
        else:
            for x in horas_respuestas(c):
                lineas.append(f'{x["Minute"]} {x["Hour"]} * * * {cmd}')
    return {'crontab.txt': ('\n'.join(lineas) + '\n').encode('utf-8')}, [f'cron usa la hora del equipo: comprueba que es {c.zona}']


def generar(c, prefijo=PREFIJO, sistema=None):
    """Lo de este sistema (o de `sistema`: darwin | win32 | linux): ({archivo: bytes}, avisos)."""
    sistema = sistema or sys.platform
    if sistema == 'win32':
        return generar_windows(c, prefijo)
    if sistema == 'darwin':
        return generar_mac(c, prefijo)
    return generar_linux(c, prefijo)


def main():
    ap = argparse.ArgumentParser(description='Genera (sin instalar) la programación de una cuenta: plist (Mac), '
                                             'tareas del Programador de tareas (Windows) o crontab (Linux)')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--salida', help='carpeta donde escribirlos (fuera del repo); sin ella, se imprimen')
    ap.add_argument('--prefijo', default=PREFIJO)
    ap.add_argument('--dry-run', action='store_true', help='solo imprime (es lo que hace sin --salida)')
    ap.add_argument('--sistema', choices=['darwin', 'win32', 'linux'], help='los de otro sistema (por defecto, este)')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    sistema = a.sistema or sys.platform
    plists, avisos = generar(c, a.prefijo, sistema)
    for x in avisos:
        print('aviso:', x, file=sys.stderr)
    if not a.salida or a.dry_run:
        for nombre, datos in plists.items():
            print(f'<!-- {nombre} -->' if nombre.endswith(('.plist', '.xml')) else f'# --- {nombre}')
            print(datos.decode('utf-16') if nombre.endswith('.xml') else datos.decode())
        return
    salida = Path(os.path.expanduser(a.salida))
    if _cuenta.dentro_del_repo(salida):
        sys.exit(f'{salida} está dentro del repo: llevan rutas de este equipo, escríbelos fuera')
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, datos in plists.items():
        (salida / nombre).write_bytes(datos)
        print(f'escrito {salida / nombre}')
    if sistema == 'win32':
        print(f'Sin instalar. Para instalarlas: ejecuta {salida / "instalar-tareas.cmd"} (quitar-tareas.cmd las borra)')
    elif sistema == 'darwin':
        print('Sin instalar. Para instalarlos: cp <plist> ~/Library/LaunchAgents/ && launchctl bootstrap gui/$(id -u) <plist>'
              ' (y mkdir -p ~/Library/Logs/fabrica)')
    else:
        print(f'Sin instalar. Añade las líneas de {salida / "crontab.txt"} con crontab -e')


if __name__ == '__main__':
    main()
