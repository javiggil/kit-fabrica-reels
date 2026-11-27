#!/usr/bin/env python3
"""Despliega la web del embudo sin tocar nada a mano (4-nov-2026).

Automático: un push y se despliega solo; después se comprueba que se ha desplegado. La web está conectada a GitHub: Vercel despliega solo cada push a la rama
de producción que toque su carpeta, y deja en el commit un estado «Vercel» (success / failure). Este script:

    1. comprueba la web: `npm run tipos` y `npm run probar:bot` (si no pasan, no sube nada);
    2. hace commit SOLO de las rutas del embudo (embudo.web_rutas; por defecto <web_dir>/lib/embudo) con el mensaje dado;
    3. hace push a la rama (embudo.web_rama, main), trayendo antes lo que haya en el remoto (rebase con autostash);
    4. espera el estado «Vercel» del commit en GitHub (gh api) hasta success o failure (10 min como mucho);
    5. comprueba que la web responde (la privacidad, 200).

Con --redeploy (por ejemplo, después de cambiar EMBUDO_TEXTOS en Vercel, que solo se lee al desplegar) no hay código
que subir: vuelve a desplegar en Vercel el último despliegue de producción y espera a que esté listo.

En cuenta.yaml (embudo):
    web_repo: ~/Developer/mi-web       # el repo git de la web (conectado a Vercel por GitHub)
    web_dir: web                        # la carpeta de la web dentro del repo (la Root Directory de Vercel)
    web_rama: main                      # la rama de producción
    web_rutas: [web/lib/embudo]         # lo único que este script commitea

Uso:
    python3 -m motor.desplegar_web --cuenta ejemplo -m "El bot: votos con la voz de X"
    python3 -m motor.desplegar_web --cuenta ejemplo --redeploy
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from motor import cuenta as C

ESPERA_MAX = 600


def sh(cmd, cwd, entrada=None, ok=True):
    cmd = [shutil.which(cmd[0]) or cmd[0], *cmd[1:]]       # en Windows, npm es npm.cmd
    r = subprocess.run(cmd, cwd=cwd, input=entrada, capture_output=True, text=True)
    if ok and r.returncode:
        sys.exit(f'falló {" ".join(cmd)}:\n{(r.stdout + r.stderr)[-1500:]}')
    return r


def config(c):
    em = C._leer_yaml(c.yaml).get('embudo') or {}
    repo = Path(str(em.get('web_repo') or '')).expanduser()
    if not (repo / '.git').exists():
        sys.exit(f'{c.nombre}: embudo.web_repo tiene que ser el repo git de la web (ahora: «{em.get("web_repo")}»)')
    web_dir = str(em.get('web_dir') or '.')
    return repo, repo / web_dir, str(em.get('web_rama') or 'main'), [str(x) for x in (em.get('web_rutas') or [f'{web_dir}/lib/embudo'])]


def origen_github(repo):
    url = sh(['git', 'remote', 'get-url', 'origin'], repo).stdout.strip()
    m = re.search(r'github\.com[:/](.+?)(?:\.git)?$', url)
    if not m:
        sys.exit(f'el origin de {repo} no es de GitHub ({url}): Vercel no despliega por push')
    return m.group(1)


def espera_vercel(slug, sha):
    t0 = time.time()
    while time.time() - t0 < ESPERA_MAX:
        r = sh(['gh', 'api', f'repos/{slug}/commits/{sha}/status'], '.', ok=False)
        if r.returncode == 0:
            st = [s for s in json.loads(r.stdout).get('statuses', []) if s.get('context', '').startswith('Vercel')]
            if st and st[0]['state'] in ('success', 'failure', 'error'):
                return st[0]['state'], st[0].get('target_url')
        time.sleep(10)
    return 'sin_estado', None


def responde(c):
    url = c.web_base + (c.privacidad if c.privacidad.startswith('/') else '/privacidad')
    for _ in range(6):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                if r.status == 200:
                    return url
        except Exception:
            pass
        time.sleep(5)
    return None


def main():
    ap = argparse.ArgumentParser(description='Despliega la web del embudo por push a GitHub y comprueba que sale')
    C.añadir_argumento(ap)
    ap.add_argument('-m', '--mensaje', help='el mensaje del commit (obligatorio salvo con --redeploy)')
    ap.add_argument('--redeploy', action='store_true', help='solo volver a desplegar producción (p. ej. tras cambiar una variable)')
    a = ap.parse_args()
    c = C.cargar_o_salir(a.cuenta)
    repo, web, rama, rutas = config(c)

    if a.redeploy:
        npx = [shutil.which('npx') or 'npx', '--yes', 'vercel@latest']
        ls = sh(npx + ['ls', '--prod'], web)
        urls = re.findall(r'https://[\w.-]+\.vercel\.app', ls.stdout + ls.stderr)
        if not urls:
            sys.exit('no encuentro el último despliegue de producción')
        r = sh(npx + ['redeploy', urls[0], '--target', 'production'], web)
        print((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else 'redeploy lanzado')
        u = responde(c)
        print(f'OK: producción redesplegada y {u} responde' if u else 'AVISO: redesplegado, pero la web no responde')
        sys.exit(0 if u else 1)

    if not a.mensaje:
        sys.exit('falta -m «mensaje del commit»')
    rama_actual = sh(['git', 'branch', '--show-current'], repo).stdout.strip()
    if rama_actual != rama:
        sys.exit(f'{repo} está en la rama «{rama_actual}», no en «{rama}»: no despliego desde otra rama')
    # 1. la web, comprobada
    sh(['npm', 'run', 'tipos'], web)
    if '"probar:bot"' in (web / 'package.json').read_text():
        sh(['npm', 'run', 'probar:bot'], web)
    # 2. commit solo del embudo
    sh(['git', 'add', '--', *rutas], repo)
    hay_cambios = bool(sh(['git', 'diff', '--cached', '--quiet'], repo, ok=False).returncode)
    # los commits locales que aún no están en el remoto (p. ej. un agente que commiteó sin subir) también se despliegan
    sh(['git', 'fetch', '-q', 'origin', rama], repo)
    pendientes = sh(['git', 'rev-list', '--count', f'origin/{rama}..HEAD'], repo).stdout.strip()
    if not hay_cambios and pendientes in ('', '0'):
        sys.exit(f'no hay cambios en {", ".join(rutas)} ni commits sin subir: nada que desplegar (¿querías --redeploy?)')
    if hay_cambios:
        sh(['git', 'commit', '-m', a.mensaje, '--', *rutas], repo)
    else:
        print(f'sin cambios nuevos en {", ".join(rutas)}; subo {pendientes} commit(s) local(es) pendiente(s)', flush=True)
    # 3. push (con lo del remoto debajo)
    sh(['git', 'pull', '--rebase', '--autostash', 'origin', rama], repo)
    sh(['git', 'push', 'origin', rama], repo)
    sha = sh(['git', 'rev-parse', 'HEAD'], repo).stdout.strip()
    slug = origen_github(repo)
    print(f'push {sha[:7]} a {slug}@{rama}; esperando a Vercel…', flush=True)
    # 4. Vercel
    estado, url = espera_vercel(slug, sha)
    if estado != 'success':
        sys.exit(f'Vercel: {estado} {url or ""} (el commit {sha[:7]} está subido; mira el despliegue)')
    # 5. la web responde
    u = responde(c)
    if not u:
        sys.exit(f'Vercel dice success ({url}) pero {c.web_base} no responde')
    print(f'OK: desplegado {sha[:7]} ({url}) y {u} responde')


if __name__ == '__main__':
    main()
