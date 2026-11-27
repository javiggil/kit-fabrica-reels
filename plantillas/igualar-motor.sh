#!/bin/sh
# solo/motor y dupla/motor son el MISMO motor (la plantilla solo lo usa con un personaje y config.base.json propio).
# Se cambia en dupla/motor y se copia a solo/motor con esto. --dry-run enseña qué cambiaría.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
if [ "$1" = "--dry-run" ]; then
  rsync -a --delete --dry-run --itemize-changes --exclude __pycache__ "$AQUI/dupla/motor/" "$AQUI/solo/motor/"
else
  rsync -a --delete --exclude __pycache__ "$AQUI/dupla/motor/" "$AQUI/solo/motor/"
  echo "solo/motor = dupla/motor"
fi
