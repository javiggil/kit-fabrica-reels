// El bot del magnet: comentario con la PALABRA en un Reel → respuesta pública (con variaciones) + respuesta privada
// con UN botón («Mándamelo») → al tocarlo, «¿a qué correo te lo mando?» → email válido → lead guardado → enlace a la
// guía por DM. Un solo texto por paso y sin la página de privacidad en el
// chat (decisión 5-nov-2026). Si ya teníamos su email, al tocar el botón el enlace va directo. «BAJA» por DM lo da de baja. Lo que no encaja no se contesta.
// Los textos, la marca y las URLs salen de config.ts.
// También lleva lo que pasa con las publicaciones (post.published / post.failed), que llegan por el mismo webhook.
// Nunca se registra un email: el registro pasa por sinEmails().
import { config } from './config'
import { registrar, sql } from './conexion'
import {
  elegir, elegirDestino, esBaja, extraerEmail, palabraPorDm, porAqui, rellenar, sinEmails, textosDelRecurso, votoDe,
  type RecursoBasico, type Textos,
} from './reglas'
import { ErrorZernio, enviar, reintentarPost, responderEnPrivado, responderEnPublico, type Boton } from './zernio'
import type { EntradaComentario, EntradaMensaje, Persona } from './zernio-eventos'

export const urlGuia = (codigo: string) => config().urlGuia(codigo)

// Un recurso con sus textos propios (recursos.textos, los de ese vídeo; null si no tiene)
export type Recurso = RecursoBasico & { textos?: unknown }

// Una base aún sin la columna recursos.textos (sin migrar): se lee sin ella y el bot habla con los de la cuenta
const sinColumnaTextos = (e: unknown) => (e as { code?: string }).code === '42703'

export async function recursosActivos(): Promise<Recurso[]> {
  try {
    return (await sql`SELECT key, palabra, codigo, titulo, textos FROM recursos WHERE activo ORDER BY creado DESC`) as Recurso[]
  } catch (e) {
    if (!sinColumnaTextos(e)) throw e
    return (await sql`SELECT key, palabra, codigo, titulo FROM recursos WHERE activo ORDER BY creado DESC`) as Recurso[]
  }
}

async function recursoActivo(key: string): Promise<Recurso | undefined> {
  try {
    return ((await sql`SELECT key, palabra, codigo, titulo, textos FROM recursos WHERE key = ${key} AND activo`) as Recurso[])[0]
  } catch (e) {
    if (!sinColumnaTextos(e)) throw e
    return ((await sql`SELECT key, palabra, codigo, titulo FROM recursos WHERE key = ${key} AND activo`) as Recurso[])[0]
  }
}

// Lo que dice el bot sobre un recurso: primero los textos de su vídeo, si no los de la cuenta (EMBUDO_TEXTOS) y si no
// los genéricos (textosPorDefecto). La voz de la cuenta va en todos (decisión 4-nov-2026).
export const textosDe = (r: Recurso): Textos => textosDelRecurso(config().textos, r.textos)

// «embudo-ig · …» (o el nombre de EMBUDO_TAREA): así se encuentra en el registro todo lo del embudo
export const prefijo = (mensaje: string) => `${config().tarea} · ${mensaje}`

const aviso = (mensaje: string, e?: unknown) =>
  registrar('aviso', sinEmails(prefijo(`${mensaje}${e ? `: ${(e as Error).message}` : ''}`)))

// ── Por dónde sale cada mensaje ──────────────────────────────────────────────────────────────────────

// La respuesta privada a un comentario (abre el chat) o un DM en una conversación ya abierta
type Via = { tipo: 'privada'; post: string; comentario: string } | { tipo: 'dm'; conversacion: string }

const mandar = (via: Via, texto: string, botones?: Boton[]) =>
  via.tipo === 'privada' ? responderEnPrivado(via.post, via.comentario, texto, botones) : enviar(via.conversacion, texto, botones)

// El botón del magnet: su payload vuelve en el message.received al tocarlo
const BOTON = 'magnet:'
const oferta = (r: Recurso) => {
  const t = textosDe(r)
  return { texto: rellenar(t.oferta, { titulo: r.titulo }), botones: [{ titulo: t.oferta_boton, payload: `${BOTON}${r.key}` }] }
}

// ── El email que ya tenemos de una persona ───────────────────────────────────────────────────────────

type Conocido = { email: string; baja: boolean; consentimiento_at: string }

async function emailDe(subscriber: string): Promise<Conocido | null> {
  const [l] = await sql`SELECT email, baja_at IS NOT NULL AS baja, consentimiento_at FROM leads WHERE subscriber_id = ${subscriber}
                        ORDER BY (baja_at IS NULL) DESC, creado DESC LIMIT 1`
  return l ? (l as Conocido) : null
}

async function guardarConversacion(p: Persona, estado: string, recursoKey: string | null, conversacion?: string | null) {
  await sql`INSERT INTO dm_conversaciones (subscriber_id, estado, recurso_key, conversacion, ig_username)
            VALUES (${p.id}, ${estado}, ${recursoKey}, ${conversacion ?? null}, ${p.usuario ?? null})
            ON CONFLICT (subscriber_id) DO UPDATE SET estado = EXCLUDED.estado,
              recurso_key = COALESCE(EXCLUDED.recurso_key, dm_conversaciones.recurso_key),
              conversacion = COALESCE(EXCLUDED.conversacion, dm_conversaciones.conversacion),
              ig_username = COALESCE(EXCLUDED.ig_username, dm_conversaciones.ig_username), actualizado = now()`
}

// ── LA ENTREGA: el único punto ───────────────────────────────────────────────────────────────────────

type Como = 'nuevo' | 'conocido' | 'sin_lista'

// Hoy la guía se entrega por DM: el enlace a la guía con la línea de privacidad y baja.
// Una vez mandado, nada lanza: si falla apuntar la conversación, la guía ya está entregada y queda un aviso.
// TODO(Resend): cuando la cuenta tenga un dominio verificado en Resend, aquí se manda además el correo a `email` con
// el enlace y el pie de baja (RESEND_API_KEY y el remitente en Vercel). El DM se queda igual; nada más cambia.
export async function entregar(via: Via, p: Persona, r: Recurso, como: Como, semilla: string, _email: string | null) {
  const c = config()
  const t = textosDe(r)
  const lista = como === 'nuevo' ? t.entrega : como === 'conocido' ? t.entrega_conocido : t.entrega_sin_lista
  // La guía va en un botón de enlace («Guardar guía»), sin la URL a la vista (5-nov)
  const texto = rellenar(elegir(lista, semilla), { titulo: r.titulo, url: c.urlGuia(r.codigo), privacidad: c.urlPrivacidad })
  await mandar(via, texto, [{ titulo: t.entrega_boton, url: c.urlGuia(r.codigo) }])
  await guardarConversacion(p, 'entregado', r.key, via.tipo === 'dm' ? via.conversacion : null)
    .catch(err => aviso(`se entregó ${r.key}, pero no se apuntó la conversación`, err))
}

const pedirEmail = (r: Recurso, semilla: string) => {
  const c = config()
  return rellenar(elegir(textosDe(r).pedir_email, semilla), { titulo: r.titulo, privacidad: c.urlPrivacidad })
}

// ¿Gastó Zernio la respuesta privada? Un 4xx es que Instagram la rechazó: DMs cerrados, comentario borrado o la
// respuesta ya dada (subcode 2534025), y no hay segunda. Un 401 (nuestra clave de Zernio), un 429, un 5xx, un fallo
// de red o de la base no llegan a Meta: se suelta el comentario para que lo reintente el vigilante.
const gastaLaPrivada = (err: unknown) =>
  err instanceof ErrorZernio && ((err.status >= 400 && err.status < 500 && err.status !== 401 && err.status !== 429) || /2534025/.test(err.message))

// A quien ya conocemos: apunta también este magnet a su email (con el consentimiento que dio) y le da el enlace.
// Lo que toca la base va antes de mandar; entregar() ya no lanza después de mandar.
// Si se dio de baja, solo el enlace: no se le vuelve a apuntar.
async function entregarAConocido(via: Via, p: Persona, r: Recurso, c: Conocido, semilla: string) {
  if (!c.baja) {
    await sql`INSERT INTO leads (email, recurso_key, subscriber_id, ig_username, consentimiento_at)
              VALUES (${c.email}, ${r.key}, ${p.id}, ${p.usuario ?? null}, ${c.consentimiento_at})
              ON CONFLICT (email, recurso_key) DO NOTHING`
  }
  await entregar(via, p, r, c.baja ? 'sin_lista' : 'conocido', semilla, c.baja ? null : c.email)
}

// ── Un comentario ────────────────────────────────────────────────────────────────────────────────────

// recursos: los activos, si quien llama ya los tiene (el vigilante revisa muchos comentarios seguidos)
export async function alComentario(e: EntradaComentario, recursos?: Recurso[]) {
  const activos = recursos ?? (await recursosActivos())
  const [pub] = await sql`SELECT recurso_key FROM publicaciones WHERE platform_post_id = ${e.post} LIMIT 1`
  const r = elegirDestino(activos, e.texto, pub?.recurso_key)
  if (!r) return alVoto(e)
  // Se reclama antes de contestar: solo hay una respuesta privada por comentario
  const nuevo = await sql`INSERT INTO ig_comentarios (id, post, subscriber_id, recurso_key) VALUES (${e.id}, ${e.post}, ${e.autor.id}, ${r.key})
                          ON CONFLICT (id) DO NOTHING RETURNING id`
  if (!nuevo.length) return 'repetido'

  const via: Via = { tipo: 'privada', post: e.post, comentario: e.id }
  try {
    // A todos lo mismo: el texto con el botón. Al tocarlo se ve si ya teníamos su email (alMensaje).
    // Primero se apunta la conversación y después se manda: si la base fallara después de mandar, el toque del botón
    // no encontraría a quién atender
    await guardarConversacion(e.autor, 'esperando_boton', r.key)
    const o = oferta(r)
    await mandar(via, o.texto, o.botones)
  } catch (err) {
    if (gastaLaPrivada(err)) {
      // DMs cerrados o comentario que no admite respuesta privada: un aviso, no un fallo del bot
      await aviso(`no salió la respuesta privada a un comentario de ${r.key}`, err)
      return 'sin_dm'
    }
    // Pasajero (Zernio 429/5xx, red o base): la respuesta privada no llegó a Meta. Se suelta para el vigilante.
    await sql`DELETE FROM ig_comentarios WHERE id = ${e.id}`.catch(() => {})
    await aviso(`fallo pasajero con un comentario de ${r.key}; lo reintenta el vigilante`, err)
    return 'reintentar'
  }
  // La pública solo si salió la privada, para no decir «te lo he mandado» en vano. Si falla, no pasa nada: es un extra.
  await responderEnPublico(e.post, e.id, elegir(textosDe(r).publica, e.id)).catch(err => aviso(`no salió la respuesta pública en ${r.key}`, err))
  return 'atendido'
}

// Un voto (textos.votos, p. ej. CRISIS o BAJITO en la presentación de la dupla): una respuesta pública con la voz de
// la cuenta y nada por DM. Se reclama el comentario como los demás (recurso_key «voto:PALABRA»), así que se contesta
// una sola vez; si la respuesta no sale, se suelta (como en los magnets) para que otra entrega del mismo comentario
// lo pueda volver a probar.
async function alVoto(e: EntradaComentario) {
  const v = votoDe(config().textos.votos, e.texto)
  if (!v) return 'sin_palabra'
  const nuevo = await sql`INSERT INTO ig_comentarios (id, post, subscriber_id, recurso_key) VALUES (${e.id}, ${e.post}, ${e.autor.id}, ${`voto:${v.palabra}`})
                          ON CONFLICT (id) DO NOTHING RETURNING id`
  if (!nuevo.length) return 'repetido'
  try {
    await responderEnPublico(e.post, e.id, elegir(v.respuestas, e.id))
  } catch (err) {
    await sql`DELETE FROM ig_comentarios WHERE id = ${e.id}`.catch(() => {})
    await aviso(`no salió la respuesta al voto ${v.palabra}`, err)
    return 'reintentar'
  }
  return 'voto'
}

// ── Un mensaje ───────────────────────────────────────────────────────────────────────────────────────

// Cuánto se espera el email tras pedirlo. Con un email válido, una semana (su mensaje abre otra vez la ventana de
// 24 h). Lo demás en esperando_email o email_no_valido solo se trata como un email mal escrito durante 24 h; después
// la conversación sigue como si no esperáramos nada.
const ESPERA_EMAIL = '7 days'
const ESPERA_AYUDA = '24 hours'

export async function alMensaje(e: EntradaMensaje) {
  const texto = e.texto?.trim()
  if (!texto) return 'vacio'
  const t = config().textos
  const via: Via = { tipo: 'dm', conversacion: e.conversacion }
  const [conv] = await sql`SELECT estado, recurso_key,
                                  actualizado > now() - ${ESPERA_EMAIL}::interval AS espera_email,
                                  actualizado > now() - ${ESPERA_AYUDA}::interval AS espera_ayuda
                           FROM dm_conversaciones WHERE subscriber_id = ${e.de.id}`

  if (esBaja(texto)) {
    const bajas = await sql`UPDATE leads SET baja_at = now() WHERE subscriber_id = ${e.de.id} AND baja_at IS NULL RETURNING id`
    if (!bajas.length && !conv) return 'ignorado' // no lo conocemos: no hay nada de qué darle de baja
    await enviar(e.conversacion, t.baja)
    await guardarConversacion(e.de, 'baja', null, e.conversacion)
    return 'baja'
  }

  // El botón «Mándamelo» de la respuesta privada: con su email ya guardado, el enlace; si no, se le pide
  if (e.boton?.startsWith(BOTON)) {
    const rec = await recursoActivo(e.boton.slice(BOTON.length))
    if (!rec) { await aviso(`tocaron el botón de ${e.boton.slice(BOTON.length)}, pero el recurso no está activo`); return 'recurso_inactivo' }
    const conocido = await emailDe(e.de.id)
    if (conocido) await entregarAConocido(via, e.de, rec, conocido, e.id)
    else {
      await guardarConversacion(e.de, 'esperando_email', rec.key, e.conversacion)
      await enviar(e.conversacion, pedirEmail(rec, e.id))
    }
    return 'boton'
  }

  // Escribe en vez de tocar el botón: un email vale como tal (sigue abajo); cualquier otra cosa, como si lo tocara
  if (conv?.estado === 'esperando_boton' && conv.recurso_key && conv.espera_email && !extraerEmail(texto) && !palabraPorDm(await recursosActivos(), texto)) {
    const rec = await recursoActivo(conv.recurso_key)
    if (rec) {
      const conocido = await emailDe(e.de.id)
      if (conocido) await entregarAConocido(via, e.de, rec, conocido, e.id)
      else {
        await guardarConversacion(e.de, 'esperando_email', rec.key, e.conversacion)
        await enviar(e.conversacion, pedirEmail(rec, e.id))
      }
      return 'boton_escrito'
    }
  }

  // La palabra por DM («MILLÓN»): el mismo magnet que comentándola. Va antes que el email: quien está en
  // esperando_email y escribe la palabra (lo habitual) vuelve a empezar con ese recurso, no es un email mal escrito.
  const r = palabraPorDm(await recursosActivos(), texto)
  if (r) {
    const conocido = await emailDe(e.de.id)
    if (conocido) await entregarAConocido(via, e.de, r, conocido, e.id)
    else {
      await guardarConversacion(e.de, 'esperando_email', r.key, e.conversacion)
      await enviar(e.conversacion, pedirEmail(r, e.id))
    }
    return 'palabra'
  }

  const ESPERANDO = ['esperando_boton', 'esperando_email', 'recordado', 'email_no_valido']
  const esperando = conv && ESPERANDO.includes(conv.estado) && conv.recurso_key
  if (!esperando) return 'ignorado'

  const email = extraerEmail(texto)
  if (email && conv.espera_email) {
    const rec = await recursoActivo(conv.recurso_key)
    if (!rec) { await aviso(`llegó un email para ${conv.recurso_key}, pero el recurso no está activo`); return 'recurso_inactivo' }
    // Darlo por DM tras pedirlo es el consentimiento (la entrega dice cómo darse de baja; la privacidad, en la web). Si se había dado de baja, vuelve a estar dentro.
    await sql`INSERT INTO leads (email, recurso_key, subscriber_id, ig_username) VALUES (${email}, ${rec.key}, ${e.de.id}, ${e.de.usuario ?? null})
              ON CONFLICT (email, recurso_key) DO UPDATE SET subscriber_id = EXCLUDED.subscriber_id,
                ig_username = COALESCE(EXCLUDED.ig_username, leads.ig_username), consentimiento_at = now(), baja_at = NULL`
    await entregar(via, e.de, rec, 'nuevo', e.id, email)
    return 'entregado'
  }
  // Decisión 5-nov-2026: el bot nunca se calla. Lo que no es un correo recibe SIEMPRE la misma respuesta
  // (textos.email_no_valido: «Eso no es un correo, criatura. Mándamelo de verdad…»). Solo si la quiere «por aquí» o
  // no tiene correo se le da la guía sin apuntarle a nada. Pasadas 24 h sin movimiento, ya no se contesta.
  if (!conv.espera_ayuda) return 'ignorado'
  if (porAqui(texto)) {
    const rec = await recursoActivo(conv.recurso_key)
    if (!rec) return 'ignorado'
    await entregar(via, e.de, rec, 'sin_lista', e.id, null)
    return 'sin_correo'
  }
  await guardarConversacion(e.de, 'email_no_valido', null, e.conversacion)
  await enviar(e.conversacion, t.email_no_valido)
  return 'ayuda'
}

// ── Las publicaciones ────────────────────────────────────────────────────────────────────────────────

// post.published: el id del Reel en Instagram, para encontrar el magnet de cada comentario por su post.
// Si la fábrica aún no lo había apuntado, se crea la fila y /api/publicaciones la completa luego.
export async function marcarPublicado(zernioPostId: string, platformPostId: string | null) {
  await sql`INSERT INTO publicaciones (zernio_post_id, estado, platform_post_id) VALUES (${zernioPostId}, 'publicado', ${platformPostId})
            ON CONFLICT (zernio_post_id) DO UPDATE SET estado = 'publicado',
              platform_post_id = COALESCE(EXCLUDED.platform_post_id, publicaciones.platform_post_id), error = NULL, actualizado = now()`
}

export const MAX_REINTENTOS = 2

// post.failed: se pide a Zernio que lo reintente, hasta 2 veces; después, aviso en el registro y se queda fallido
export async function alFallar(zernioPostId: string, error: string | null) {
  await sql`INSERT INTO publicaciones (zernio_post_id, estado, error) VALUES (${zernioPostId}, 'fallido', ${error})
            ON CONFLICT (zernio_post_id) DO UPDATE SET estado = 'fallido', error = EXCLUDED.error, actualizado = now()`
  // Se reclama el intento antes de pedirlo, para que el webhook y el vigilante no lo pidan los dos
  const [t] = await sql`UPDATE publicaciones SET intentos = intentos + 1, estado = 'programado', actualizado = now()
                        WHERE zernio_post_id = ${zernioPostId} AND intentos < ${MAX_REINTENTOS} RETURNING intentos, video`
  if (!t) {
    await registrar('error', prefijo(`el post ${zernioPostId} no se ha publicado tras ${MAX_REINTENTOS} reintentos${error ? ` (${error})` : ''}`))
    return 'agotado'
  }
  try {
    await reintentarPost(zernioPostId)
    await registrar('aviso', prefijo(`reintento ${t.intentos}/${MAX_REINTENTOS} del post ${zernioPostId}${t.video ? ` (${t.video})` : ''}${error ? `: ${error}` : ''}`))
    return 'reintentado'
  } catch (err) {
    await sql`UPDATE publicaciones SET estado = 'fallido' WHERE zernio_post_id = ${zernioPostId}`
    await registrar('error', prefijo(`no se pudo reintentar el post ${zernioPostId}: ${(err as Error).message}`))
    return 'error'
  }
}
