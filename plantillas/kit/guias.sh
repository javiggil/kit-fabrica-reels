#!/bin/sh
# Envoltorio fino: la lógica está en guias.py (multiplataforma). Se queda por compatibilidad.
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/guias.py" "$@"
