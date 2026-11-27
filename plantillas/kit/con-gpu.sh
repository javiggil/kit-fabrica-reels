#!/bin/sh
# Envoltorio fino: la lógica está en cola_gpu.py (multiplataforma). Se queda por compatibilidad.
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/cola_gpu.py" "$@"
