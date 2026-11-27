#!/bin/sh
# Envoltorio fino: la lógica está en igualar_motor.py (multiplataforma).
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/igualar_motor.py" "$@"
