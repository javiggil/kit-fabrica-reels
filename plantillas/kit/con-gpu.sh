#!/bin/bash
# Ejecuta un comando con la GPU en exclusiva (las voces F5/Chatterbox no pueden ir a la vez). Uso: con-gpu.sh <comando...>
#
# Cola con turno (3-nov-2026). Antes el turno era «el primero que lo pille» y, con seis vídeos a la vez, la voz
# entera del 003 esperó más de tres horas mientras los demás se colaban a repetir frases. Ahora:
#   1. Cada espera saca un número en la cola ($FABRICA_GPU_COLA) y entra cuando es el primero de la fila.
#   2. Los RETOQUES (el comando lleva --solo) van delante de las voces enteras: son unos minutos y desbloquean un
#      vídeo que ya está casi listo. Entre los de la misma clase, por orden de llegada.
#   3. Números de procesos que ya no existen se tiran solos; el candado huérfano (más de 2 h) también.
# GPU_PRIORIDAD=0 (delante) o 1 (normal) fuerza la clase a mano.
# FÁBRICA: la cola es UNA por Mac (la GPU es una), la compartan las cuentas que la compartan (por defecto
# /tmp/fabrica-gpu.lock), para que no se pisen las voces.
L=${FABRICA_GPU_LOCK:-/tmp/fabrica-gpu.lock}
C=${FABRICA_GPU_COLA:-/tmp/fabrica-gpu.cola}
mkdir -p "$C"
clase=1; case " $* " in *" --solo "*) clase=0 ;; esac
clase=${GPU_PRIORIDAD:-$clase}
T="$C/$clase-$(date +%s)-$$"
touch "$T"
trap 'rm -f "$T"' EXIT
while true; do
  for t in "$C"/*; do [ -e "$t" ] || continue; kill -0 "${t##*-}" 2>/dev/null || rm -f "$t"; done
  if [ -d "$L" ] && [ $(( $(date +%s) - $(stat -f %m "$L") )) -gt 7200 ]; then rmdir "$L"; fi
  primero=$(ls "$C" | sort -t- -k1,1n -k2,2n | head -1)
  if [ "$C/$primero" = "$T" ] && mkdir "$L" 2>/dev/null; then break; fi
  sleep 5
done
rm -f "$T"
trap 'rmdir "$L" 2>/dev/null' EXIT
"$@"
