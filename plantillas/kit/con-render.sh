#!/bin/bash
# Ejecuta un render con uno de N huecos (por defecto 2 renders a la vez). Uso: con-render.sh <comando...>
N=${RENDER_HUECOS:-2}
while true; do
  for i in $(seq 1 $N); do
    L=${FABRICA_RENDER_LOCK:-/tmp/fabrica-render}-$i.lock
    if [ -d "$L" ] && [ $(( $(date +%s) - $(stat -f %m "$L") )) -gt 5400 ]; then rmdir "$L"; fi
    if mkdir "$L" 2>/dev/null; then trap 'rmdir "'$L'" 2>/dev/null' EXIT; "$@"; exit $?; fi
  done
  sleep 20
done
