#!/usr/bin/env bash
# Mete el embudo (fabrica-reels/embudo/modulo) en una app Next existente con App Router:
#   - el módulo en <app>/lib/embudo/ (o <app>/src/lib/embudo/ si la app usa src/), y su enchufe conexion.ts si no está;
#   - las rutas: /api/zernio/webhook, /api/recursos, /api/publicaciones, /api/leads/recuento, /api/embudo/vigilar,
#     <ruta-guia>/[codigo] y /privacidad;
#   - el SQL del embudo al final de db/schema.sql, entre «embudo:inicio» y «embudo:fin»;
#   - la cabecera noindex de la guía en next.config;
#   - el cron del vigilante (cada 10 min) en vercel.json.
# Es idempotente: lo que ya está igual no se toca. Lo que está y es distinto NO se pisa: enseña el diff y termina con
# código 1; con --forzar, se pisa. conexion.ts es de la app: se crea una vez y no se vuelve a tocar nunca.
# No instala paquetes, no migra y no despliega: al final dice lo que falta.
#
# Uso: embudo/instalar-en.sh <ruta-app-next> [--forzar] [--dry-run] [--ruta-guia /guia] [--sin-privacidad]
#   --ruta-guia      dónde vive la guía (por defecto $EMBUDO_RUTA_GUIA o /guia). EMBUDO_RUTA_GUIA en Vercel tiene que
#                    ser la misma.
#   --sin-privacidad no pone /privacidad (la cuenta tiene la suya: EMBUDO_RUTA_PRIVACIDAD apunta a ella)
#   --dry-run        dice lo que haría, sin escribir nada
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
MODULO="$AQUI/modulo"
CRON_RUTA="/api/embudo/vigilar"
CRON_HORARIO="*/10 * * * *"

APP=""
FORZAR=0
SECO=0
RUTA_GUIA="${EMBUDO_RUTA_GUIA:-/guia}"
PRIVACIDAD=1

uso() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --forzar) FORZAR=1 ;;
    --dry-run) SECO=1 ;;
    --ruta-guia) shift; RUTA_GUIA="${1:-}" ;;
    --ruta-guia=*) RUTA_GUIA="${1#*=}" ;;
    --sin-privacidad) PRIVACIDAD=0 ;;
    -h|--help) uso 0 ;;
    -*) echo "Opción desconocida: $1" >&2; uso 2 ;;
    *) [ -z "$APP" ] && APP="$1" || { echo "Sobra: $1" >&2; uso 2; } ;;
  esac
  shift
done

[ -n "$APP" ] || uso 2
[ -d "$APP" ] || { echo "No existe la carpeta $APP" >&2; exit 2; }
APP="$(cd "$APP" && pwd)"
[ -f "$APP/package.json" ] || { echo "$APP no tiene package.json: no parece una app Next" >&2; exit 2; }
grep -q '"next"' "$APP/package.json" || { echo "$APP no depende de next" >&2; exit 2; }
command -v node >/dev/null || { echo "Hace falta node" >&2; exit 2; }

# La ruta de la guía: /algo o /algo/más, sin barra al final y sin corchetes (el [codigo] lo pone esto)
RUTA_GUIA="/$(printf '%s' "$RUTA_GUIA" | sed -E 's#^/+##; s#/+$##')"
printf '%s' "$RUTA_GUIA" | grep -Eq '^(/[a-z0-9_-]+)+$' || { echo "--ruta-guia no válida: $RUTA_GUIA (p. ej. /guia)" >&2; exit 2; }
case "$RUTA_GUIA" in /api|/api/*) echo "--ruta-guia no puede ir bajo /api" >&2; exit 2 ;; esac

# app/ o src/app/
if [ -d "$APP/app" ]; then RAIZ="$APP"
elif [ -d "$APP/src/app" ]; then RAIZ="$APP/src"
else echo "$APP no tiene app/ ni src/app/ (hace falta el App Router)" >&2; exit 2
fi
LIB="$RAIZ/lib/embudo"
RUTAS="$RAIZ/app"

TMP="$(mktemp -d "${TMPDIR:-/tmp}/embudo.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

NUEVOS=0; IGUALES=0; DISTINTOS=0; PISADOS=0; PENDIENTES=""
pendiente() { PENDIENTES="$PENDIENTES
  - $1"; }
rel() { node -e 'const p=require("path");let r=p.relative(process.argv[1],process.argv[2]);if(!r.startsWith("."))r="./"+r;console.log(r)' "$1" "$2"; }
corto() { printf '%s' "${1#"$APP"/}"; }

# poner <origen> <destino>: copia si no está; si está igual, nada; si es distinto, el diff (y lo pisa con --forzar)
poner() {
  local origen="$1" destino="$2"
  if [ ! -e "$destino" ]; then
    echo "  + $(corto "$destino")"
    [ "$SECO" = 1 ] || { mkdir -p "$(dirname "$destino")"; cp "$origen" "$destino"; }
    NUEVOS=$((NUEVOS + 1))
  elif cmp -s "$origen" "$destino"; then
    IGUALES=$((IGUALES + 1))
  else
    echo "  ≠ $(corto "$destino") es distinto del módulo:"
    diff -u --label "$(corto "$destino") (en la app)" --label "módulo" "$destino" "$origen" | sed 's/^/      /' || true
    if [ "$FORZAR" = 1 ]; then
      echo "    → pisado (--forzar)"
      [ "$SECO" = 1 ] || cp "$origen" "$destino"
      PISADOS=$((PISADOS + 1))
    else
      echo "    → no se toca (con --forzar se pisa)"
      DISTINTOS=$((DISTINTOS + 1))
    fi
  fi
}

echo "Embudo → $APP"
[ "$SECO" = 1 ] && echo "(--dry-run: no se escribe nada)"

# ── 1. El módulo ─────────────────────────────────────────────────────────────────────────────────────
echo "Módulo en $(corto "$LIB")/"
for f in "$MODULO"/*.ts "$MODULO"/*.tsx "$MODULO"/*.css; do
  base="$(basename "$f")"
  [ "$base" = "conexion.ts" ] && continue
  poner "$f" "$LIB/$base"
done
for f in "$MODULO"/pruebas/*; do poner "$f" "$LIB/pruebas/$(basename "$f")"; done
# Lo que sobra en lib/embudo (de una versión vieja del módulo): solo se avisa
if [ -d "$LIB" ]; then
  for f in "$LIB"/*; do
    [ -e "$f" ] || continue
    base="$(basename "$f")"
    case "$base" in conexion.ts|pruebas) continue ;; esac
    [ -e "$MODULO/$base" ] || { echo "  ? $(corto "$f") ya no está en el módulo (bórralo si no es tuyo)"; pendiente "revisar $(corto "$f"), que ya no está en el módulo"; }
  done
fi

# El enchufe: si la app ya tiene lib/db.ts con sql y registrar, se usan los suyos; si no, Neon con DATABASE_URL
if [ -e "$LIB/conexion.ts" ]; then
  echo "  = $(corto "$LIB/conexion.ts") es de la app: no se toca"
else
  DB="$RAIZ/lib/db.ts"
  if [ -f "$DB" ] && grep -Eq 'export (async )?(function|const) sql[ (<:=]' "$DB" && grep -Eq 'export (async )?(function|const) registrar[ (<:=]' "$DB"; then
    echo "  (la app tiene lib/db.ts con sql y registrar: el enchufe usa los suyos)"
    poner "$MODULO/plantillas/conexion-db-propia.ts" "$LIB/conexion.ts"
  else
    poner "$MODULO/conexion.ts" "$LIB/conexion.ts"
    grep -q '"@neondatabase/serverless"' "$APP/package.json" || pendiente "npm install @neondatabase/serverless (lo usa lib/embudo/conexion.ts)"
  fi
fi

# ── 2. Las rutas ─────────────────────────────────────────────────────────────────────────────────────
echo "Rutas en $(corto "$RUTAS")/"
# ruta <plantilla> <destino>: la plantilla con __EMBUDO__ cambiado por el camino relativo a lib/embudo
ruta() {
  local plantilla="$MODULO/plantillas/$1" destino="$2" camino
  camino="$(rel "$(dirname "$destino")" "$LIB")"
  mkdir -p "$TMP/r"
  local hecho="$TMP/r/$(echo "$1" | tr '/' '_')"
  sed "s#__EMBUDO__#$camino#g" "$plantilla" > "$hecho"
  poner "$hecho" "$destino"
}
ruta api/zernio/webhook/route.ts   "$RUTAS/api/zernio/webhook/route.ts"
ruta api/recursos/route.ts         "$RUTAS/api/recursos/route.ts"
ruta api/publicaciones/route.ts    "$RUTAS/api/publicaciones/route.ts"
ruta api/leads/recuento/route.ts   "$RUTAS/api/leads/recuento/route.ts"
ruta api/embudo/vigilar/route.ts   "$RUTAS/api/embudo/vigilar/route.ts"
ruta guia/page.tsx                 "$RUTAS$RUTA_GUIA/[codigo]/page.tsx"
[ "$PRIVACIDAD" = 1 ] && ruta privacidad/page.tsx "$RUTAS/privacidad/page.tsx"

# ── 3. El SQL ────────────────────────────────────────────────────────────────────────────────────────
ESQUEMA="$APP/db/schema.sql"
echo "SQL en $(corto "$ESQUEMA")"
if [ ! -f "$ESQUEMA" ]; then
  poner "$MODULO/esquema.sql" "$ESQUEMA"
  pendiente "la app no tenía db/schema.sql: se ha creado solo con el embudo; aplícalo con tu migrador (o el scripts/migrate.mjs de embudo/app)"
elif ! grep -q '^-- ── embudo:inicio' "$ESQUEMA"; then
  if grep -Eq 'CREATE TABLE IF NOT EXISTS (recursos|leads|ig_comentarios) ' "$ESQUEMA"; then
    echo "  ! el esquema ya crea tablas del embudo sin las marcas (¿un embudo anterior?): se añade el bloque igual;"
    echo "    son CREATE … IF NOT EXISTS, así que no rompe, pero quita el trozo viejo para no tenerlo dos veces"
    pendiente "quitar del db/schema.sql el trozo viejo del embudo (fuera de embudo:inicio/fin)"
  fi
  echo "  + bloque embudo:inicio…embudo:fin al final"
  [ "$SECO" = 1 ] || { printf '\n' >> "$ESQUEMA"; cat "$MODULO/esquema.sql" >> "$ESQUEMA"; }
  NUEVOS=$((NUEVOS + 1))
  pendiente "aplicar el esquema a la base (npm run db:migrate o el migrador de la app)"
else
  # El bloque que hay, entre las marcas (ambas incluidas), contra el del módulo
  awk '/^-- ── embudo:inicio/{d=1} d{print} /^-- ── embudo:fin/{d=0}' "$ESQUEMA" > "$TMP/bloque.sql"
  if cmp -s "$TMP/bloque.sql" "$MODULO/esquema.sql"; then
    IGUALES=$((IGUALES + 1))
  else
    echo "  ≠ el bloque del embudo en $(corto "$ESQUEMA") es distinto del módulo:"
    diff -u --label "schema.sql (en la app)" --label "módulo" "$TMP/bloque.sql" "$MODULO/esquema.sql" | sed 's/^/      /' || true
    if [ "$FORZAR" = 1 ]; then
      echo "    → cambiado (--forzar)"
      if [ "$SECO" != 1 ]; then
        awk -v nuevo="$MODULO/esquema.sql" '
          /^-- ── embudo:inicio/ { while ((getline l < nuevo) > 0) print l; d=1; next }
          d && /^-- ── embudo:fin/ { d=0; next }
          !d { print }' "$ESQUEMA" > "$TMP/esquema.sql" && cat "$TMP/esquema.sql" > "$ESQUEMA"
      fi
      PISADOS=$((PISADOS + 1))
      pendiente "aplicar el esquema a la base (npm run db:migrate o el migrador de la app)"
    else
      echo "    → no se toca (con --forzar se cambia)"
      DISTINTOS=$((DISTINTOS + 1))
    fi
  fi
fi

# ── 4. La cabecera noindex ───────────────────────────────────────────────────────────────────────────
CONF=""
for c in next.config.mjs next.config.js next.config.ts; do [ -f "$APP/$c" ] && { CONF="$APP/$c"; break; }; done
TROZO="$TMP/noindex.txt"
cat > "$TROZO" <<EOF
  // embudo:noindex · las guías de los magnets no se indexan: además de la metadata, la cabecera (la ve un \`curl -I\`)
  async headers() {
    return [{ source: '$RUTA_GUIA/:codigo*', headers: [{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }] }]
  },
EOF
if [ -z "$CONF" ]; then
  CONF="$APP/next.config.mjs"
  echo "Cabecera noindex: + next.config.mjs"
  if [ "$SECO" != 1 ]; then
    { echo "/** @type {import('next').NextConfig} */"; echo "export default {"; cat "$TROZO"; echo "}"; } > "$CONF"
  fi
  NUEVOS=$((NUEVOS + 1))
elif grep -q 'embudo:noindex' "$CONF"; then
  if grep -q "source: '$RUTA_GUIA/:codigo\*'" "$CONF"; then IGUALES=$((IGUALES + 1))
  else
    echo "Cabecera noindex: ! $(corto "$CONF") la tiene para otra ruta que $RUTA_GUIA; cámbiala a mano:"
    sed 's/^/      /' "$TROZO"
    DISTINTOS=$((DISTINTOS + 1))
  fi
elif grep -Eq 'headers[[:space:]]*\(' "$CONF"; then
  echo "Cabecera noindex: ! $(corto "$CONF") ya tiene su headers(): añade a mano esta entrada a lo que devuelve:"
  echo "      { source: '$RUTA_GUIA/:codigo*', headers: [{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }] }  // embudo:noindex"
  pendiente "la cabecera noindex de $RUTA_GUIA en $(corto "$CONF") (ya tenía headers())"
else
  # Justo después de la apertura del objeto de configuración
  if grep -Eq '^(export default \{|const nextConfig[^=]*= \{|module\.exports = \{)[[:space:]]*$' "$CONF"; then
    echo "Cabecera noindex: + en $(corto "$CONF")"
    if [ "$SECO" != 1 ]; then
      awk -v trozo="$TROZO" '
        !hecho && /^(export default \{|const nextConfig[^=]*= \{|module\.exports = \{)[[:space:]]*$/ {
          print; while ((getline l < trozo) > 0) print l; hecho=1; next }
        { print }' "$CONF" > "$TMP/conf" && cat "$TMP/conf" > "$CONF"
    fi
    NUEVOS=$((NUEVOS + 1))
  else
    echo "Cabecera noindex: ! no sé dónde meterla en $(corto "$CONF"); añade esto a la configuración:"
    sed 's/^/      /' "$TROZO"
    pendiente "la cabecera noindex de $RUTA_GUIA en $(corto "$CONF")"
  fi
fi

# ── 5. El cron del vigilante ─────────────────────────────────────────────────────────────────────────
# Con node: se añade la entrada al final de "crons" sin reformatear el resto del archivo
VERCEL="$APP/vercel.json"
RES="$(SECO="$SECO" node - "$VERCEL" "$CRON_RUTA" "$CRON_HORARIO" <<'NODE'
const fs = require('fs')
const [archivo, ruta, horario] = process.argv.slice(2)
const entrada = { path: ruta, schedule: horario }
if (!fs.existsSync(archivo)) {
  if (process.env.SECO !== '1') fs.writeFileSync(archivo, JSON.stringify({ crons: [entrada] }, null, 2) + '\n')
  console.log('nuevo'); process.exit(0)
}
const texto = fs.readFileSync(archivo, 'utf8')
let datos
try { datos = JSON.parse(texto) } catch { console.log('roto'); process.exit(0) }
const crons = Array.isArray(datos.crons) ? datos.crons : null
const ya = crons && crons.find((c) => c && c.path === ruta)
if (ya) { console.log(ya.schedule === horario ? 'igual' : `otro:${ya.schedule}`); process.exit(0) }
let nuevo
if (crons && crons.length) {
  // El ] que cierra "crons": se busca saltando las cadenas
  const ini = texto.search(/"crons"\s*:\s*\[/)
  let i = texto.indexOf('[', ini), prof = 0, enCadena = false
  for (; i < texto.length; i++) {
    const ch = texto[i]
    if (enCadena) { if (ch === '\\') i++; else if (ch === '"') enCadena = false; continue }
    if (ch === '"') enCadena = true
    else if (ch === '[' || ch === '{') prof++
    else if (ch === ']' || ch === '}') { prof--; if (prof === 0) break }
  }
  const antes = texto.slice(0, i).replace(/\s*$/, '')
  const sangrias = [...texto.slice(ini, i).matchAll(/\n([ \t]*)\{/g)]
  const sangria = sangrias.length ? sangrias[sangrias.length - 1][1] : '    '
  const cierre = texto.slice(antes.length, i).includes('\n') ? texto.slice(antes.length, i) : '\n  '
  nuevo = `${antes},\n${sangria}${JSON.stringify(entrada).replace(/":/g, '": ').replace(/,"/g, ', "').replace(/^\{/, '{ ').replace(/\}$/, ' }')}${cierre}${texto.slice(i)}`
} else {
  datos.crons = [entrada]
  nuevo = JSON.stringify(datos, null, 2) + '\n'
}
JSON.parse(nuevo) // que siga siendo JSON
if (process.env.SECO !== '1') fs.writeFileSync(archivo, nuevo)
console.log('añadido')
NODE
)"
case "$RES" in
  nuevo) echo "Cron: + vercel.json con $CRON_RUTA cada 10 min"; NUEVOS=$((NUEVOS + 1)) ;;
  añadido) echo "Cron: + $CRON_RUTA cada 10 min en vercel.json"; NUEVOS=$((NUEVOS + 1)) ;;
  igual) IGUALES=$((IGUALES + 1)) ;;
  otro:*) echo "Cron: = $CRON_RUTA ya está en vercel.json con otro horario (${RES#otro:}): no se toca" ;;
  roto) echo "Cron: ! vercel.json no es JSON válido; añade a mano {\"path\": \"$CRON_RUTA\", \"schedule\": \"$CRON_HORARIO\"} a crons"
        pendiente "el cron de $CRON_RUTA en vercel.json" ;;
esac

# ── Resumen ──────────────────────────────────────────────────────────────────────────────────────────
echo
echo "Hecho: $NUEVOS nuevos, $IGUALES iguales, $PISADOS pisados, $DISTINTOS distintos sin tocar."
if [ "$RUTA_GUIA" != "/guia" ]; then pendiente "EMBUDO_RUTA_GUIA=$RUTA_GUIA en las variables de Vercel"; fi
[ "$PRIVACIDAD" = 0 ] && pendiente "EMBUDO_RUTA_PRIVACIDAD apuntando a la privacidad de la cuenta"
pendiente "las variables (embudo/app/.env.ejemplo): ZERNIO_*, RECURSOS_SECRET, FABRICA_SECRET, CRON_SECRET y EMBUDO_*"
echo "Falta (esto no lo hace el instalador):$PENDIENTES"
[ "$DISTINTOS" = 0 ] || { echo; echo "Hay $DISTINTOS archivos distintos sin tocar: revisa el diff y repite con --forzar si quieres los del módulo."; exit 1; }
