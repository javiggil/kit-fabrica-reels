#!/usr/bin/env python3
"""NUEVA CUENTA de la fábrica de Reels (ESPEC.md). Igual en macOS, Windows y Linux. No llama a ninguna API, no
instala nada y no imprime ningún secreto.

    python nueva_cuenta.py <nombre> [--dry-run]
        1. copia cuentas/ejemplo/ a cuentas/<nombre>/ (nombre y rutas.datos ya puestos; lo demás, a rellenar);
        2. crea ~/.config/fabrica/<nombre>.env con SOLO los nombres de las variables (permisos 600), si no existe;
        3. genera la programación (motor/plist.py: plist de launchd en Mac, tareas del Programador de tareas en Windows,
           crontab en Linux) en <rutas.datos>/programacion/, SIN instalarla;
        4. comprueba que el repo sigue limpio (python -m motor.preflight --repo) e imprime los pasos que faltan.

<nombre>: [a-z0-9-], como la carpeta de cuentas/. Con --dry-run solo dice lo que haría.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from motor import plataforma  # noqa: E402

PY = plataforma.python()
DIR_ENV = Path.home() / '.config' / 'fabrica'
# las variables del env (ESPEC.md): solo los nombres, nunca un valor
VARIABLES = ['ZERNIO_API_KEY', 'ZERNIO_WEBHOOK_SECRET', 'RECURSOS_SECRET', 'FABRICA_SECRET', 'CORREO_A', 'CORREO_PUENTE',
             'CORREO_SMTP_HOST', 'CORREO_SMTP_PORT', 'CORREO_SMTP_USER', 'CORREO_SMTP_PASS', 'CORREO_IMAP_HOST']


def yaml_de(nombre):
    """El cuenta.yaml de ejemplo con el nombre, la marca provisional, el Instagram y rutas.datos de la cuenta nueva."""
    t = (RAIZ / 'cuentas' / 'ejemplo' / 'cuenta.yaml').read_text(encoding='utf-8')
    t = re.sub(r'^nombre: ejemplo ', f'nombre: {nombre} ', t, count=1, flags=re.M)
    t = t.replace('~/fabrica-datos/ejemplo', f'~/fabrica-datos/{nombre}')
    t = re.sub(r'^marca: "Cuenta de ejemplo"', f'marca: "{nombre}"', t, count=1, flags=re.M)
    t = re.sub(r'^instagram: cuentadeejemplo', f'instagram: {nombre}', t, count=1, flags=re.M)
    return t


def texto_env(nombre):
    return '\n'.join([f'# Secretos de la cuenta {nombre} de fabrica-reels (ESPEC.md). Nunca en el repo. Permisos 600.',
                      '# El correo: CORREO_SMTP_HOST/USER/PASS (y PORT si no es 465) y CORREO_IMAP_HOST para leer las '
                      'respuestas; o CORREO_PUENTE (ruta a un enviar.py compatible).',
                      *[f'{v}=' for v in VARIABLES]]) + '\n'


def instalar_texto():
    if plataforma.ES_WIN:
        return 'ejecuta <rutas.datos>\\programacion\\instalar-tareas.cmd (quitar-tareas.cmd las borra)'
    if plataforma.ES_MAC:
        return ('cp <rutas.datos>/programacion/*.plist ~/Library/LaunchAgents/ y\n'
                '      launchctl bootstrap gui/$(id -u) <plist> (antes: mkdir -p ~/Library/Logs/fabrica)')
    return 'añade <rutas.datos>/programacion/crontab.txt con crontab -e'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('nombre')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    nombre, seco = a.nombre, a.dry_run
    if not re.fullmatch(r'[a-z0-9-]+', nombre):
        sys.exit(f'El nombre solo lleva a-z, 0-9 y guiones: {nombre}')
    if nombre == 'ejemplo':
        sys.exit('«ejemplo» es la plantilla de cuentas: elige otro nombre')

    def hacer(desc, f=None):
        print(f'  [dry-run] {desc}' if seco else f'  {desc}')
        if not seco and f:
            f()

    dest = RAIZ / 'cuentas' / nombre
    if dest.exists():
        sys.exit(f'Ya existe cuentas/{nombre}/: no la piso (bórrala tú si quieres empezar de cero)')
    print(f'Cuenta nueva: {nombre}' + (' (dry-run)' if seco else ''))
    print('Configuración:')

    def copiar():
        dest.mkdir(parents=True)
        (dest / 'cuenta.yaml').write_text(yaml_de(nombre), encoding='utf-8')
    hacer(f'cuentas/ejemplo/ → cuentas/{nombre}/ (nombre, marca provisional y rutas.datos = ~/fabrica-datos/{nombre})', copiar)

    print('Env:')
    env = DIR_ENV / f'{nombre}.env'
    if env.exists():
        print(f'  ya está {env}: no lo toco')
    else:
        def carpeta():
            DIR_ENV.mkdir(parents=True, exist_ok=True)
            os.chmod(DIR_ENV, 0o700)          # en Windows solo cuenta el permiso de escritura: la carpeta es del usuario

        def escribir():
            fd = os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(texto_env(nombre))
        hacer(f'carpeta {DIR_ENV} (700)', carpeta)
        hacer(f'{env} con los nombres de las variables, sin valores (600)', escribir)

    print('Programación:')
    if seco:
        print(f'  [dry-run] python -m motor.plist --cuenta {nombre} --salida ~/fabrica-datos/{nombre}/programacion (sin instalar)')
    else:
        try:
            from motor import cuenta
            c = cuenta.cargar(nombre, con_env=False)
            datos = c.ruta('datos') if c.tiene_ruta('datos') else None
        except SystemExit as x:
            datos = None
            print(f'  (no he podido leer la cuenta: {x}; la programación, otro día con python -m motor.plist)')
        except Exception as x:  # noqa: BLE001
            datos = None
            print(f'  (no he podido leer la cuenta: {x}; la programación, otro día con python -m motor.plist)')
        if datos:
            from motor.preflight import volumen_de
            vol = volumen_de(datos)
            if vol and not Path(vol).exists():
                print(f'  (el disco {vol} no está montado: la programación, otro día con python -m motor.plist)')
            else:
                r = subprocess.run([PY, '-m', 'motor.plist', '--cuenta', nombre, '--salida', str(Path(datos) / 'programacion')],
                                   cwd=str(RAIZ), capture_output=True, text=True)
                print(f'  programación → {Path(datos) / "programacion"} (sin instalar)' if r.returncode == 0 else
                      f'  no se ha podido generar: {(r.stderr or r.stdout).strip()[-300:]}')

    print('Repo:')
    if seco:
        print(f'  [dry-run] python -m motor.preflight --cuenta {nombre} --repo')
    else:
        r = subprocess.run([PY, '-m', 'motor.preflight', '--cuenta', nombre, '--repo'], cwd=str(RAIZ), capture_output=True,
                           text=True)
        print(''.join('  ' + l + '\n' for l in (r.stdout + r.stderr).strip().splitlines()), end='')
        if r.returncode:
            print('  OJO: el repo tiene algo que no puede entrar (arriba). Arréglalo antes de hacer commit.', file=sys.stderr)

    print(f"""
Pasos para dejar la cuenta {nombre} lista (en este orden; la skill .claude/skills/fabrica los guía):
  1. Rellena cuentas/{nombre}/cuenta.yaml: marca, instagram, nicho, público, aviso legal, prohibidas, dinámica,
     estilo, publicación y rutas. Valídalo: python -m motor.cuenta --cuenta {nombre}
  2. Zernio: conecta la cuenta de Instagram, que tiene que ser PROFESIONAL y con acceso a los mensajes (lo pide el bot
     de DMs). Pon zernio.account_id y zernio.profile_id en el yaml y la clave en {env}.
  3. El embudo, una de dos:
       - app propia: Vercel + Neon, con embudo/DESPLEGAR.md;
       - o meterlo en una web Next que ya tengas: python embudo/instalar_en.py <ruta-de-la-web>.
     Pon embudo.web_base en el yaml y RECURSOS_SECRET y FABRICA_SECRET en el env (los mismos que en Vercel).
  4. El webhook de Zernio → <web_base>/api/zernio/webhook, con ZERNIO_WEBHOOK_SECRET (embudo/DESPLEGAR.md).
     La voz del bot: todo lo que dice (DMs y respuestas públicas) lo dice el personaje que lleva la cuenta, con su
     carácter. Escribe sus textos en embudo.textos (y los votos en embudo.votos) y súbelos:
     python -m motor.embudo_textos --cuenta {nombre} --vercel <ruta-de-la-web>; luego despliega la web.
  5. El correo: CORREO_SMTP_* y CORREO_IMAP_HOST en el env (y CORREO_A si va a otra dirección).
  6. Crea el personaje (o los dos) fuera del repo, con personajes/crear-personaje.md. Valídalo con
     python personajes/validar.py <carpeta> y pon personajes.dir y personajes.lista en el yaml.
  7. Prueba de portadas: python miniaturas/prueba.py --cuenta {nombre}. Elige el estilo y ponlo en portada.estilo.
  8. Preflight: python -m motor.preflight --cuenta {nombre} (tiene que salir OK).
  9. Primera tanda SUPERVISADA, a mano y mirando cada vídeo:
       python -m motor.rutina --cuenta {nombre} --semana --dry-run
       python -m motor.rutina --cuenta {nombre} --videos --n 2
  10. Cuando la tanda salga bien, instala la programación: {instalar_texto()}.""")


if __name__ == '__main__':
    main()
