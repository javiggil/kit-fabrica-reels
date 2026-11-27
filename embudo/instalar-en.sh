#!/bin/sh
# Envoltorio fino: la lógica está en instalar_en.py (multiplataforma). Uso: embudo/instalar-en.sh <ruta-app-next> [...]
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/instalar_en.py" "$@"
