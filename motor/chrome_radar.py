#!/usr/bin/env python3
"""EL CHROME DEL RADAR: el Chrome con depuración remota en el puerto 9222 y la sesión de Instagram iniciada.

Lo usan el radar (ig-research) y motor/intro_original.py para bajar reels de Instagram. Si no está abierto, se abre
con el perfil de ig-research (IG_RESEARCH_DIR, por defecto ~/.claude/skills/ig-research/chrome-profile).
"""
import os
import subprocess
import time
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from motor import plataforma  # noqa: E402

IG = Path(os.environ.get('IG_RESEARCH_DIR') or Path.home() / '.claude/skills/ig-research')


def chrome_listo():
    try:
        urllib.request.urlopen('http://localhost:9222/json/version', timeout=3).read()
        return True
    except Exception:  # noqa: BLE001
        return False


def asegurar_chrome():
    if chrome_listo():
        return True
    print('abro el Chrome del radar (9222)', flush=True)
    subprocess.Popen([plataforma.chrome(), '--remote-debugging-port=9222', f'--user-data-dir={IG / "chrome-profile"}', '--no-first-run',
                      '--no-default-browser-check', 'https://www.instagram.com/'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **plataforma.separar())
    for _ in range(30):
        time.sleep(2)
        if chrome_listo():
            time.sleep(8)
            return True
    return False
