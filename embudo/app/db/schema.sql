-- El esquema de la app del embudo: solo el bloque del embudo, que pone y mantiene ../instalar-en.sh desde
-- ../modulo/esquema.sql. Se aplica con `DATABASE_URL=... npm run db:migrate` (es idempotente: todo es IF NOT EXISTS).

-- ── embudo:inicio · el embudo de Instagram: lead magnets por DM (fabrica-reels/embudo) ────────────────
-- Comentario con la PALABRA en un Reel → DM pidiendo el email → enlace a la guía. Solo se captan emails, sin FK con
-- las tablas de la app: un lead no es un usuario. Los escribe lib/embudo/bot.ts. Lo pone y lo mantiene
-- instalar_en.py entre embudo:inicio y embudo:fin: no se edita a mano aquí, sino en embudo/modulo/esquema.sql.

-- Un magnet por vídeo. Lo da de alta la fábrica con POST /api/recursos. El código (12 hex) no cambia nunca.
CREATE TABLE IF NOT EXISTS recursos (
  key              text PRIMARY KEY,                       -- vid<NN>
  palabra          text NOT NULL,                          -- normalizada: MILLÓN → MILLON
  codigo           text NOT NULL UNIQUE,                   -- /guia/<codigo>
  titulo           text NOT NULL,
  cuerpo_md        text NOT NULL,
  video            text,                                   -- 09-slug
  activo           boolean NOT NULL DEFAULT true,
  creado           timestamptz NOT NULL DEFAULT now(),
  actualizado      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS recursos_palabra ON recursos (palabra) WHERE activo;
-- Los textos del bot propios de ese vídeo (4-nov-2026): un JSON con
-- algunas de publica[], pedir_email[], entrega[] y entrega_conocido[] (reglas.ts, validarTextosVideo). Mandan sobre los
-- de la cuenta (EMBUDO_TEXTOS), y estos sobre los genéricos. NULL: los de la cuenta.
ALTER TABLE recursos ADD COLUMN IF NOT EXISTS textos jsonb;

-- Un email por magnet pedido. consentimiento_at: cuando lo dio por DM tras el aviso de privacidad; baja_at: «BAJA».
CREATE TABLE IF NOT EXISTS leads (
  id               bigserial PRIMARY KEY,
  email            text NOT NULL,
  recurso_key      text NOT NULL,
  subscriber_id    text,                                   -- la persona en Instagram (el id que trae Zernio)
  ig_username      text,
  consentimiento_at timestamptz NOT NULL DEFAULT now(),
  creado           timestamptz NOT NULL DEFAULT now(),
  baja_at          timestamptz,
  UNIQUE (email, recurso_key)
);
CREATE INDEX IF NOT EXISTS leads_subscriber ON leads (subscriber_id);

-- Los Reels que programa la fábrica en Zernio (POST /api/publicaciones) y lo que pasó con ellos (webhook y vigilante)
CREATE TABLE IF NOT EXISTS publicaciones (
  zernio_post_id   text PRIMARY KEY,
  video            text,
  palabra          text,
  recurso_key      text,
  programado_para  timestamptz,
  estado           text NOT NULL DEFAULT 'programado',     -- programado | publicado | fallido | cancelado
  platform_post_id text,                                   -- el id del Reel en Instagram (llega con post.published)
  intentos         int NOT NULL DEFAULT 0,                 -- reintentos pedidos a Zernio (como mucho 2)
  error            text,
  creado           timestamptz NOT NULL DEFAULT now(),
  actualizado      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS publicaciones_platform ON publicaciones (platform_post_id);
CREATE INDEX IF NOT EXISTS publicaciones_estado ON publicaciones (estado, programado_para);

-- Las entregas del webhook ya vistas (Zernio reintenta con el mismo id). Sin el cuerpo: puede llevar emails.
CREATE TABLE IF NOT EXISTS zernio_eventos (
  id               text PRIMARY KEY,
  tipo             text,
  recibido         timestamptz NOT NULL DEFAULT now()
);

-- En qué punto está cada persona por DM: esperando_boton | esperando_email | recordado | email_no_valido | entregado | baja
CREATE TABLE IF NOT EXISTS dm_conversaciones (
  subscriber_id    text PRIMARY KEY,
  estado           text NOT NULL,
  recurso_key      text,
  conversacion     text,                                   -- la conversación de Zernio, cuando ya ha escrito
  ig_username      text,
  actualizado      timestamptz NOT NULL DEFAULT now()
);

-- Cada comentario se atiende una vez (solo hay una respuesta privada por comentario), lo vea el webhook o el vigilante
CREATE TABLE IF NOT EXISTS ig_comentarios (
  id               text PRIMARY KEY,
  post             text,
  subscriber_id    text,
  recurso_key      text,
  atendido         timestamptz NOT NULL DEFAULT now()
);

-- Lo que el embudo apunta en el registro (avisos y errores, nunca con emails), si la app no le da el suyo (conexion.ts)
CREATE TABLE IF NOT EXISTS embudo_registro (
  id               bigserial PRIMARY KEY,
  nivel            text NOT NULL,                          -- info | aviso | error
  mensaje          text NOT NULL,
  cuando           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS embudo_registro_cuando ON embudo_registro (cuando DESC);

-- Para GET /api/leads/recuento: los leads nuevos de un rango
CREATE INDEX IF NOT EXISTS leads_creado ON leads (creado);
-- ── embudo:fin ───────────────────────────────────────────────────────────────────────────────────────
