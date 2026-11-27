# Desplegar el embudo de una cuenta nueva

La app de `embudo/app/` es una web Next 15 entera: la guía de cada magnet (`/guia/<codigo>`), la privacidad, el webhook de Zernio, las rutas de la fábrica (`/api/recursos`, `/api/publicaciones`, `/api/leads/recuento`) y el vigilante (cron cada 10 min). Cada cuenta tiene **su propio proyecto de Vercel y su propia base Neon**. El código es el mismo para todas; lo que cambia va en las variables.

Si la cuenta ya tiene una web Next, no hace falta esta app: `python embudo/instalar_en.py <ruta-de-su-web>` mete el embudo dentro (ver la cabecera del script).

## Antes

- `cuentas/<cuenta>/cuenta.yaml` con `zernio.account_id`, `zernio.profile_id`, `marca`, `aviso_legal` y `embudo.firma`.
- `~/.config/fabrica/<cuenta>.env` (permisos 600) con `ZERNIO_API_KEY`, `ZERNIO_WEBHOOK_SECRET`, `RECURSOS_SECRET` y `FABRICA_SECRET`. Los dos últimos son los mismos que usará la fábrica para llamar a la web.
- Vercel CLI con sesión iniciada (`vercel whoami`) en un equipo **Pro**: Hobby solo deja crons diarios y el despliegue falla con el de cada 10 min. En Hobby, quita el cron de `vercel.json` y llama a `/api/embudo/vigilar` desde fuera, con el Bearer `CRON_SECRET`.

## Pasos

Todo se hace desde `embudo/app`. En los comandos, `<cuenta>` es el `nombre` de `cuenta.yaml`.

```bash
cd <ruta-del-repo>/embudo/app
npm install
npm run probar:bot && npm run build          # en local: las reglas del bot y que compila

# 1. El proyecto de Vercel. Cada cuenta tiene el suyo; link reescribe .vercel/, así que hay que hacerlo antes de cada despliegue
vercel project add <cuenta>-embudo
vercel link --yes --project <cuenta>-embudo

# 2. Neon desde el marketplace. Conectada al proyecto, pone ella DATABASE_URL y DATABASE_URL_UNPOOLED
vercel integration add neon
#    (o en el panel: Storage → Create Database → Neon → Connect al proyecto <cuenta>-embudo)
vercel env ls                                # tienen que salir DATABASE_URL y DATABASE_URL_UNPOOLED
```

### 3. Las variables

Los secretos salen del env de la cuenta. No se escriben en ningún sitio más: van por la tubería a Vercel. El bloque está en bash por el `${!v}`.

```bash
bash <<'EOF'
set -euo pipefail
set -a; . ~/.config/fabrica/<cuenta>.env; set +a
for v in ZERNIO_API_KEY ZERNIO_WEBHOOK_SECRET RECURSOS_SECRET FABRICA_SECRET; do
  printf %s "${!v}" | vercel env add "$v" production
done
openssl rand -hex 32 | tr -d '\n' | vercel env add CRON_SECRET production   # solo lo usan Vercel y el vigilante
EOF

# Lo que no es secreto sale de cuenta.yaml (vercel env add <NOMBRE> production pide el valor)
vercel env add ZERNIO_ACCOUNT_ID production        # zernio.account_id
vercel env add EMBUDO_MARCA production             # marca
vercel env add EMBUDO_FIRMA production             # embudo.firma
vercel env add EMBUDO_AVISO_LEGAL production       # aviso_legal
vercel env add EMBUDO_PRIVACIDAD_RESPONSABLE production   # quién trata los datos (lo pone la persona de la cuenta)
vercel env add EMBUDO_PRIVACIDAD_CONTACTO production      # dónde escribir para la baja y los derechos
```

Son opcionales (la lista completa está en `.env.ejemplo`):
- `EMBUDO_BASE`: si no se pone, la web usa la URL de producción de Vercel.
- `EMBUDO_NOMBRE_WEB`, `EMBUDO_ICONO` (en `public/`), `EMBUDO_COLOR_*`, `EMBUDO_TEXTOS` y `EMBUDO_TAREA`.
- `EMBUDO_RUTA_GUIA` y `EMBUDO_RUTA_PRIVACIDAD`: solo si se cambian las rutas, y la guía también con `--ruta-guia` al instalar.

### 4. La base y el despliegue

```bash
vercel env pull .env.local                   # baja DATABASE_URL (y lo demás) a un .env.local que no entra en git
node --env-file=.env.local scripts/migrate.mjs --dry-run
node --env-file=.env.local scripts/migrate.mjs           # crea las tablas; es idempotente
vercel deploy --prod
```

Apunta la URL de producción en `cuenta.yaml` como `embudo.web_base`.

### 5. El webhook de Zernio

Se da de alta una vez por cuenta. Con `profileIds`, a esta web solo le llegan los eventos del perfil de la cuenta, aunque el equipo de Zernio tenga más. La web, además, ignora lo que no sea de `ZERNIO_ACCOUNT_ID`.

```bash
bash <<'EOF'
set -euo pipefail
set -a; . ~/.config/fabrica/<cuenta>.env; set +a
WEB=https://<cuenta>-embudo.vercel.app            # embudo.web_base
PERFIL=<zernio.profile_id de cuenta.yaml>
curl -sS -X POST https://zernio.com/api/v1/webhooks/settings \
  -H "Authorization: Bearer $ZERNIO_API_KEY" -H "Content-Type: application/json" \
  -d "{\"name\":\"<cuenta>-embudo\",\"url\":\"$WEB/api/zernio/webhook\",
       \"events\":[\"comment.received\",\"message.received\",\"post.published\",\"post.failed\",\"post.partial\"],
       \"secret\":\"$ZERNIO_WEBHOOK_SECRET\",\"profileIds\":[\"$PERFIL\"]}"
EOF
```

## Comprobar

```bash
WEB=https://<cuenta>-embudo.vercel.app
curl -sI $WEB/guia/000000000000 | grep -iE '^HTTP|x-robots'     # 404 y X-Robots-Tag: noindex, nofollow
curl -s  $WEB/api/embudo/vigilar                                   # {"error":"No autorizado"}: el cron sí lleva el Bearer
curl -s  -o /dev/null -w '%{http_code}\n' $WEB/privacidad          # 200, sin [RESPONSABLE] ni [CONTACTO]
```

- Haz un evento de prueba desde el panel de webhooks de Zernio (o con `POST /v1/webhooks/test`): deja una fila en `zernio_eventos` y nada más.
- Después, un comentario de verdad con la palabra de un magnet activo, desde una cuenta de prueba.

## Mantenerla al día

`app/lib/embudo/` (salvo `conexion.ts`, que es de la app) y las rutas de `app/app/` (`api/`, `guia/`, `privacidad/`) son una copia de `embudo/modulo/`: no se editan a mano y **no están en git** (`.gitignore` de la raíz). En un clon nuevo los pone `npm run sincronizar`, y también solos `npm run dev`, `build`, `tipos` y `probar:bot` (sus `pre*` llaman a `../instalar_en.py .`; si el módulo cambió y la copia es distinta, paran y enseñan el diff). `vercel deploy` sube la carpeta con las copias (el `.gitignore` de la raíz no cuenta para Vercel), y allí el `prebuild` se salta porque no hay `../instalar_en.py`. Si algún día se despliega desde GitHub (no desde la CLI), esas copias tienen que salir del `.gitignore`. Cuando cambia el módulo:
- `npm run sincronizar` lo vuelve a copiar; enseña el diff y no pisa nada sin `--forzar`;
- luego `npm run tipos && npm run probar:bot && npm run build`;
- y `vercel link --yes --project <cuenta>-embudo && vercel deploy --prod` en cada cuenta.

Si cambió `modulo/esquema.sql`, vuelve a pasar `scripts/migrate.mjs` antes de desplegar.
