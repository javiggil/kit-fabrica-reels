// Cliente de Zernio (zernio.com), el cable con el Instagram de la cuenta. Solo lo que usa el embudo (respuesta privada y pública a un comentario, DMs) y lo que mira el vigilante (un post,
// sus comentarios y reintentar uno fallido). Docs: https://docs.zernio.com
// La cuenta va SIEMPRE por ZERNIO_ACCOUNT_ID, sin valor por defecto: así nada de aquí puede escribir por otra cuenta
// del mismo equipo de Zernio.

const BASE = process.env.ZERNIO_API_URL || 'https://zernio.com/api/v1'

export class ErrorZernio extends Error {
  status: number
  codigo?: string
  constructor(message: string, status: number, codigo?: string) {
    super(message)
    this.status = status
    this.codigo = codigo
  }
}

// ¿Está Zernio configurado? Sin clave o sin cuenta, el embudo y el vigilante no hacen nada (y no rompen)
export const hayZernio = () => !!process.env.ZERNIO_API_KEY && !!process.env.ZERNIO_ACCOUNT_ID

export function cuenta() {
  const c = process.env.ZERNIO_ACCOUNT_ID
  if (!c) throw new Error('Falta ZERNIO_ACCOUNT_ID')
  return c
}

async function llamar<T = any>(path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST'): Promise<T> {
  const key = process.env.ZERNIO_API_KEY
  if (!key) throw new Error('Falta ZERNIO_API_KEY')
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { Authorization: `Bearer ${key}`, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    cache: 'no-store',
  })
  const json = await res.json().catch(() => ({}))
  if (!res.ok) {
    const sub = json.platformError?.error_subcode ?? json.platformError?.error?.error_subcode
    throw new ErrorZernio(`Zernio ${res.status} en ${path.split('?')[0]}: ${json.error || json.message || 'sin detalle'}${sub ? ` (subcode ${sub})` : ''}`, res.status, json.code)
  }
  return json as T
}

// ── El embudo ────────────────────────────────────────────────────────────────────────────────────────

// La respuesta privada a un comentario: una por comentario y dentro de 7 días; si Instagram la rechaza, se gasta
// igual. Con botones de respuesta (postback): al tocarlo llega un message.received con metadata.postbackPayload, como
// se hace en producción.
// De respuesta (postback, vuelve al tocarlo) o de enlace (abre la URL: la guía, sin el enlace feo a la vista)
export type Boton = { titulo: string; payload: string } | { titulo: string; url: string }
const cuerpo = (texto: string, botones?: Boton[]) => ({
  accountId: cuenta(), message: texto,
  ...(botones?.length ? { buttons: botones.map(b => 'url' in b ? { type: 'url', title: b.titulo, url: b.url } : { type: 'postback', title: b.titulo, payload: b.payload }) } : {}),
})
export function responderEnPrivado(post: string, comentario: string, texto: string, botones?: Boton[]) {
  return llamar(`/inbox/comments/${encodeURIComponent(post)}/${encodeURIComponent(comentario)}/private-reply`, cuerpo(texto, botones))
}

export function responderEnPublico(post: string, comentario: string, texto: string) {
  return llamar(`/inbox/comments/${encodeURIComponent(post)}`, { accountId: cuenta(), commentId: comentario, message: texto })
}

// Dentro de una conversación abierta (la persona ha escrito: ventana de 24 h)
export function enviar(conversacion: string, texto: string, botones?: Boton[]) {
  return llamar(`/inbox/conversations/${encodeURIComponent(conversacion)}/messages`, cuerpo(texto, botones))
}

// ── Lo que mira el vigilante ─────────────────────────────────────────────────────────────────────────

export type PostZernio = { status?: string; platforms?: { platform?: string; status?: string; accountId?: string; platformPostId?: string; errorMessage?: string; errorCategory?: string }[] }

export async function leerPost(id: string): Promise<PostZernio | null> {
  const r = await llamar<{ post?: PostZernio }>(`/posts/${encodeURIComponent(id)}`)
  return r.post ?? null
}

// Solo vuelven a correr las plataformas que fallaron
export function reintentarPost(id: string) {
  return llamar(`/posts/${encodeURIComponent(id)}/retry`, {})
}

export type ComentarioZernio = { id: string; texto: string; autor: { id: string; usuario?: string } | null; propio: boolean; cuando: string | null }

// Los comentarios de primer nivel de un post (acepta el id de Zernio o el de Instagram). Zernio los cachea hasta
// 10 minutos: vale para la red de seguridad, no para tiempo real (eso es el webhook).
export async function comentariosDe(post: string, limite = 50): Promise<ComentarioZernio[]> {
  const r = await llamar<{ comments?: any[] }>(`/inbox/comments/${encodeURIComponent(post)}?accountId=${encodeURIComponent(cuenta())}&limit=${limite}`)
  return (r.comments ?? []).filter(c => c?.id).map(c => {
    const a = c.from ?? c.author ?? null
    return {
      id: String(c.id),
      texto: String(c.message ?? c.text ?? ''),
      autor: a?.id ? { id: String(a.id), ...(a.username ? { usuario: a.username } : {}) } : null,
      propio: !!(a?.isOwnAccount ?? c.isOwnAccount ?? c.fromMe),
      cuando: c.createdTime ?? c.createdAt ?? c.timestamp ?? null,
    }
  })
}
