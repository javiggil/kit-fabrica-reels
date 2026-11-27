// Las reglas puras del embudo de Instagram (comentario → DM → email → guía): sin base, sin red y sin imports, para
// probarlas con `npm run probar:bot` (pruebas/probar.mjs). Las usan bot.ts, rutas.ts y config.ts.
// La normalización de la PALABRA es la misma en la web y en la fábrica (motor/cuenta.py, normalizar_palabra):
// mayúsculas, sin tildes (NFD), sin puntuación ni espacios de más. MILLÓN == MILLON == «millón!».

export function normalizarPalabra(s: string | null | undefined) {
  return (s ?? '')
    .normalize('NFD').replace(/\p{M}/gu, '')
    .toUpperCase()
    .replace(/[^\p{L}\p{N}\s]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

// La palabra suelta dentro del texto: «quiero el MILLÓN!» sí; «MILLONARIO» no
export function contienePalabra(texto: string | null | undefined, palabra: string | null | undefined) {
  const p = normalizarPalabra(palabra)
  if (!p) return false
  return ` ${normalizarPalabra(texto)} `.includes(` ${p} `)
}

// ── Destino de un comentario ─────────────────────────────────────────────────────────────────────────

export type RecursoBasico = { key: string; palabra: string; codigo: string; titulo: string }

// La palabra sola, o con un número detrás («DEUDA», «deuda!», «DEUDA 3»). Dentro de una frase no vale: las palabras
// de los magnets (BUENA, DEUDA, LIBRE…) suelen ser corrientes y salen solas en cualquier charla.
// Devuelve el número (o null) si es la palabra; false si no lo es.
export function palabraSola(texto: string | null | undefined, palabra: string | null | undefined): number | null | false {
  const p = normalizarPalabra(palabra)
  const t = normalizarPalabra(texto)
  if (!p || !t) return false
  if (t === p) return null
  const resto = t.startsWith(`${p} `) ? t.slice(p.length + 1) : ''
  return /^\d{1,3}$/.test(resto) ? Number(resto) : false
}

// De varios recursos con esa palabra sola, el del número («DEUDA 3» → vid03) o, si no, el más nuevo (van primero)
function porPalabraSola<T extends RecursoBasico>(recursos: T[], texto: string | null | undefined): T | null {
  const casan = recursos.map(r => ({ r, n: palabraSola(texto, r.palabra) })).filter(x => x.n !== false)
  if (!casan.length) return null
  const n = casan.find(x => x.n != null)?.n
  const delNumero = n != null ? casan.find(x => x.r.key === `vid${String(n).padStart(2, '0')}`) : undefined
  return (delNumero ?? casan[0]).r
}

// El recurso que pide un comentario. Si el post es conocido (publicaciones.recurso_key), solo cuenta su recurso y
// su palabra tiene que estar en el texto («quiero la DEUDA!» en el Reel de DEUDA). Si no lo es, se busca entre todos,
// pero solo con la palabra sola: «qué buena explicación» en el Reel de DEUDA no es la guía de BUENA. Sin palabra no
// hay destino: un «jajaja» en el Reel no abre ningún DM.
export function elegirDestino<T extends RecursoBasico>(recursos: T[], texto: string | null | undefined, keyDelPost?: string | null): T | null {
  if (keyDelPost) {
    const delPost = recursos.find(r => r.key === keyDelPost)
    return delPost && contienePalabra(texto, delPost.palabra) ? delPost : null
  }
  return porPalabraSola(recursos, texto)
}

// La palabra por DM: sola o con un número («MILLÓN», «millon!», «DEUDA 3»). «muy buena» o «buena noche» no.
export function palabraPorDm<T extends RecursoBasico>(recursos: T[], texto: string | null | undefined): T | null {
  return porPalabraSola(recursos, texto)
}

// ── Email ────────────────────────────────────────────────────────────────────────────────────────────

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@.]{2,}$/

export function emailValido(e: string | null | undefined) {
  return !!e && e.length <= 254 && EMAIL.test(e)
}

// El email dentro de un mensaje («es ana@correo.com, gracias»), en minúsculas y sin la puntuación del final
// Decisión 5-nov-2026: el correo como lo escribe la gente desde el móvil. Se aceptan los espacios del autocorrector
// alrededor de la @ y del punto («ana @gmail .com»), la «arroba» en letra, y se corrigen las erratas de dominio
// más comunes (gmail.con, gmai.com, hotmial.com…).
const ERRATAS: Record<string, string> = {
  'gmail.con': 'gmail.com', 'gmail.co': 'gmail.com', 'gmail.cm': 'gmail.com', 'gmail.om': 'gmail.com', 'gmail.es': 'gmail.com',
  'gmai.com': 'gmail.com', 'gmial.com': 'gmail.com', 'gnail.com': 'gmail.com', 'gamil.com': 'gmail.com', 'gmal.com': 'gmail.com',
  'hotmail.con': 'hotmail.com', 'hotmial.com': 'hotmail.com', 'hotmal.com': 'hotmail.com', 'hotmai.com': 'hotmail.com', 'hotmail.co': 'hotmail.com',
  'outlook.con': 'outlook.com', 'outlok.com': 'outlook.com', 'outloo.com': 'outlook.com', 'yahoo.con': 'yahoo.com', 'yaho.com': 'yahoo.com',
  'icloud.con': 'icloud.com', 'iclud.com': 'icloud.com',
}
export function extraerEmail(texto: string | null | undefined): string | null {
  const t = (texto ?? '')
    .replace(/\s*\(?\barroba\b\)?\s*/gi, '@')
    .replace(/\s*@\s*/g, '@')
    .replace(/(@[^\s@]*?[a-z0-9-])\s*\.\s*([a-z]{2,6})\b/gi, '$1.$2')
  const m = t.match(/[^\s@<>()"',;:]+@[^\s@<>()"',;:]+\.[^\s@<>()"',;:]+/)
  if (!m) return null
  let e = m[0].replace(/[.,;:!?)]+$/, '').toLowerCase()
  const [usuario, dominio] = e.split('@')
  if (ERRATAS[dominio]) e = `${usuario}@${ERRATAS[dominio]}`
  return emailValido(e) ? e : null
}

// «Por aquí», «mándamela por aquí», «no tengo correo»: la quiere en el chat, sin dar el correo
export function porAqui(texto: string | null | undefined) {
  const t = (texto ?? '').toLowerCase().trim()
  if (!t || t.split(/\s+/).length > 8) return false
  return /^(por )?aqu[ií]( mismo)?[.!]*$|por (aqu[ií]|dm|mensaje|privado|este medio|el chat)|no tengo (correo|email|e-mail|mail)|sin (correo|email|mail)|no (quiero|doy|te doy) (mi |el )?(correo|email|mail)/.test(t)
}

// ¿Intenta darnos un email aunque esté mal? Lleva @ o «arroba», un dominio de correo o es una sola palabra
export function pareceEmail(texto: string | null | undefined) {
  const t = (texto ?? '').toLowerCase().trim()
  if (!t) return false
  return t.includes('@') || !/\s/.test(t) || /\barroba\b|\b(gmail|hotmail|outlook|yahoo|icloud|live|proton(mail)?)\b|\.(com|es|net|org|me|io)\b/.test(t)
}

// «BAJA», «baja por favor», «quiero darme de baja»: hasta 5 palabras y una es BAJA
export function esBaja(texto: string | null | undefined) {
  const t = normalizarPalabra(texto)
  return !!t && t.split(' ').length <= 5 && contienePalabra(t, 'BAJA')
}

// Ningún email en lo que se guarda en el registro
export const sinEmails = (s: string) => s.replace(/[^\s@"'<>(){}[\],;:]+@[^\s@"'<>(){}[\],;:]+\.[a-z]{2,}/gi, '[email]')

// ── Claves, códigos y fechas ─────────────────────────────────────────────────────────────────────────

export const codigoValido = (c: unknown): c is string => typeof c === 'string' && /^[0-9a-f]{12}$/.test(c)
export const keyValida = (k: unknown): k is string => typeof k === 'string' && /^[a-z0-9][a-z0-9_-]{0,39}$/i.test(k)

// Una fecha con zona («2026-11-12T20:00:00+01:00» o «…Z»): sin ella, la hora sería ambigua
export const isoConZona = (s: string) => /(Z|[+-]\d{2}:?\d{2})$/.test(s) && !Number.isNaN(Date.parse(s))

// El rango de GET /api/leads/recuento: `desde` y `hasta` en ISO con zona o AAAA-MM-DD (medianoche UTC). Sin `hasta`,
// ahora; sin `desde`, 24 h antes de `hasta`. Como mucho un año. Devuelve el rango o el error para el 400.
export function rangoFechas(desde: string | null | undefined, hasta: string | null | undefined, ahora = new Date()):
  { desde: Date; hasta: Date } | { error: string } {
  const leer = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) ? new Date(`${s}T00:00:00Z`) : isoConZona(s) ? new Date(s) : null
  const h = hasta?.trim() ? leer(hasta.trim()) : ahora
  if (!h || Number.isNaN(h.getTime())) return { error: 'hasta tiene que ser AAAA-MM-DD o ISO con zona' }
  const d = desde?.trim() ? leer(desde.trim()) : new Date(h.getTime() - 24 * 3600_000)
  if (!d || Number.isNaN(d.getTime())) return { error: 'desde tiene que ser AAAA-MM-DD o ISO con zona' }
  if (d >= h) return { error: 'desde tiene que ir antes que hasta' }
  if (h.getTime() - d.getTime() > 366 * 24 * 3600_000) return { error: 'el rango no puede pasar de un año' }
  return { desde: d, hasta: h }
}

// ── Textos con variaciones ───────────────────────────────────────────────────────────────────────────

// Una variación estable por semilla (el id del comentario o del mensaje): FNV-1a. Así un reintento dice lo mismo
// y dos comentarios seguidos casi nunca dicen lo mismo, que Instagram no lo vea como spam.
export function elegir<T>(opciones: T[], semilla: string): T {
  let h = 0x811c9dc5
  for (let i = 0; i < semilla.length; i++) { h ^= semilla.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0 }
  return opciones[h % opciones.length]
}

export const rellenar = (t: string, vars: Record<string, string>) => t.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? '')

export type Textos = {
  publica: string[]
  // Decisión 5-nov-2026: los DMs como en su cuenta personal. La respuesta privada al comentario lleva UN botón
  // (oferta + oferta_boton); al tocarlo, pedir_email («¿a qué correo te lo mando?»). Un solo texto por paso.
  oferta: string
  oferta_boton: string
  // La entrega: el texto y un botón de enlace a la guía (entrega_boton), sin la URL en el texto ni la BAJA (5-nov)
  entrega_boton: string
  pedir_email: string[]
  email_no_valido: string
  recordar_email: string
  entrega: string[]
  entrega_conocido: string[]
  entrega_sin_lista: string[]
  baja: string
  // Los votos (4-nov-2026, la presentación de la dupla: «comenta CRISIS o BAJITO»): PALABRA → respuestas públicas.
  // Quien comenta la palabra sola recibe una de ellas en público (al azar estable por comentario) y nada por DM.
  // Ninguna palabra de voto puede ser la de un magnet: si lo fuera, manda el magnet.
  votos: Record<string, string[]>
}

// Los textos de la cuenta, con su marca (de qué son las «cosas» que se le mandarán) y su firma (cómo se presenta el
// bot; sin firma, no se presenta). 
// La respuesta privada a un comentario lleva el texto de la oferta y UN botón (postback «magnet:<key>»). Los {titulo}, {url} y {privacidad} los pone rellenar().
// Desde el 5-nov-2026 la página de privacidad NO se manda por DM (parecía el lead magnet); vive en la web.
export function textosPorDefecto({ marca, firma }: { marca?: string; firma?: string }): Textos {
  const de = marca?.trim() || 'esta cuenta'
  const f = firma?.trim()
  // La BAJA va en la entrega; la privacidad, en la web (/privacidad), no en el chat (decisión 5-nov-2026). Dar el
  // es el consentimiento que se apunta en leads.consentimiento_at.
  return {
    publica: [
      '¡Te lo he mandado por DM! 📩',
      'Hecho, mira tus mensajes.',
      'Enviado. Lo tienes en privado 👀',
      'Listo, te escribo por DM.',
      'Ya te lo he pasado por mensaje.',
    ],
    oferta: `${f ? `Hola, soy ${f}. ` : 'Hola, '}he visto tu comentario en el vídeo.\n\nToca aquí abajo y te lo mando.`,
    oferta_boton: 'Mándamelo',
    pedir_email: ['¿A qué correo te lo mando?'],
    email_no_valido: 'Ese email no me cuadra. ¿Me lo escribes otra vez? Algo como nombre@correo.com',
    recordar_email: 'Para mandarte la guía necesito tu email (algo como nombre@correo.com). Si no la quieres, no pasa nada.',
    entrega: ['Aquí la tienes.'],
    // A quien ya nos dio el email: la guía directa, sin volver a pedirlo
    entrega_conocido: ['Aquí la tienes otra vez.'],
    // A quien se dio de baja y vuelve a pedir una guía: la guía y nada más (no se le vuelve a apuntar)
    entrega_sin_lista: ['Aquí la tienes.'],
    entrega_boton: 'Guardar guía',
    baja: 'Hecho: te he dado de baja y no te mandaremos nada más. Si algún día quieres otra guía, comenta su palabra y te la paso.',
    votos: {},
  }
}

// El voto de un comentario: la palabra sola (o con un número detrás, como las de los magnets) de uno de los votos de
// la cuenta, con sus respuestas. «CRISIS», «crisis!» sí; «menuda crisis» no.
export function votoDe(votos: Record<string, string[]> | null | undefined, texto: string | null | undefined): { palabra: string; respuestas: string[] } | null {
  for (const [palabra, respuestas] of Object.entries(votos ?? {})) {
    if (respuestas?.length && palabraSola(texto, palabra) !== false) return { palabra: normalizarPalabra(palabra), respuestas }
  }
  return null
}

// Los textos que cambia la cuenta (EMBUDO_TEXTOS, un JSON con algunas de las claves de Textos) sobre los de por
// defecto. Una lista vacía o de otro tipo no vale y se queda la de por defecto: el bot nunca se queda sin texto.
// Una cadena suelta donde va una lista cuenta como una lista de una.
export function mezclarTextos(base: Textos, extra: unknown): Textos {
  if (!extra || typeof extra !== 'object' || Array.isArray(extra)) return base
  const salida: Record<string, unknown> = { ...base }
  for (const [k, v] of Object.entries(extra as Record<string, unknown>)) {
    if (!(k in base)) continue
    if (k === 'votos') {
      // un objeto PALABRA → lista; las palabras sin una lista de textos válida no entran
      if (v && typeof v === 'object' && !Array.isArray(v)) {
        const votos: Record<string, string[]> = {}
        for (const [p, l] of Object.entries(v as Record<string, unknown>)) {
          const lista = typeof l === 'string' ? [l] : Array.isArray(l) ? l : null
          if (normalizarPalabra(p) && lista && lista.length && lista.every(x => typeof x === 'string' && x.trim())) votos[p] = lista as string[]
        }
        ;(salida as Record<string, unknown>).votos = votos
      }
      continue
    }
    const esLista = Array.isArray((base as Record<string, unknown>)[k])
    if (esLista) {
      const lista = typeof v === 'string' ? [v] : Array.isArray(v) ? v : null
      if (lista && lista.length && lista.every(x => typeof x === 'string' && x.trim())) salida[k] = lista as string[]
    } else if (typeof v === 'string' && v.trim()) salida[k] = v
  }
  return salida as Textos
}

// ── Los textos de cada vídeo ─────────────────────────────────────────────────────────────────────────

// decisión 4-nov-2026: «cada vídeo tiene que llevar sus respuestas… con el toque del jubilado X, uno personalizado en cada
// vídeo; tres o cuatro tipos que se van alternando». La fábrica los escribe con el magnet (motor/textos_video.py) y
// los manda en POST /api/recursos (`textos`, la columna recursos.textos). Solo estas cuatro claves: lo demás (el email
// mal escrito, la baja, los votos) es de la cuenta. Para ese recurso, el bot usa primero los suyos, si no los de la
// cuenta (EMBUDO_TEXTOS) y si no los genéricos.
export const CLAVES_TEXTOS_VIDEO = ['publica', 'pedir_email', 'entrega', 'entrega_conocido'] as const
export type ClaveTextoVideo = (typeof CLAVES_TEXTOS_VIDEO)[number]
export type TextosVideo = Partial<Record<ClaveTextoVideo, string[]>>

// Los máximos: la pública cabe holgada en un comentario; el DM, en un mensaje de Instagram (1000)
const LARGO_PUBLICA = 300
const LARGO_DM = 1000
const MAX_VARIACIONES = 8

// Lo que le falta a una variación de esa clave: los mismos marcadores que comprueba motor/embudo_textos.py. El aviso
// antes del email (para qué se guarda, la BAJA y la privacidad) y, al entregar, el enlace con la BAJA y la privacidad.
function fallosDe(clave: ClaveTextoVideo, s: string): string[] {
  const f: string[] = []
  if (clave === 'publica') {
    if (s.length > LARGO_PUBLICA) f.push(`más de ${LARGO_PUBLICA} caracteres`)
    return f
  }
  if (s.length > LARGO_DM) f.push(`más de ${LARGO_DM} caracteres`)
  return f
}

// Valida los textos de un vídeo tal como llegan a POST /api/recursos. null o undefined: sin textos propios (los de la
// cuenta). Si algo no vale, la lista de errores (y no se guarda nada): solo las cuatro claves, cada una una lista de
// 1 a 8 textos no vacíos, con sus marcadores y sus largos.
export function validarTextosVideo(v: unknown): { textos: TextosVideo | null; errores: string[] } {
  if (v === null || v === undefined) return { textos: null, errores: [] }
  if (typeof v !== 'object' || Array.isArray(v)) return { textos: null, errores: ['textos tiene que ser un objeto'] }
  const errores: string[] = []
  const textos: TextosVideo = {}
  for (const [k, lista] of Object.entries(v as Record<string, unknown>)) {
    if (!(CLAVES_TEXTOS_VIDEO as readonly string[]).includes(k)) {
      errores.push(`textos.${k}: no es una clave de los textos de un vídeo (${CLAVES_TEXTOS_VIDEO.join(', ')})`)
      continue
    }
    if (!Array.isArray(lista) || !lista.length || lista.length > MAX_VARIACIONES) {
      errores.push(`textos.${k}: tiene que ser una lista de 1 a ${MAX_VARIACIONES} textos`)
      continue
    }
    lista.forEach((s, i) => {
      if (typeof s !== 'string' || !s.trim()) errores.push(`textos.${k}[${i}]: vacío o no es texto`)
      else for (const f of fallosDe(k as ClaveTextoVideo, s)) errores.push(`textos.${k}[${i}]: ${f}`)
    })
    textos[k as ClaveTextoVideo] = lista as string[]
  }
  if (errores.length) return { textos: null, errores }
  return { textos: Object.keys(textos).length ? textos : null, errores: [] }
}

// Los textos para un recurso: los suyos encima de los de la cuenta. Lo de la base se vuelve a mirar clave a clave
// (una lista que no pase sus marcadores se queda con la de la cuenta): el bot nunca manda un DM sin aviso ni BAJA.
export function textosDelRecurso(cuenta: Textos, propios: unknown): Textos {
  if (!propios || typeof propios !== 'object' || Array.isArray(propios)) return cuenta
  const salida: Textos = { ...cuenta }
  // Por vídeo solo cambia la respuesta pública (la ve todo el mundo). Los DMs son privados: un solo texto por paso,
  // el de la cuenta (decisión 5-nov-2026). Las demás claves se siguen aceptando en /api/recursos, pero no se usan.
  for (const k of ['publica'] as const) {
    const lista = (propios as Record<string, unknown>)[k]
    if (Array.isArray(lista) && lista.length && lista.every(s => typeof s === 'string' && s.trim() && !fallosDe(k, s).length)) {
      salida[k] = lista as string[]
    }
  }
  return salida
}
