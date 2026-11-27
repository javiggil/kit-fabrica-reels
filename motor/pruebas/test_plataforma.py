"""Pruebas pequeñas de lo que cambia entre sistemas (motor/plataforma.py, motor/plist.py y el kit), sin red ni GPU.

    python motor/pruebas/test_plataforma.py

Lo de Windows se prueba simulando el sistema (los generadores reciben el sistema como argumento): no sustituye a
probarlo en un Windows de verdad.
"""
import os
import subprocess
import sys
import unittest
import xml.dom.minidom
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / 'plantillas' / 'kit'))
sys.path.insert(0, str(RAIZ / 'embudo'))

from motor import plataforma  # noqa: E402


class Plataforma(unittest.TestCase):
    def test_con_path_usa_el_separador_del_sistema(self):
        e = plataforma.con_path({'PATH': os.pathsep.join(['/a', '/b'])})
        self.assertTrue(e['PATH'].endswith(os.pathsep.join(['/a', '/b'])))
        self.assertEqual(e['PYTHONUTF8'], '1')

    def test_fuentes_por_sistema(self):
        self.assertTrue(plataforma.fuentes_negrita('win32')[0].lower().endswith('arialbd.ttf'))
        self.assertIn('/System/Library/Fonts/Supplemental/Arial Bold.ttf', plataforma.fuentes_negrita('darwin'))
        self.assertTrue(plataforma.fuentes_negrita('linux'))

    def test_voz_del_sistema(self):
        mac = plataforma.orden_voz_sistema('f.txt', 'f.aiff', velocidad=1.0, plataforma='darwin')
        self.assertEqual(mac[:3], ['say', '-v', 'Monica'])
        win = plataforma.orden_voz_sistema('C:\\t\\f.txt', "C:\\t\\o'k.wav", velocidad=1.2, plataforma='win32')
        self.assertEqual(win[0], 'powershell')
        self.assertIn('System.Speech', win[-1])
        self.assertIn("o''k.wav", win[-1])                 # comillas escapadas para PowerShell
        self.assertIn('$s.Rate = 2', win[-1])
        self.assertEqual(plataforma.extension_voz_sistema('win32'), '.wav')
        self.assertEqual(plataforma.voz_defecto('es-ES', 'win32'), None)

    def test_venv_python(self):
        self.assertEqual(plataforma.venv_python('voz', 'win32').parts[-2:], ('Scripts', 'python.exe'))
        self.assertEqual(plataforma.venv_python('voz', 'darwin').parts[-2:], ('bin', 'python'))

    def test_pid_vivo_y_temporal(self):
        self.assertTrue(plataforma.pid_vivo(os.getpid()))
        self.assertFalse(plataforma.pid_vivo(0))
        self.assertFalse(plataforma.pid_vivo('nada'))
        self.assertTrue(plataforma.temporal().is_dir())

    def test_despierto_no_falla(self):
        with plataforma.despierto(False):
            pass

    def test_chrome_y_orden(self):
        self.assertTrue(plataforma.chrome())
        self.assertTrue(os.path.isabs(plataforma.orden(['python3' if shutil_which('python3') else 'python'])[0]))


def shutil_which(x):
    import shutil
    return shutil.which(x)


class Programacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from motor import cuenta, plist
        cls.plist = plist
        cls.c = cuenta.cargar('ejemplo', con_env=False)

    def test_mac_sigue_generando_plist(self):
        out, _ = self.plist.generar(self.c, sistema='darwin')
        self.assertIn('com.fabrica.reels.ejemplo.semana.plist', out)
        self.assertEqual(len([k for k in out if k.endswith('.plist')]), 4)

    def test_windows_genera_tareas_validas(self):
        out, avisos = self.plist.generar(self.c, sistema='win32')
        xmls = [k for k in out if k.endswith('.xml')]
        self.assertEqual(len(xmls), 4)
        for k in xmls:
            texto = out[k].decode('utf-16')
            xml.dom.minidom.parseString(texto.encode('utf-16'))      # XML bien formado
            self.assertIn('motor.rutina --cuenta ejemplo', texto)
        semana = out['com.fabrica.reels.ejemplo.semana.xml'].decode('utf-16')
        self.assertIn('<Wednesday />', semana)                       # tanda: miércoles 00:30
        self.assertIn('T00:30:00', semana)
        resp = out['com.fabrica.reels.ejemplo.respuestas.xml'].decode('utf-16')
        self.assertIn('<Interval>PT15M</Interval>', resp)
        cmd = out['instalar-tareas.cmd'].decode()
        self.assertEqual(cmd.count('schtasks /Create'), 4)
        self.assertIn('\r\n', cmd)

    def test_linux_genera_crontab(self):
        out, _ = self.plist.generar(self.c, sistema='linux')
        lineas = [l for l in out['crontab.txt'].decode().splitlines() if not l.startswith('#')]
        self.assertTrue(lineas[0].startswith('30 0 * * 3 '))         # miércoles (cron: 0 = domingo)

    def test_windows_simulado_desde_sys_platform(self):
        with mock.patch.object(sys, 'platform', 'win32'):
            out, _ = self.plist.generar(self.c)
        self.assertIn('instalar-tareas.cmd', out)


class Kit(unittest.TestCase):
    def test_cola_gpu_partir(self):
        import cola_gpu
        self.assertEqual(cola_gpu.partir(['--log', 'l', '--hecha', 'h', '--', 'py', 'x']), ('l', 'h', ['py', 'x']))
        self.assertEqual(cola_gpu.partir(['py', 'x', '--solo', '1']), (None, None, ['py', 'x', '--solo', '1']))

    def test_cola_gpu_ejecuta_y_deja_el_codigo(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, 'FABRICA_GPU_LOCK': str(Path(d) / 'l'), 'FABRICA_GPU_COLA': str(Path(d) / 'c')}
            hecha, log = Path(d) / 'hecha', Path(d) / 'log'
            r = subprocess.run([sys.executable, str(RAIZ / 'plantillas/kit/cola_gpu.py'), '--log', str(log), '--hecha',
                                str(hecha), '--', sys.executable, '-c', 'print("hola"); raise SystemExit(3)'], env=env)
            self.assertEqual(r.returncode, 3)
            self.assertEqual(hecha.read_text(), '3')
            self.assertIn('hola', log.read_text())

    def test_con_render(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, 'FABRICA_RENDER_LOCK': str(Path(d) / 'r')}
            r = subprocess.run([sys.executable, str(RAIZ / 'plantillas/kit/con_render.py'), '--', sys.executable, '-c', 'pass'],
                               env=env)
            self.assertEqual(r.returncode, 0)
            self.assertFalse(any(Path(d).iterdir()))                  # el candado se quita al acabar


class Instalador(unittest.TestCase):
    def test_relativo_con_barras(self):
        import instalar_en
        self.assertEqual(instalar_en.relativo('/a/app/app/api/x', '/a/app/lib/embudo'), '../../../lib/embudo')


if __name__ == '__main__':
    unittest.main()
