#!/usr/bin/env python3
"""Capturas de revisión con las zonas de Instagram pintadas en rojo encima.

    python kit/guias.py <proyecto> 1.2,5,9.8

Pone la clase «con-guias» en #root solo durante las capturas y deja index.html como estaba al acabar.
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_comun import orden  # noqa: E402


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    p = Path(sys.argv[1])
    idx, copia = p / 'index.html', p / '.index.sin-guias.html'
    shutil.copy(idx, copia)
    try:
        idx.write_text(copia.read_text(encoding='utf-8').replace('id="root" ', 'id="root" class="con-guias" ', 1),
                       encoding='utf-8')
        r = subprocess.run(orden(['npx', '-y', 'hyperframes', 'snapshot', '--at', sys.argv[2]]), cwd=str(p),
                           capture_output=True, text=True)
        for linea in (r.stdout or '').splitlines():
            if 'contact-sheet' in linea or 'png' in linea:
                print(linea)
        sys.exit(r.returncode)
    finally:
        shutil.move(str(copia), str(idx))


if __name__ == '__main__':
    main()
