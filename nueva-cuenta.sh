#!/bin/sh
# Envoltorio fino: la lógica está en nueva_cuenta.py (multiplataforma). Uso: ./nueva-cuenta.sh <nombre> [--dry-run]
exec "${FABRICA_PYTHON:-python3}" "$(dirname "$0")/nueva_cuenta.py" "$@"
