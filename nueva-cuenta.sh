#!/usr/bin/env bash
# NUEVA CUENTA de la fábrica de Reels (ESPEC.md). No llama a ninguna API, no instala nada y no imprime ningún secreto.
#
#   ./nueva-cuenta.sh <nombre> [--dry-run]
#       1. copia cuentas/ejemplo/ a cuentas/<nombre>/ (nombre y rutas.datos ya puestos; lo demás, a rellenar);
#       2. crea ~/.config/fabrica/<nombre>.env con SOLO los nombres de las variables (permisos 600), si no existe;
#       3. genera los plist de launchd (motor/plist.py) en <rutas.datos>/launchd/, SIN instalarlos;
#       4. comprueba que el repo sigue limpio (python3 -m motor.preflight --repo) e imprime los pasos que faltan.
#
# <nombre>: [a-z0-9-], como la carpeta de cuentas/. Con --dry-run solo dice lo que haría.
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")" && pwd)"
PY=/Library/Frameworks/Python.framework/Versions/3.11/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"
DIR_ENV="$HOME/.config/fabrica"
# las variables del env (ESPEC.md): solo los nombres, nunca un valor
VARIABLES="ZERNIO_API_KEY ZERNIO_WEBHOOK_SECRET RECURSOS_SECRET FABRICA_SECRET CORREO_A CORREO_PUENTE CORREO_SMTP_HOST CORREO_SMTP_PORT CORREO_SMTP_USER CORREO_SMTP_PASS CORREO_IMAP_HOST"

SECO=0
NOMBRE=""
for a in "$@"; do
  case "$a" in
    --dry-run) SECO=1 ;;
    -h|--help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "Opción desconocida: $a" >&2; exit 2 ;;
    *) [ -z "$NOMBRE" ] && NOMBRE="$a" || { echo "Sobra: $a" >&2; exit 2; } ;;
  esac
done
[ -n "$NOMBRE" ] || { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[[ "$NOMBRE" =~ ^[a-z0-9-]+$ ]] || { echo "El nombre solo lleva a-z, 0-9 y guiones: $NOMBRE" >&2; exit 2; }
[ "$NOMBRE" != ejemplo ] || { echo "«ejemplo» es la plantilla de cuentas: elige otro nombre" >&2; exit 2; }

hacer() {   # hacer <descripción> <orden…>: con --dry-run solo la cuenta
  local d="$1"; shift
  if [ "$SECO" = 1 ]; then echo "  [dry-run] $d"; else echo "  $d"; "$@"; fi
}

# rutas de la cuenta (sin env: aquí no hace falta ningún secreto)
ruta_de() {
  (cd "$RAIZ" && "$PY" -c 'import sys
from motor import cuenta
c = cuenta.cargar(sys.argv[1], con_env=False)
print(c.ruta(sys.argv[2]) if c.tiene_ruta(sys.argv[2]) else "")' "$NOMBRE" "$1")
}

plists() {
  local datos
  datos="$(ruta_de datos)"
  [ -n "$datos" ] || { echo "  (sin rutas.datos: no genero los plist)"; return; }
  case "$datos" in
    /Volumes/*)
      local vol; vol="$(echo "$datos" | cut -d/ -f1-3)"
      if [ ! -d "$vol" ]; then echo "  (el disco $vol no está montado: los plist, otro día con python3 -m motor.plist)"; return; fi ;;
  esac
  hacer "plist de launchd → $datos/launchd/ (sin instalar)" \
    bash -c 'cd "$1" && "$2" -m motor.plist --cuenta "$3" --salida "$4/launchd" >/dev/null' _ "$RAIZ" "$PY" "$NOMBRE" "$datos"
}

repo_limpio() {
  echo "Repo:"
  if [ "$SECO" = 1 ]; then echo "  [dry-run] python3 -m motor.preflight --cuenta $NOMBRE --repo"; return; fi
  if (cd "$RAIZ" && "$PY" -m motor.preflight --cuenta "$NOMBRE" --repo | sed 's/^/  /'); then :; else
    echo "  OJO: el repo tiene algo que no puede entrar (arriba). Arréglalo antes de hacer commit." >&2
  fi
}

# ─────────────────────────────────────────────────────────────────────────────────────── cuenta nueva
DEST="$RAIZ/cuentas/$NOMBRE"
[ ! -e "$DEST" ] || { echo "Ya existe cuentas/$NOMBRE/: no la piso (bórrala tú si quieres empezar de cero)" >&2; exit 1; }
echo "Cuenta nueva: $NOMBRE$([ "$SECO" = 1 ] && echo ' (dry-run)')"
echo "Configuración:"
hacer "cuentas/ejemplo/ → cuentas/$NOMBRE/ (nombre, marca provisional y rutas.datos = ~/fabrica-datos/$NOMBRE)" \
  bash -c 'mkdir -p "$1" && sed -e "s/^nombre: ejemplo /nombre: $2 /" -e "s#~/fabrica-datos/ejemplo#~/fabrica-datos/$2#" \
    -e "s/^marca: \"Cuenta de ejemplo\"/marca: \"$2\"/" -e "s/^instagram: cuentadeejemplo/instagram: $2/" \
    "$3/cuentas/ejemplo/cuenta.yaml" > "$1/cuenta.yaml"' _ "$DEST" "$NOMBRE" "$RAIZ"
echo "Env:"
if [ -f "$DIR_ENV/$NOMBRE.env" ]; then
  echo "  ya está $DIR_ENV/$NOMBRE.env: no lo toco"
else
  hacer "carpeta $DIR_ENV (700)" bash -c 'mkdir -p "$1" && chmod 700 "$1"' _ "$DIR_ENV"
  hacer "$DIR_ENV/$NOMBRE.env con los nombres de las variables, sin valores (600)" bash -c '
    umask 077
    { echo "# Secretos de la cuenta $2 de fabrica-reels (ESPEC.md). Nunca en el repo. Permisos 600."
      echo "# El correo: CORREO_SMTP_HOST/USER/PASS (y PORT si no es 465) y CORREO_IMAP_HOST para leer las respuestas; o CORREO_PUENTE (ruta a un enviar.py compatible)."
      for v in $3; do echo "$v="; done; } > "$1" && chmod 600 "$1"' _ "$DIR_ENV/$NOMBRE.env" "$NOMBRE" "$VARIABLES"
fi
echo "Launchd:"
if [ "$SECO" = 1 ]; then
  echo "  [dry-run] plist de launchd → ~/fabrica-datos/$NOMBRE/launchd/ (sin instalar)"
else
  plists
fi
repo_limpio
cat <<EOF

Pasos para dejar la cuenta $NOMBRE lista (en este orden; la skill .claude/skills/fabrica los guía):
  1. Rellena cuentas/$NOMBRE/cuenta.yaml: marca, instagram, nicho, público, aviso legal, prohibidas, dinámica,
     estilo, publicación y rutas. Valídalo: python3 -m motor.cuenta --cuenta $NOMBRE
  2. Zernio: conecta la cuenta de Instagram, que tiene que ser PROFESIONAL y con acceso a los mensajes (lo pide el bot
     de DMs). Pon zernio.account_id y zernio.profile_id en el yaml y la clave en $DIR_ENV/$NOMBRE.env.
  3. El embudo, una de dos:
       - app propia: Vercel + Neon, con embudo/DESPLEGAR.md;
       - o meterlo en una web Next que ya tengas: embudo/instalar-en.sh <ruta-de-la-web>.
     Pon embudo.web_base en el yaml y RECURSOS_SECRET y FABRICA_SECRET en el env (los mismos que en Vercel).
  4. El webhook de Zernio → <web_base>/api/zernio/webhook, con ZERNIO_WEBHOOK_SECRET (embudo/DESPLEGAR.md).
     La voz del bot: todo lo que dice (DMs y respuestas públicas) lo dice el personaje que lleva la cuenta, con su
     carácter. Escribe sus textos en embudo.textos (y los votos en embudo.votos) y súbelos:
     python3 -m motor.embudo_textos --cuenta $NOMBRE --vercel <ruta-de-la-web>; luego despliega la web.
  5. El correo: CORREO_SMTP_* y CORREO_IMAP_HOST en el env (y CORREO_A si va a otra dirección).
  6. Crea el personaje (o los dos) fuera del repo, con personajes/crear-personaje.md. Valídalo con
     python3 personajes/validar.py <carpeta> y pon personajes.dir y personajes.lista en el yaml.
  7. Prueba de portadas: python3 miniaturas/prueba.py --cuenta $NOMBRE. Elige el estilo y ponlo en portada.estilo.
  8. Preflight: python3 -m motor.preflight --cuenta $NOMBRE (tiene que salir OK).
  9. Primera tanda SUPERVISADA, a mano y mirando cada vídeo:
       python3 -m motor.rutina --cuenta $NOMBRE --semana --dry-run
       python3 -m motor.rutina --cuenta $NOMBRE --videos --n 2
  10. Cuando la tanda salga bien, instala los plist de <rutas.datos>/launchd/ (cp a ~/Library/LaunchAgents/ y
      launchctl bootstrap gui/\$(id -u) <plist>).
EOF
