#!/usr/bin/env python3
"""Mete el embudo (embudo/modulo) en una app Next existente con App Router. Igual en macOS, Windows y Linux.

  - el módulo en <app>/lib/embudo/ (o <app>/src/lib/embudo/ si la app usa src/), y su enchufe conexion.ts si no está;
  - las rutas: /api/zernio/webhook, /api/recursos, /api/publicaciones, /api/leads/recuento, /api/embudo/vigilar,
    <ruta-guia>/[codigo] y /privacidad;
  - el SQL del embudo al final de db/schema.sql, entre «embudo:inicio» y «embudo:fin»;
  - la cabecera noindex de la guía en next.config;
  - el cron del vigilante (cada 10 min) en vercel.json.
Es idempotente: lo que ya está igual no se toca. Lo que está y es distinto NO se pisa: enseña el diff y termina con
código 1; con --forzar, se pisa. conexion.ts es de la app: se crea una vez y no se vuelve a tocar nunca.
No instala paquetes, no migra y no despliega: al final dice lo que falta.

Uso: python embudo/instalar_en.py <ruta-app-next> [--forzar] [--dry-run] [--ruta-guia /guia] [--sin-privacidad]
  --ruta-guia      dónde vive la guía (por defecto $EMBUDO_RUTA_GUIA o /guia). EMBUDO_RUTA_GUIA en Vercel tiene que
                   ser la misma.
  --sin-privacidad no pone /privacidad (la cuenta tiene la suya: EMBUDO_RUTA_PRIVACIDAD apunta a ella)
  --dry-run        dice lo que haría, sin escribir nada
"""
import argparse
import difflib
import json
import os
import re
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MODULO = AQUI / 'modulo'
CRON_RUTA = '/api/embudo/vigilar'
CRON_HORARIO = '*/10 * * * *'
INICIO, FIN = '-- ── embudo:inicio', '-- ── embudo:fin'


class Instalador:
    def __init__(self, app, forzar, seco):
        self.app, self.forzar, self.seco = app, forzar, seco
        self.nuevos = self.iguales = self.distintos = self.pisados = 0
        self.pendientes = []

    def corto(self, p):
        try:
            return Path(p).relative_to(self.app).as_posix()
        except ValueError:
            return str(p)

    def diff(self, actual, nuevo, etiqueta):
        d = difflib.unified_diff(actual.splitlines(), nuevo.splitlines(), f'{etiqueta} (en la app)', 'módulo', lineterm='')
        for linea in d:
            print('      ' + linea)

    def poner_texto(self, texto, destino):
        """Escribe el texto en destino si no está; si está igual, nada; si es distinto, el diff (y lo pisa con --forzar)."""
        destino = Path(destino)
        if not destino.exists():
            print(f'  + {self.corto(destino)}')
            if not self.seco:
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(texto.encode('utf-8'))
            self.nuevos += 1
            return
        actual = destino.read_bytes().decode('utf-8', errors='replace')
        if actual == texto:
            self.iguales += 1
            return
        print(f'  ≠ {self.corto(destino)} es distinto del módulo:')
        self.diff(actual, texto, self.corto(destino))
        if self.forzar:
            print('    → pisado (--forzar)')
            if not self.seco:
                destino.write_bytes(texto.encode('utf-8'))
            self.pisados += 1
        else:
            print('    → no se toca (con --forzar se pisa)')
            self.distintos += 1

    def poner(self, origen, destino):
        self.poner_texto(Path(origen).read_bytes().decode('utf-8'), destino)


def relativo(desde, hasta):
    r = os.path.relpath(hasta, desde).replace(os.sep, '/')
    return r if r.startswith('.') else './' + r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('app')
    ap.add_argument('--forzar', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--ruta-guia', default=os.environ.get('EMBUDO_RUTA_GUIA') or '/guia')
    ap.add_argument('--sin-privacidad', action='store_true')
    a = ap.parse_args()

    app = Path(a.app)
    if not app.is_dir():
        sys.exit(f'No existe la carpeta {app}')
    app = app.resolve()
    pkg = app / 'package.json'
    if not pkg.is_file():
        sys.exit(f'{app} no tiene package.json: no parece una app Next')
    if '"next"' not in pkg.read_text(encoding='utf-8'):
        sys.exit(f'{app} no depende de next')
    ruta_guia = '/' + a.ruta_guia.strip('/')
    if not re.fullmatch(r'(/[a-z0-9_-]+)+', ruta_guia):
        sys.exit(f'--ruta-guia no válida: {ruta_guia} (p. ej. /guia)')
    if ruta_guia == '/api' or ruta_guia.startswith('/api/'):
        sys.exit('--ruta-guia no puede ir bajo /api')
    if (app / 'app').is_dir():
        raiz = app
    elif (app / 'src' / 'app').is_dir():
        raiz = app / 'src'
    else:
        sys.exit(f'{app} no tiene app/ ni src/app/ (hace falta el App Router)')
    lib, rutas = raiz / 'lib' / 'embudo', raiz / 'app'
    I = Instalador(app, a.forzar, a.dry_run)

    print(f'Embudo → {app}')
    if a.dry_run:
        print('(--dry-run: no se escribe nada)')

    # ── 1. El módulo
    print(f'Módulo en {I.corto(lib)}/')
    for f in [*sorted(MODULO.glob('*.ts')), *sorted(MODULO.glob('*.tsx')), *sorted(MODULO.glob('*.css'))]:
        if f.name != 'conexion.ts':
            I.poner(f, lib / f.name)
    for f in sorted((MODULO / 'pruebas').iterdir()):
        if f.is_file():
            I.poner(f, lib / 'pruebas' / f.name)
    if lib.is_dir():
        for f in sorted(lib.iterdir()):
            if f.name in ('conexion.ts', 'pruebas'):
                continue
            if not (MODULO / f.name).exists():
                print(f'  ? {I.corto(f)} ya no está en el módulo (bórralo si no es tuyo)')
                I.pendientes.append(f'revisar {I.corto(f)}, que ya no está en el módulo')
    if (lib / 'conexion.ts').exists():
        print(f'  = {I.corto(lib / "conexion.ts")} es de la app: no se toca')
    else:
        db = raiz / 'lib' / 'db.ts'
        texto_db = db.read_text(encoding='utf-8') if db.is_file() else ''
        exporta = lambda n: re.search(rf'export (async )?(function|const) {n}[ (<:=]', texto_db)
        if exporta('sql') and exporta('registrar'):
            print('  (la app tiene lib/db.ts con sql y registrar: el enchufe usa los suyos)')
            I.poner(MODULO / 'plantillas' / 'conexion-db-propia.ts', lib / 'conexion.ts')
        else:
            I.poner(MODULO / 'conexion.ts', lib / 'conexion.ts')
            if '"@neondatabase/serverless"' not in pkg.read_text(encoding='utf-8'):
                I.pendientes.append('npm install @neondatabase/serverless (lo usa lib/embudo/conexion.ts)')

    # ── 2. Las rutas
    print(f'Rutas en {I.corto(rutas)}/')

    def ruta(plantilla, destino):
        texto = (MODULO / 'plantillas' / plantilla).read_text(encoding='utf-8')
        I.poner_texto(texto.replace('__EMBUDO__', relativo(destino.parent, lib)), destino)

    ruta('api/zernio/webhook/route.ts', rutas / 'api/zernio/webhook/route.ts')
    ruta('api/recursos/route.ts', rutas / 'api/recursos/route.ts')
    ruta('api/publicaciones/route.ts', rutas / 'api/publicaciones/route.ts')
    ruta('api/leads/recuento/route.ts', rutas / 'api/leads/recuento/route.ts')
    ruta('api/embudo/vigilar/route.ts', rutas / 'api/embudo/vigilar/route.ts')
    ruta('guia/page.tsx', rutas.joinpath(*ruta_guia.strip('/').split('/'), '[codigo]', 'page.tsx'))
    if not a.sin_privacidad:
        ruta('privacidad/page.tsx', rutas / 'privacidad/page.tsx')

    # ── 3. El SQL
    esquema = app / 'db' / 'schema.sql'
    modulo_sql = (MODULO / 'esquema.sql').read_text(encoding='utf-8')
    print(f'SQL en {I.corto(esquema)}')
    if not esquema.is_file():
        I.poner_texto(modulo_sql, esquema)
        I.pendientes.append('la app no tenía db/schema.sql: se ha creado solo con el embudo; aplícalo con tu migrador '
                            '(o el scripts/migrate.mjs de embudo/app)')
    else:
        texto = esquema.read_text(encoding='utf-8')
        lineas = texto.splitlines(keepends=True)
        if not any(l.startswith(INICIO) for l in lineas):
            if re.search(r'CREATE TABLE IF NOT EXISTS (recursos|leads|ig_comentarios) ', texto):
                print('  ! el esquema ya crea tablas del embudo sin las marcas (¿un embudo anterior?): se añade el bloque igual;')
                print('    son CREATE … IF NOT EXISTS, así que no rompe, pero quita el trozo viejo para no tenerlo dos veces')
                I.pendientes.append('quitar del db/schema.sql el trozo viejo del embudo (fuera de embudo:inicio/fin)')
            print('  + bloque embudo:inicio…embudo:fin al final')
            if not a.dry_run:
                esquema.write_text(texto + '\n' + modulo_sql, encoding='utf-8')
            I.nuevos += 1
            I.pendientes.append('aplicar el esquema a la base (npm run db:migrate o el migrador de la app)')
        else:
            i = next(k for k, l in enumerate(lineas) if l.startswith(INICIO))
            j = next((k for k in range(i, len(lineas)) if lineas[k].startswith(FIN)), len(lineas) - 1)
            bloque = ''.join(lineas[i:j + 1])
            if bloque == modulo_sql:
                I.iguales += 1
            else:
                print(f'  ≠ el bloque del embudo en {I.corto(esquema)} es distinto del módulo:')
                I.diff(bloque, modulo_sql, 'schema.sql')
                if a.forzar:
                    print('    → cambiado (--forzar)')
                    if not a.dry_run:
                        esquema.write_text(''.join(lineas[:i]) + modulo_sql + ''.join(lineas[j + 1:]), encoding='utf-8')
                    I.pisados += 1
                    I.pendientes.append('aplicar el esquema a la base (npm run db:migrate o el migrador de la app)')
                else:
                    print('    → no se toca (con --forzar se cambia)')
                    I.distintos += 1

    # ── 4. La cabecera noindex
    conf = next((app / c for c in ('next.config.mjs', 'next.config.js', 'next.config.ts') if (app / c).is_file()), None)
    entrada = f"{{ source: '{ruta_guia}/:codigo*', headers: [{{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }}] }}"
    trozo = ('  // embudo:noindex · las guías de los magnets no se indexan: además de la metadata, la cabecera (la ve un `curl -I`)\n'
             '  async headers() {\n'
             f'    return [{entrada}]\n'
             '  },\n')
    apertura = re.compile(r'^(export default \{|const nextConfig[^=]*= \{|module\.exports = \{)[ \t]*$', re.M)
    if conf is None:
        conf = app / 'next.config.mjs'
        print('Cabecera noindex: + next.config.mjs')
        if not a.dry_run:
            conf.write_text("/** @type {import('next').NextConfig} */\nexport default {\n" + trozo + '}\n', encoding='utf-8')
        I.nuevos += 1
    else:
        texto = conf.read_text(encoding='utf-8')
        if 'embudo:noindex' in texto:
            if f"source: '{ruta_guia}/:codigo*'" in texto:
                I.iguales += 1
            else:
                print(f'Cabecera noindex: ! {I.corto(conf)} la tiene para otra ruta que {ruta_guia}; cámbiala a mano:')
                print(''.join('      ' + l + '\n' for l in trozo.splitlines()), end='')
                I.distintos += 1
        elif re.search(r'headers\s*\(', texto):
            print(f'Cabecera noindex: ! {I.corto(conf)} ya tiene su headers(): añade a mano esta entrada a lo que devuelve:')
            print(f'      {entrada}  // embudo:noindex')
            I.pendientes.append(f'la cabecera noindex de {ruta_guia} en {I.corto(conf)} (ya tenía headers())')
        elif apertura.search(texto):
            print(f'Cabecera noindex: + en {I.corto(conf)}')
            if not a.dry_run:
                m = apertura.search(texto)
                fin_linea = texto.index('\n', m.end()) + 1 if '\n' in texto[m.end():] else len(texto)
                conf.write_text(texto[:fin_linea] + trozo + texto[fin_linea:], encoding='utf-8')
            I.nuevos += 1
        else:
            print(f'Cabecera noindex: ! no sé dónde meterla en {I.corto(conf)}; añade esto a la configuración:')
            print(''.join('      ' + l + '\n' for l in trozo.splitlines()), end='')
            I.pendientes.append(f'la cabecera noindex de {ruta_guia} en {I.corto(conf)}')

    # ── 5. El cron del vigilante: se añade la entrada a "crons"
    vercel = app / 'vercel.json'
    nueva = {'path': CRON_RUTA, 'schedule': CRON_HORARIO}
    if not vercel.exists():
        if not a.dry_run:
            vercel.write_text(json.dumps({'crons': [nueva]}, indent=2) + '\n', encoding='utf-8')
        print(f'Cron: + vercel.json con {CRON_RUTA} cada 10 min')
        I.nuevos += 1
    else:
        try:
            datos = json.loads(vercel.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            datos = None
        if datos is None:
            print(f'Cron: ! vercel.json no es JSON válido; añade a mano {json.dumps(nueva)} a crons')
            I.pendientes.append(f'el cron de {CRON_RUTA} en vercel.json')
        else:
            crons = datos.get('crons') if isinstance(datos.get('crons'), list) else None
            ya = next((c for c in crons or [] if isinstance(c, dict) and c.get('path') == CRON_RUTA), None)
            if ya and ya.get('schedule') == CRON_HORARIO:
                I.iguales += 1
            elif ya:
                print(f'Cron: = {CRON_RUTA} ya está en vercel.json con otro horario ({ya.get("schedule")}): no se toca')
            else:
                datos.setdefault('crons', []) if crons is not None else datos.__setitem__('crons', [])
                datos['crons'].append(nueva)
                if not a.dry_run:
                    vercel.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
                print(f'Cron: + {CRON_RUTA} cada 10 min en vercel.json')
                I.nuevos += 1

    # ── Resumen
    print()
    print(f'Hecho: {I.nuevos} nuevos, {I.iguales} iguales, {I.pisados} pisados, {I.distintos} distintos sin tocar.')
    if ruta_guia != '/guia':
        I.pendientes.append(f'EMBUDO_RUTA_GUIA={ruta_guia} en las variables de Vercel')
    if a.sin_privacidad:
        I.pendientes.append('EMBUDO_RUTA_PRIVACIDAD apuntando a la privacidad de la cuenta')
    I.pendientes.append('las variables (embudo/app/.env.ejemplo): ZERNIO_*, RECURSOS_SECRET, FABRICA_SECRET, CRON_SECRET y EMBUDO_*')
    print('Falta (esto no lo hace el instalador):' + ''.join(f'\n  - {p}' for p in I.pendientes))
    if I.distintos:
        print(f'\nHay {I.distintos} archivos distintos sin tocar: revisa el diff y repite con --forzar si quieres los del módulo.')
        sys.exit(1)


if __name__ == '__main__':
    main()
