// Los eventos del webhook de Zernio, traducidos a lo que entiende el bot del embudo. Formatos comprobados
// con eventos reales y con la doc de Zernio (4-nov-2026):
// - comment.received: comment.platformPostId es el id del reel en Instagram; llegan los comentarios de todos los
//   reels, también los no publicados por Zernio; los de la propia cuenta traen author.isOwnAccount.
// - message.received: message.sender es quien escribe, message.conversationId (o conversation.id) la conversación
//   donde se contesta; message.direction 'incoming'.
// - post.published / post.failed / post.partial: post.id es el id de Zernio; post.platforms[] trae accountId,
//   platformPostId y, si falló, error y errorCategory.
// Todos traen `id` (la clave para no atender dos veces la misma entrega) y los de prueba, test: true.
// Sin imports del proyecto: lo prueba pruebas/probar.mjs.
import { createHmac, timingSafeEqual } from 'node:crypto'

// X-Zernio-Signature: HMAC-SHA256 en hex del cuerpo crudo con el secreto del webhook
export function firmaValida(raw: string, firma: string | null, secreto: string | undefined) {
  if (!secreto || !firma) return false
  const esperada = createHmac('sha256', secreto).update(raw).digest('hex')
  const dada = firma.trim().toLowerCase().replace(/^sha256=/, '')
  // Solo 64 hex: así los dos buffers miden lo mismo en bytes y timingSafeEqual no lanza (una «é» ocupa 2 bytes)
  if (!/^[0-9a-f]{64}$/.test(dada)) return false
  return timingSafeEqual(Buffer.from(dada, 'hex'), Buffer.from(esperada, 'hex'))
}

export type Persona = { id: string; usuario?: string }

export type EntradaComentario = { tipo: 'comentario'; cuenta: string | null; id: string; post: string; texto: string; autor: Persona }
// boton: el payload del botón tocado (metadata.postbackPayload, «magnet:<recurso_key>»)
export type EntradaMensaje = { tipo: 'mensaje'; cuenta: string | null; id: string; conversacion: string; texto: string | null; de: Persona; boton?: string }
export type EntradaPost = {
  tipo: 'post'; evento: 'publicado' | 'fallido'; cuenta: string | null; zernioPostId: string
  platformPostId: string | null; error: string | null
}
export type Entrada = EntradaComentario | EntradaMensaje | EntradaPost

const cuentaDe = (b: any): string | null => b.account?.accountId || b.account?.id || null

export function traducir(b: any): Entrada | null {
  if (b?.event === 'comment.received') {
    const c = b.comment
    if (c?.platform !== 'instagram' || c.author?.isOwnAccount || !c.id || !c.platformPostId || !c.author?.id) return null
    return {
      tipo: 'comentario', cuenta: cuentaDe(b), id: String(c.id), post: String(c.platformPostId), texto: c.text || '',
      autor: { id: String(c.author.id), ...(c.author.username ? { usuario: c.author.username } : {}) },
    }
  }
  if (b?.event === 'message.received') {
    const m = b.message
    const conversacion = m?.conversationId || b.conversation?.id
    if (m?.platform !== 'instagram' || m.direction !== 'incoming' || !m.sender?.id || !conversacion) return null
    return {
      tipo: 'mensaje', cuenta: cuentaDe(b), id: String(m.id ?? b.id), conversacion: String(conversacion), texto: m.text ?? null,
      de: { id: String(m.sender.id), ...(m.sender.username ? { usuario: m.sender.username } : {}) },
      ...(b.metadata?.postbackPayload ? { boton: String(b.metadata.postbackPayload) } : {}),
    }
  }
  if (b?.event === 'post.published' || b?.event === 'post.failed' || b?.event === 'post.partial') {
    const p = b.post
    if (!p?.id) return null
    const ig = (Array.isArray(p.platforms) ? p.platforms : []).find((x: any) => x?.platform === 'instagram')
    return {
      tipo: 'post', evento: b.event === 'post.published' ? 'publicado' : 'fallido', cuenta: ig?.accountId ?? null,
      zernioPostId: String(p.id), platformPostId: ig?.platformPostId ? String(ig.platformPostId) : null,
      error: ig?.error ? `${ig.errorCategory ? `${ig.errorCategory}: ` : ''}${ig.error}` : null,
    }
  }
  return null
}
