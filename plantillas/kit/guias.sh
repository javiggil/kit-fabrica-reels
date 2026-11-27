#!/bin/sh
# Capturas de revisión con las zonas de Instagram pintadas en rojo encima.
# Uso: kit/guias.sh <proyecto> 1.2,5,9.8
# Pone la clase «con-guias» en #root solo durante las capturas y la quita al acabar.
set -e
cd "$1"
cp index.html .index.sin-guias.html
trap 'mv .index.sin-guias.html index.html' EXIT
sed -i '' 's/id="root" /id="root" class="con-guias" /' index.html
npx -y hyperframes snapshot --at "$2" | grep -E "contact-sheet|png"
