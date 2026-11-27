// Las rutas del embudo, como funciones que reciben un Request y devuelven un Response (sin NextRequest: valen en
// cualquier app Next). Los archivos route.ts de la app solo las reexportan (plantillas/ los pone instalar-en.sh):
//   POST /api/zernio/webhook      Zernio: comentarios, DMs y el estado de los Reels (firma ZERNIO_WEBHOOK_SECRET)
//   POST /api/recursos            la fábrica da de alta un magnet (Bearer RECURSOS_SECRET)
//   POST /api/publicaciones       la fábrica apunta un Reel programado en Zernio (Bearer FABRICA_SECRET)
//   GET  /api/leads/recuento      los leads nuevos por recurso en un rango, sin emails (Bearer FABRICA_SECRET)
//   GET  /api/embudo/vigilar      el vigilante, cada 10 min (Bearer CRON_SECRET, el que manda el cron de Vercel)
import { alComentario, alFallar, alMensaje, marcarPublicado, prefijo, urlGuia } from './bot'
import { after, registrar, sql } from './conexion'
import { codigoValido, isoConZona, keyValida, normalizarPalabra, rangoFechas, sinEmails, validarTextosVideo } from './reglas'
import { vigilarIg } from './vigilante'
import { firmaValida, traducir } from './zernio-eventos'

const json = (datos: unknown, status = 200) =>
  new Response(JSON.stringify(datos), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } })
const mal = (error: string, status = 400) => json({ ok: false, error }, status)
const texto = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : null)

// Comparación en tiempo constante
function iguales(a: string, b: string) {
  if (a.length !== b.length) return false
  let diff = 0
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i)
  return diff === 0
}

// Authorization: Bearer <el secreto de esa variable>. Sin la variable puesta, nadie entra.
function autorizado(req: Request, variable: 'RECURSOS_SECRET' | 'FABRICA_SECRET' | 'CRON_SECRET') {
  const secreto = process.env[variable]
  return !!secreto && iguales(req.headers.get('authorization') ?? '', `Bearer ${secreto}`)
}

// ── POST /api/zernio/webhook ─────────────────────────────────────────────────────────────────────────
// Comprueba la firma (x-zernio-signature, HMAC-SHA256 del cuerpo crudo con ZERNIO_WEBHOOK_SECRET), apunta el id del
// evento (sin el cuerpo, que puede llevar emails) para no atender dos veces la misma entrega y contesta 200 al
// momento, porque Zernio corta a los 5 s. El bot trabaja después, con after().
// Solo se atiende lo de la cuenta (ZERNIO_ACCOUNT_ID): un evento de otra cuenta del equipo se ignora, y un post.* sin
// la entrada de Instagram de esa cuenta, también.
export async function webhookZernio(req: Request) {
  const raw = await req.text()
  if (!firmaValida(raw, req.headers.get('x-zernio-signature'), process.env.ZERNIO_WEBHOOK_SECRET)) {
    return json({ error: 'Firma no válida' }, 400)
  }
  let body: any
  try { body = JSON.parse(raw) } catch { return json({ error: 'JSON no válido' }, 400) }
  const id = body?.id || req.headers.get('x-zernio-event-id')
  if (!id) return json({ error: 'Falta el id del evento' }, 400)

  const nuevo = await sql`INSERT INTO zernio_eventos (id, tipo) VALUES (${String(id)}, ${body.event ?? null}) ON CONFLICT (id) DO NOTHING RETURNING id`
  if (!nuevo.length) return json({ ok: true, repetido: true })
  // El de prueba (POST /v1/webhooks/test) solo deja su fila: sus ids no son de verdad
  if (body.test) return json({ ok: true, prueba: true })

  const entrada = traducir(body)
  const nuestra = process.env.ZERNIO_ACCOUNT_ID
  // En los post.* la cuenta sale solo de la entrada de Instagram de platforms[]: sin ella (un post solo de TikTok,
  // por ejemplo) el post no es del Instagram de la cuenta y no se marca ni se reintenta
  const deOtra = entrada?.tipo === 'post' ? entrada.cuenta !== nuestra : !!entrada?.cuenta && entrada.cuenta !== nuestra
  if (!entrada || !nuestra || deOtra) return json({ ok: true })

  after(async () => {
    try {
      if (entrada.tipo === 'comentario') await alComentario(entrada)
      else if (entrada.tipo === 'mensaje') await alMensaje(entrada)
      else if (entrada.evento === 'publicado') await marcarPublicado(entrada.zernioPostId, entrada.platformPostId)
      else await alFallar(entrada.zernioPostId, entrada.error)
    } catch (e) {
      await registrar('error', sinEmails(prefijo(`${body.event}: ${(e as Error).message}`)))
    }
  })
  return json({ ok: true })
}

// ── POST /api/recursos ───────────────────────────────────────────────────────────────────────────────
// Alta y cambio de los lead magnets. Lo llama la fábrica con Authorization: Bearer RECURSOS_SECRET.
// POST {key:"vid09", palabra:"MILLÓN", codigo:"<12 hex>", titulo, cuerpo_md, video:"09-slug", activo:true, textos?}
//   → upsert por key → 200 {ok, key, codigo, url}
// El código no cambia nunca: si la key ya existía con otro, se conserva el viejo y es el que se devuelve.
// La página existe en cuanto se guarda (la guía lee la base): no hay push ni deploy por magnet.
// `textos` (4-nov-2026): las respuestas del bot propias de ese vídeo, {publica[], pedir_email[], entrega[],
// entrega_conocido[]} (algunas de ellas y solo esas; reglas.ts, validarTextosVideo: con el aviso, la BAJA y el {url}).
// Sin la clave, se quedan los que tuviera; con null, se borran y el bot usa los de la cuenta. Si la base aún no tiene la
// columna, el recurso se guarda sin ellos y la respuesta lo dice en `aviso`.
export async function altaRecurso(req: Request) {
  if (!autorizado(req, 'RECURSOS_SECRET')) return mal('No autorizado', 401)

  const b = await req.json().catch(() => null)
  if (!b || typeof b !== 'object') return mal('JSON no válido')
  const palabra = normalizarPalabra(typeof b.palabra === 'string' ? b.palabra : '')
  if (!keyValida(b.key)) return mal('key no válida (p. ej. vid09)')
  if (!palabra) return mal('Falta la palabra')
  if (!codigoValido(b.codigo)) return mal('codigo tiene que ser 12 hex en minúsculas')
  if (typeof b.titulo !== 'string' || !b.titulo.trim()) return mal('Falta el titulo')
  if (typeof b.cuerpo_md !== 'string' || !b.cuerpo_md.trim()) return mal('Falta el cuerpo_md')
  const video = texto(b.video)
  const activo = b.activo === undefined ? true : b.activo === true
  const tocaTextos = 'textos' in b
  const { textos, errores } = validarTextosVideo(b.textos)
  if (errores.length) return mal(`textos no válidos: ${errores.slice(0, 5).join('; ')}`)
  const textosJson = textos ? JSON.stringify(textos) : null

  try {
    let aviso: string | undefined
    let r
    try {
      ;[r] = await sql`
        INSERT INTO recursos (key, palabra, codigo, titulo, cuerpo_md, video, activo, textos)
        VALUES (${b.key}, ${palabra}, ${b.codigo}, ${b.titulo.trim()}, ${b.cuerpo_md}, ${video}, ${activo}, ${textosJson}::jsonb)
        ON CONFLICT (key) DO UPDATE SET palabra = EXCLUDED.palabra, titulo = EXCLUDED.titulo, cuerpo_md = EXCLUDED.cuerpo_md,
          video = EXCLUDED.video, activo = EXCLUDED.activo,
          textos = CASE WHEN ${tocaTextos}::boolean THEN EXCLUDED.textos ELSE recursos.textos END, actualizado = now()
        RETURNING key, codigo`
    } catch (e) {
      // 42703: la base aún no tiene recursos.textos (falta aplicar db/schema.sql). El magnet no espera por eso.
      if ((e as { code?: string }).code !== '42703') throw e
      ;[r] = await sql`
        INSERT INTO recursos (key, palabra, codigo, titulo, cuerpo_md, video, activo)
        VALUES (${b.key}, ${palabra}, ${b.codigo}, ${b.titulo.trim()}, ${b.cuerpo_md}, ${video}, ${activo})
        ON CONFLICT (key) DO UPDATE SET palabra = EXCLUDED.palabra, titulo = EXCLUDED.titulo, cuerpo_md = EXCLUDED.cuerpo_md,
          video = EXCLUDED.video, activo = EXCLUDED.activo, actualizado = now()
        RETURNING key, codigo`
      if (textos) aviso = 'la base no tiene la columna recursos.textos (aplica db/schema.sql): guardado sin los textos del vídeo'
    }
    return json({ ok: true, key: r.key, codigo: r.codigo, url: urlGuia(r.codigo), ...(aviso ? { aviso } : {}) })
  } catch (e) {
    // El código ya es de otra key
    if ((e as { code?: string }).code === '23505') return mal('Ese codigo ya es de otro recurso', 409)
    throw e
  }
}

// ── POST /api/publicaciones ──────────────────────────────────────────────────────────────────────────
// Los Reels que la fábrica deja programados en Zernio. Authorization: Bearer FABRICA_SECRET.
// POST {zernio_post_id, video, palabra, recurso_key, programado_para (ISO con zona)} → upsert por zernio_post_id → 200 {ok}
// No toca el estado ni el id de Instagram: esos los pone el webhook (post.published / post.failed) o el vigilante.
export async function apuntarPublicacion(req: Request) {
  if (!autorizado(req, 'FABRICA_SECRET')) return mal('No autorizado', 401)

  const b = await req.json().catch(() => null)
  if (!b || typeof b !== 'object') return mal('JSON no válido')
  const id = texto(b.zernio_post_id)
  if (!id) return mal('Falta zernio_post_id')
  // Con zona: «2026-11-12T20:00:00+01:00» o «…Z». Sin ella, la hora sería ambigua
  const programado = texto(b.programado_para)
  if (!programado || !isoConZona(programado)) return mal('programado_para tiene que ser ISO con zona')
  const recursoKey = texto(b.recurso_key)
  if (recursoKey && !keyValida(recursoKey)) return mal('recurso_key no válida')
  const palabra = normalizarPalabra(texto(b.palabra)) || null

  await sql`
    INSERT INTO publicaciones (zernio_post_id, video, palabra, recurso_key, programado_para)
    VALUES (${id}, ${texto(b.video)}, ${palabra}, ${recursoKey}, ${programado})
    ON CONFLICT (zernio_post_id) DO UPDATE SET video = EXCLUDED.video, palabra = EXCLUDED.palabra,
      recurso_key = EXCLUDED.recurso_key, programado_para = EXCLUDED.programado_para, actualizado = now()`
  return json({ ok: true })
}

// ── GET /api/leads/recuento ──────────────────────────────────────────────────────────────────────────
// Los leads nuevos de un rango, por recurso, para el correo diario del motor. Authorization: Bearer FABRICA_SECRET.
// GET ?desde=2026-11-03T21:30:00+01:00&hasta=2026-11-04T21:30:00+01:00 (o AAAA-MM-DD, medianoche UTC; sin `hasta`,
// ahora; sin `desde`, las 24 h anteriores) →
//   {ok, desde, hasta, total, personas_nuevas, bajas, recursos: [{key, palabra, titulo, nuevos}]}
// total: filas nuevas de leads (un email por magnet pedido; quien ya estaba y pide otra guía cuenta en esa guía).
// personas_nuevas: emails que entran por primera vez. bajas: leads que se dieron de baja en el rango.
// NUNCA lleva un email ni un usuario: solo cuentas.
export async function recuentoLeads(req: Request) {
  if (!autorizado(req, 'FABRICA_SECRET')) return mal('No autorizado', 401)
  const q = new URL(req.url).searchParams
  const rango = rangoFechas(q.get('desde'), q.get('hasta'))
  if ('error' in rango) return mal(rango.error)
  const desde = rango.desde.toISOString()
  const hasta = rango.hasta.toISOString()

  const [porRecurso, [personas], [bajas]] = await Promise.all([
    sql`SELECT l.recurso_key AS key, r.palabra, r.titulo, count(*)::int AS nuevos
        FROM leads l LEFT JOIN recursos r ON r.key = l.recurso_key
        WHERE l.creado >= ${desde} AND l.creado < ${hasta}
        GROUP BY l.recurso_key, r.palabra, r.titulo ORDER BY nuevos DESC, l.recurso_key`,
    sql`SELECT count(*)::int AS n FROM (SELECT email FROM leads GROUP BY email
        HAVING min(creado) >= ${desde} AND min(creado) < ${hasta}) x`,
    sql`SELECT count(*)::int AS n FROM leads WHERE baja_at >= ${desde} AND baja_at < ${hasta}`,
  ])
  const recursos = porRecurso.map((f) => ({ key: f.key as string, palabra: (f.palabra as string) ?? null, titulo: (f.titulo as string) ?? null, nuevos: f.nuevos as number }))
  return json({
    ok: true, desde, hasta,
    total: recursos.reduce((s, r) => s + r.nuevos, 0),
    personas_nuevas: personas?.n ?? 0,
    bajas: bajas?.n ?? 0,
    recursos,
  })
}

// ── GET /api/embudo/vigilar ──────────────────────────────────────────────────────────────────────────
// El cron de Vercel (vercel.json, cada 10 min) manda Authorization: Bearer CRON_SECRET
export async function vigilar(req: Request) {
  if (!autorizado(req, 'CRON_SECRET')) return json({ error: 'No autorizado' }, 401)
  return json(await vigilarIg())
}
