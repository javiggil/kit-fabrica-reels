#!/usr/bin/env python3
"""UN SOLO COMANDO: guion + voz -> datos, plan de escenas e index.html (lee config.json y personaje.svg)
    python3 motor/hacer-reel.py guion/guion.md voz/voz.wav [--keyword TUPALABRA]
Sin --keyword usa la de config.json. Ejecutalo desde la carpeta del reel."""
import os, subprocess, sys
AQUI = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) < 3 or sys.argv[1].startswith('-'):
    sys.exit(__doc__)
for paso in ('preparar.py', 'construir.py'):
    args = sys.argv[1:] if paso == 'preparar.py' else []
    r = subprocess.run([sys.executable, '-B', os.path.join(AQUI, paso)] + args)
    if r.returncode: sys.exit(r.returncode)
