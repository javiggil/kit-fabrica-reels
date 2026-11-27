#!/bin/sh
# Envoltorio fino: la lógica está en con_render.py (multiplataforma). Se queda por compatibilidad.
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/con_render.py" "$@"
