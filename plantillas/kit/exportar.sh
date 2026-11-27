#!/bin/sh
# Envoltorio fino: la lógica está en exportar.py (multiplataforma). Se queda por compatibilidad.
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/exportar.py" "$@"
