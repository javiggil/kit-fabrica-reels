#!/usr/bin/env node
// Puerta automática del magnet y del caption de un vídeo (común a todas las cuentas). Sin OK humano: si esto no da exit 0, el
// magnet no se publica y el vídeo se aplaza.
//
// Uso: node verificar-magnet.mjs <magnet.md> <guion.md> [caption.txt] [--palabra X] [--key vidNN]
//                                [--codigo 12hex] [--aviso "<aviso_legal>"] [--prohibidas '["compra", …]']
//                                [--min-graficos N] [--nombres-prohibidos '{"X": "el vecino"}']
//                                [--portada "<texto de la portada>"] [--json]
//   --palabra: la del proyecto, que manda sobre la ficha.
//   --aviso: el aviso_legal de cuenta.yaml; el caption lo lleva tal cual y la sección «## Aviso» del magnet, cada frase.
//   --prohibidas: las de cuenta.yaml (JSON); palabra o expresión entera, sin distinguir tildes ni mayúsculas.
//   --min-graficos: cuántos bloques ```grafico tiene que llevar como mínimo (contenido.py pone 2; por defecto 0).
//     Cada bloque se valida con la misma regla que pinta la web (embudo/modulo/graficos.ts): JSON, tipo, datos
//     numéricos y fuente con url; y la url de su fuente tiene que estar citada en el texto del magnet.
//   --nombres-prohibidos: los de cuenta.yaml (cuenta.nombres_prohibidos: {nombre: cómo se le llama} o lista). Decisión
//     4-nov-2026: un personaje con nombre público nunca se llama por su nombre interno. Falla (doctrina) si el magnet
//     (título, descripción, texto y cada cadena de sus gráficos), el caption o la portada llaman así a un personaje.
//     La regla es la misma que motor/cuenta.py → nombres_prohibidos_en (ver nombresProhibidosEn abajo).
//   --portada: el texto de la portada (lo escribe el prompt del caption); solo se mira lo de los nombres.
// Exit 0 pasa · 1 formato · 2 palabra que no casa · 3 contenido (secciones, cifras, fuentes, hoja) ·
//      4 doctrina (palabras prohibidas, aviso legal) · 5 uso.
// Node nativo (22.18 o más, que lee .ts), sin dependencias.
import fs from 'node:fs'
import { leerGrafico } from '../embudo/modulo/graficos.ts'

const args = process.argv.slice(2)
const opcion = (n) => { const i = args.indexOf(n); if (i < 0) return null; const v = args[i + 1]; args.splice(i, 2); return v }
const json = args.includes('--json'); if (json) args.splice(args.indexOf('--json'), 1)
const palabraConfig = opcion('--palabra')
const minGraficos = Number(opcion('--min-graficos') ?? 0)
const keyEsperada = opcion('--key')
const codigoEsperado = opcion('--codigo')
const avisoLegal = opcion('--aviso') || 'Personajes inventados. No es asesoramiento financiero.'
const textoPortada = opcion('--portada')
let nombresProhibidos = {}
const nombresArg = opcion('--nombres-prohibidos')
if (nombresArg) {
  try {
    const v = JSON.parse(nombresArg)
    nombresProhibidos = Array.isArray(v) ? Object.fromEntries(v.map((n) => [n, null])) : (v || {})
  } catch { console.error('--nombres-prohibidos no es JSON'); process.exit(5) }
}
let listaProhibidas = ['compra', 'vende', 'invierte en', 'deberías', 'te recomiendo', 'es momento']
const prohibidasArg = opcion('--prohibidas')
if (prohibidasArg) {
  try { listaProhibidas = JSON.parse(prohibidasArg) } catch { console.error('--prohibidas no es JSON'); process.exit(5) }
}
const [rutaMagnet, rutaGuion, rutaCaption] = args
if (!rutaMagnet || !rutaGuion) {
  console.error('Uso: node verificar-magnet.mjs <magnet.md> <guion.md> [caption.txt] [--palabra X] [--key vidNN] [--codigo hex] [--json]')
  process.exit(5)
}

const fallos = []   // {tipo: formato|palabra|contenido|doctrina, detalle}
const avisos = []
const falla = (tipo, detalle) => fallos.push({ tipo, detalle })

// La misma normalización que la web: mayúsculas, sin tildes, sin puntuación ni espacios de más (MILLÓN == MILLON)
export const normalizar = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '')
  .toUpperCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').replace(/\s+/g, ' ').trim()
const sinTildes = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

// ── La ficha del guion ────────────────────────────────────────────────────────────────────────────────
function leerFicha(md) {
  const lineas = md.split('\n')
  let ini = lineas.findIndex((l) => /^##\s+Ficha/i.test(l))
  if (ini < 0) ini = 0
  let fin = lineas.findIndex((l, i) => i > ini && /^##\s+/.test(l))
  if (fin < 0) fin = lineas.length
  const ficha = lineas.slice(ini, fin)
  const texto = ficha.join('\n')
  const palabra = (texto.match(/\*\*Palabra de COMENTA:\*\*\s*([A-ZÁÉÍÓÚÜÑ0-9]+)/) || [])[1] || null
  const titulo = (texto.match(/\*\*Lead magnet:\*\*\s*«([^»]+)»/) || [])[1] || null
  const indice = []
  const iLead = ficha.findIndex((l) => /\*\*Lead magnet:\*\*/.test(l))
  if (iLead >= 0) {
    for (let i = iLead + 1; i < ficha.length; i++) {
      const m = ficha[i].match(/^\s+(\d+)\.\s+(.*)$/)
      if (m) indice.push({ n: Number(m[1]), texto: m[2].trim() })
      else if (/^- \*\*/.test(ficha[i])) break
    }
  }
  const promesa = (texto.match(/\*\*(?:Lo que promete el comenta|Qué promete el COMENTA)[^*]*\*\*\s*(.*)/i) || [])[1] || null
  // las URLs del bloque de fuentes (la línea «Fuentes» y sus sublíneas)
  const urls = new Set()
  const iF = ficha.findIndex((l) => /^- \*\*Fuentes/i.test(l))
  if (iF >= 0) {
    for (let i = iF; i < ficha.length; i++) {
      if (i > iF && /^- \*\*/.test(ficha[i])) break
      for (const u of ficha[i].match(/https?:\/\/[^\s)»>,]+/g) || []) urls.add(u.replace(/[.;:)\]]+$/, ''))
    }
  }
  return { palabra, titulo, indice, promesa, urls: [...urls] }
}

// ── El magnet ─────────────────────────────────────────────────────────────────────────────────────────
function partirFrontmatter(md) {
  const m = md.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/)
  if (!m) return { fm: null, cuerpo: md }
  const fm = {}
  for (const l of m[1].split('\n')) {
    const k = l.match(/^([a-z_]+):\s*(.*)$/i)
    if (k) fm[k[1]] = escalarYaml(k[2])
  }
  return { fm, cuerpo: m[2] }
}

// el valor como lo lee YAML (y como lo lee web.py antes de mandarlo a la web): comillas dobles con sus escapes,
// simples con '' → ', y sin comillas sin el comentario « #…» del final
function escalarYaml(valor) {
  const v = valor.trim()
  if (v.length >= 2 && v[0] === '"' && v.at(-1) === '"') {
    try { return JSON.parse(v) } catch { return v.slice(1, -1).replace(/\\(.)/g, '$1') }
  }
  if (v.length >= 2 && v[0] === "'" && v.at(-1) === "'") return v.slice(1, -1).replace(/''/g, "'")
  return v.replace(/\s+#.*$/, '')
}

function secciones(cuerpo) {
  const out = [{ titulo: '', lineas: [] }]
  for (const l of cuerpo.split('\n')) {
    if (/^## /.test(l)) out.push({ titulo: l.slice(3).trim(), lineas: [] })
    else out[out.length - 1].lineas.push(l)
  }
  return out
}

const quitarEnlaces = (t) => t.replace(/\[([^\]]*)\]\((https?:[^)\s]+)\)/g, ' ').replace(/https?:\/\/\S+/g, ' ')
const tieneEnlace = (t) => /\[[^\]]+\]\(https?:\/\/[^)\s]+\)/.test(t)
const esEjemplo = (t) => /\bejemplo|inventad|ilustrativ|supuest[oa]s?\b/i.test(t)
const RE_CIFRA = [
  /\d+(?:[.,]\d+)?\s*(?:%|por ?ciento|€|euros?\b|\$|dólares|libras|£)/i,
  /[€$£]\s*\d/,
  /\b\d{1,3}(?:\.\d{3})+(?:,\d+)?\b/,
  /\b\d+,\d+\b/,
  /\b\d{2,}\b/,
]
const tieneCifra = (t) => { const s = quitarEnlaces(t).replace(/\*+/g, ''); return RE_CIFRA.some((r) => r.test(s)) }

// Bloques de una sección: párrafos, cada punto de lista y cada fila de tabla (con el párrafo que la presenta)
function bloques(lineas) {
  const out = []
  let parrafo = []
  let previo = ''        // el último párrafo, que presenta a la tabla que venga detrás
  const cerrar = () => { if (parrafo.length) { const t = parrafo.join(' '); out.push({ tipo: 'p', texto: t }); previo = t; parrafo = [] } }
  for (const l of lineas) {
    if (!l.trim()) { cerrar(); continue }
    if (/^#{1,6}\s/.test(l)) { cerrar(); continue }
    if (/^\s*\|/.test(l)) {
      cerrar()
      if (/^\s*\|[\s:|-]+\|\s*$/.test(l)) continue                  // separador
      out.push({ tipo: 'fila', texto: l, previo })
      continue
    }
    if (/^\s*[-*·]\s+/.test(l)) { cerrar(); out.push({ tipo: 'li', texto: l }); continue }
    if (out.length && out[out.length - 1].tipo === 'li' && /^\s{2,}\S/.test(l) && !parrafo.length) { out[out.length - 1].texto += ' ' + l.trim(); continue }
    parrafo.push(l.trim())
  }
  cerrar()
  return out
}

// cada prohibida, entera y sin tildes: «debería» casa con «deberia» y «Debería», no con «deberían»
const escapar = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const PROHIBIDAS = listaProhibidas.map((p) => [
  new RegExp(`(^|[^\\p{L}\\p{N}])${escapar(sinTildes(p)).replace(/\s+/g, '\\s+')}(?=$|[^\\p{L}\\p{N}])`, 'iu'), `«${p}»`])
const prohibidasEn = (t) => PROHIBIDAS.filter(([r]) => r.test(sinTildes(quitarEnlaces(t)))).map(([, n]) => n)

// Los nombres que el público no lee: la palabra suelta, con sus mayúsculas, fuera de URLs y de donde esa palabra es
// otra cosa (siglo X, Generación X, rayos X, la red social X, Alfonso X, «IX-X»). «×» no es X; «Windows XP», tampoco.
// La MISMA regla que motor/cuenta.py → nombres_prohibidos_en (si cambia una, cambia la otra).
const RE_URL = /https?:\/\/\S+|www\.\S+/g
const RE_ENLACE_RED_X = /\[[^\]]*\]\(https?:\/\/(?:www\.)?(?:x|twitter)\.com\b[^)]*\)/gi
const RE_ANTES_LIBRE = /(?:\bsiglos?|\bgeneraci[oó]n|\brayos|\bred social|\bAlfonso|\bFernando|\bCarlos|\bLuis|\bP[ií]o|\bLe[oó]n|\bJuan|\bGregorio|\bBenedicto|\bClemente|\bcap[ií]tulo|\btomo|\bvolumen|\bMalcolm|\bTwitter)\s*[(/]?\s*$/i
const RE_ROMANO_ANTES = /\b[IVXLCDM]+\s*(?:[-–,]|\by)\s*$/
const RE_DESPUES_LIBRE = /^\s*(?:\(\s*(?:antes|ex|anteriormente)?\s*Twitter|[-–]\s*[IVXLCDM]+\b)/i
export function nombresProhibidosEn(texto, nombres) {
  const t = String(texto || '').replace(RE_ENLACE_RED_X, ' ').replace(RE_URL, ' ')
  const hits = []
  for (const nombre of Object.keys(nombres || {})) {
    const re = new RegExp(`(?<![\\p{L}\\p{N}_/.@#-])${escapar(nombre)}(?![\\p{L}\\p{N}_/-])`, 'gu')
    for (const m of t.matchAll(re)) {
      const antes = t.slice(Math.max(0, m.index - 40), m.index), despues = t.slice(m.index + nombre.length, m.index + nombre.length + 40)
      if (RE_ANTES_LIBRE.test(antes) || RE_ROMANO_ANTES.test(antes) || RE_DESPUES_LIBRE.test(despues)) continue
      hits.push([nombre, (antes.slice(-30) + nombre + despues.slice(0, 30)).replace(/\s+/g, ' ').trim()])
    }
  }
  return hits
}
const fallaNombres = (que, texto) => {
  for (const [n, trozo] of nombresProhibidosEn(texto, nombresProhibidos)) {
    const pub = nombresProhibidos[n]
    falla('doctrina', `${que} llama «${n}» a un personaje${pub ? ` (en lo publicado es «${pub}», con su gramática: «al…», «del…», «su…»)` : ''}: «…${trozo}…»`)
  }
}
// todas las cadenas de un gráfico (título, nota, etiquetas, series, columnas, filas, textos de fuente), menos las url
// y el texto de una fuente que es un post de la red social X
function cadenasGrafico(v, out = []) {
  if (typeof v === 'string') out.push(v)
  else if (Array.isArray(v)) v.forEach((x) => cadenasGrafico(x, out))
  else if (v && typeof v === 'object') {
    const deRedX = typeof v.url === 'string' && /^https?:\/\/(www\.)?(x|twitter)\.com\b/i.test(v.url)
    for (const [k, x] of Object.entries(v)) if (k !== 'url' && k !== 'tipo' && !(deRedX && k === 'texto')) cadenasGrafico(x, out)
  }
  return out
}

const palabrasDe = (t) => new Set(sinTildes(t).replace(/[^a-z0-9ñ\s]/g, ' ').split(/\s+/).filter((w) => w.length >= 5))

// Los bloques ```grafico fuera del texto: se validan aparte y su sitio queda en blanco (sus números ya llevan su fuente
// dentro). Devuelve el cuerpo sin ellos y la lista [{crudo, linea, seccion}].
function sacarGraficos(cuerpo) {
  const lineas = cuerpo.split('\n'), fuera = [], graficos = []
  let seccion = '', bloque = null
  lineas.forEach((l, i) => {
    if (bloque) {
      if (/^\s{0,3}```\s*$/.test(l)) { graficos.push(bloque); bloque = null; fuera.push('') } else { bloque.lineas.push(l); fuera.push('') }
      return
    }
    if (/^## /.test(l)) seccion = l.slice(3).trim()
    if (/^\s{0,3}```\s*gr[aá]fico\s*$/i.test(l)) { bloque = { lineas: [], linea: i + 1, seccion }; fuera.push(''); return }
    fuera.push(l)
  })
  if (bloque) { bloque.sinCerrar = true; graficos.push(bloque) }
  return { cuerpo: fuera.join('\n'), graficos: graficos.map((g) => ({ ...g, crudo: g.lineas.join('\n') })) }
}

let nGraficos = 0

function verificarGraficos(graficos, cuerpoSin) {
  const norm = (u) => u.replace(/^https?:\/\/(www\.)?/, '').replace(/[/#?]+$/, '').toLowerCase()
  const citadas = new Set((cuerpoSin.match(/https?:\/\/[^\s)\]]+/g) || []).map(norm))
  graficos.forEach((g, i) => {
    const donde = `el gráfico ${i + 1} (línea ${g.linea}${g.seccion ? `, «${g.seccion.slice(0, 40)}»` : ', la intro'})`
    if (g.sinCerrar) { falla('formato', `${donde} no se cierra con \`\`\``); return }
    if (/^(fuentes|aviso)\b/i.test(g.seccion)) falla('formato', `${donde} está en «${g.seccion}»: los gráficos van en los apartados`)
    const l = leerGrafico(g.crudo)
    if (!l.ok) { falla('formato', `${donde}: ${l.error}`); return }
    nGraficos++
    for (const f of l.grafico.fuentes) {
      if (!citadas.has(norm(f.url))) falla('contenido', `${donde} «${l.grafico.titulo.slice(0, 50)}»: su fuente ${f.url} no está citada en el texto del magnet (usa las fuentes ya citadas)`)
    }
    for (const p of prohibidasEn(g.crudo)) falla('doctrina', `${donde} dice ${p}`)
    try { fallaNombres(donde, cadenasGrafico(JSON.parse(g.crudo)).join('\n')) } catch { /* el JSON ya lo valida leerGrafico */ }
  })
  if (nGraficos < minGraficos) falla('contenido', `lleva ${nGraficos} gráficos válidos y hacen falta al menos ${minGraficos} (bloques \`\`\`grafico)`)
  if (graficos.length > 6) avisos.push(`lleva ${graficos.length} gráficos (mejor 2-4)`)
}

function verificarMagnet(md, ficha, palabraEsperada) {
  const partes = partirFrontmatter(md)
  const fm = partes.fm
  const { cuerpo, graficos } = sacarGraficos(partes.cuerpo)
  if (!fm) { falla('formato', 'sin frontmatter (--- … ---) al principio'); return }
  for (const k of ['title', 'description', 'key', 'palabra', 'codigo', 'video', 'fecha']) if (!fm[k]) falla('formato', `frontmatter sin «${k}»`)
  if (fm.key && !/^vid\d{2,3}$/.test(fm.key)) falla('formato', `key «${fm.key}» no es vid<NN>`)
  if (keyEsperada && fm.key !== keyEsperada) falla('formato', `key «${fm.key}» y se esperaba «${keyEsperada}»`)
  if (fm.codigo && !/^[0-9a-f]{12}$/.test(fm.codigo)) falla('formato', `codigo «${fm.codigo}» no son 12 hex`)
  if (codigoEsperado && fm.codigo !== codigoEsperado) falla('formato', 'el código del frontmatter no es el del manifiesto')
  if (fm.fecha && !/^\d{4}-\d{2}-\d{2}$/.test(fm.fecha)) falla('formato', `fecha «${fm.fecha}» no es AAAA-MM-DD`)
  if (fm.palabra && normalizar(fm.palabra) !== normalizar(palabraEsperada)) falla('palabra', `palabra del magnet «${fm.palabra}» ≠ «${palabraEsperada}»`)
  // el title sale tal cual en /guia y en el DM: ni barras ni comillas sobrantes de un escape mal hecho
  if (fm.title && (/\\/.test(fm.title) || /^(["']).*\1$/.test(fm.title))) falla('formato', `title «${fm.title}» con barras o comillas sobrantes`)
  if (fm.title && ficha.titulo && normalizar(fm.title) !== normalizar(ficha.titulo)) avisos.push(`el title no es el título de la ficha («${ficha.titulo}»)`)
  if (fm.description && (fm.description.length < 80 || fm.description.length > 260)) avisos.push(`description de ${fm.description.length} caracteres (mejor 140-220)`)

  if (/^# /m.test(cuerpo)) falla('formato', 'lleva un # H1 (el título va en el frontmatter)')
  if (/<[a-z][^>]*>/i.test(cuerpo)) falla('formato', 'lleva HTML')
  if (/^\s*\d+\.\s/m.test(cuerpo)) falla('formato', 'lleva listas numeradas «1.» (la web no las pinta: usar «- »)')
  if (/^>/m.test(cuerpo)) falla('formato', 'lleva citas «>»')
  if (/```/.test(cuerpo)) falla('formato', 'lleva bloques de código (el único bloque que vale es ```grafico)')
  verificarGraficos(graficos, cuerpo)
  if (/!\[/.test(cuerpo)) falla('formato', 'lleva imágenes')
  if (fm.codigo && cuerpo.includes(fm.codigo)) falla('formato', 'el código aparece en el cuerpo')

  const secs = secciones(cuerpo)
  const numeradas = secs.filter((s) => /^\d+\.\s/.test(s.titulo))
  const n = ficha.indice.length
  if (!n) falla('contenido', 'la ficha no trae índice del lead magnet')
  if (numeradas.length !== n) falla('contenido', `${numeradas.length} secciones numeradas y el índice tiene ${n} puntos`)
  numeradas.forEach((s, i) => {
    const num = Number(s.titulo.match(/^(\d+)\./)[1])
    if (num !== i + 1) falla('contenido', `la sección «${s.titulo}» está en el puesto ${i + 1}`)
    const palabras = s.lineas.join(' ').split(/\s+/).filter(Boolean).length
    if (palabras < 50) falla('contenido', `la sección ${num} tiene ${palabras} palabras (amplía, nunca recorta)`)
    else if (palabras < 100) avisos.push(`la sección ${num} tiene solo ${palabras} palabras`)
    const punto = ficha.indice[num - 1]
    if (punto) {
      const a = palabrasDe(s.titulo + ' ' + s.lineas.slice(0, 6).join(' ')), b = palabrasDe(punto.texto)
      if (![...b].some((w) => a.has(w))) avisos.push(`la sección ${num} no comparte palabras con el punto ${num} del índice («${punto.texto.slice(0, 60)}»)`)
      // la hoja: tabla con la fórmula
      if (/\bhoja\b|plantilla|para la tuya|tu propia cuenta/i.test(punto.texto)) {
        const t = s.lineas.join('\n')
        if (!/^\s*\|[\s:|-]+\|\s*$/m.test(t)) falla('contenido', `el punto ${num} promete una hoja y no hay tabla`)
        else if (!/^\s*\|.*(=|×).*\|/m.test(t)) falla('contenido', `la hoja del punto ${num} no lleva la fórmula (= … ×)`)
      }
    }
  })

  const fuentes = secs.find((s) => /^fuentes\b/i.test(s.titulo))
  if (!fuentes) falla('contenido', 'falta la sección «## Fuentes»')
  else if (!tieneEnlace(fuentes.lineas.join('\n'))) falla('contenido', 'la sección Fuentes no tiene enlaces')
  const aviso = secs.find((s) => /^aviso\b/i.test(s.titulo))
  const textoAviso = aviso ? aviso.lineas.join(' ') : ''
  if (!aviso) falla('doctrina', 'falta la sección «## Aviso»')
  else {
    // cada frase del aviso legal de la cuenta, tal cual (sin distinguir mayúsculas)
    for (const frase of avisoLegal.split(/(?<=[.!?])\s+/).map((s) => s.trim()).filter(Boolean)) {
      if (!textoAviso.toLowerCase().includes(frase.toLowerCase())) falla('doctrina', `el aviso no dice «${frase}»`)
    }
  }

  // todas las URLs de la ficha están en el magnet (nunca recorta)
  const norm = (u) => u.replace(/^https?:\/\/(www\.)?/, '').replace(/\/+$/, '').toLowerCase()
  const enMagnet = new Set((cuerpo.match(/https?:\/\/[^\s)\]]+/g) || []).map(norm))
  for (const u of ficha.urls) if (!enMagnet.has(norm(u))) falla('contenido', `falta la fuente de la ficha ${u}`)

  // cada cifra con su enlace en el mismo bloque
  for (const s of secs) {
    if (/^(fuentes|aviso)\b/i.test(s.titulo)) continue
    for (const b of bloques(s.lineas)) {
      if (!tieneCifra(b.texto)) continue
      if (tieneEnlace(b.texto) || esEjemplo(b.texto)) continue
      if (b.tipo === 'fila' && (tieneEnlace(b.previo) || esEjemplo(b.previo))) continue
      const donde = s.titulo ? `«${s.titulo.slice(0, 40)}»` : 'la intro'
      falla('contenido', `cifra sin fuente enlazada en ${donde}: «${quitarEnlaces(b.texto).replace(/\s+/g, ' ').trim().slice(0, 110)}»`)
    }
  }

  for (const p of prohibidasEn(cuerpo)) falla('doctrina', `el magnet dice ${p}`)
  fallaNombres('el título del magnet', fm.title)
  fallaNombres('la descripción del magnet', fm.description)
  fallaNombres('el magnet', cuerpo)
}

function verificarCaption(texto, palabraEsperada) {
  const lineas = texto.replace(/\r/g, '').split('\n')
  const primera = lineas[0] || ''
  const m = primera.match(/^Comenta\s+([^\s,.:;!?]+)/)
  if (!m) falla('palabra', 'la primera línea del caption no empieza por «Comenta PALABRA»')
  else if (normalizar(m[1]) !== normalizar(palabraEsperada)) falla('palabra', `el caption pide «${m[1]}» y la palabra es «${palabraEsperada}»`)
  if (primera.length > 125) avisos.push(`la primera línea del caption tiene ${primera.length} caracteres (se corta a ~125)`)
  if (!texto.includes(avisoLegal)) falla('doctrina', `el caption no lleva «${avisoLegal}»`)
  const hashtags = texto.match(/(^|\s)#[\p{L}\p{N}_]+/gu) || []
  if (hashtags.length) falla('formato', `el caption lleva ${hashtags.length} hashtags (van sin hashtags)`)
  if ([...texto].length > 2200) falla('formato', `el caption tiene ${[...texto].length} caracteres (máximo 2200 en Instagram)`)
  if (/https?:\/\//.test(texto)) falla('formato', 'el caption lleva una URL (en Instagram no se puede pulsar)')
  for (const p of prohibidasEn(texto)) falla('doctrina', `el caption dice ${p}`)
  fallaNombres('el caption', texto)
}

const guion = fs.readFileSync(rutaGuion, 'utf8')
const ficha = leerFicha(guion)
if (!ficha.palabra) falla('palabra', 'la ficha del guion no trae «Palabra de COMENTA»')
const palabra = palabraConfig || ficha.palabra
if (palabraConfig && ficha.palabra && normalizar(palabraConfig) !== normalizar(ficha.palabra)) {
  falla('palabra', `config.json dice «${palabraConfig}» y la ficha «${ficha.palabra}»`)
}
verificarMagnet(fs.readFileSync(rutaMagnet, 'utf8'), ficha, palabra)
if (rutaCaption) verificarCaption(fs.readFileSync(rutaCaption, 'utf8'), palabra)
if (textoPortada) fallaNombres('la portada (la escribe el caption)', textoPortada)
else avisos.push('sin caption: solo se ha verificado el magnet')

const tipos = new Set(fallos.map((f) => f.tipo))
const salida = tipos.has('palabra') ? 2 : tipos.has('formato') ? 1 : tipos.has('contenido') ? 3 : tipos.has('doctrina') ? 4 : 0
if (json) {
  console.log(JSON.stringify({ ok: salida === 0, salida, palabra, secciones_indice: ficha.indice.length, graficos: nGraficos, fallos, avisos }, null, 2))
} else {
  for (const f of fallos) console.log(`FALLO [${f.tipo}] ${f.detalle}`)
  for (const a of avisos) console.log(`aviso: ${a}`)
  console.log(salida === 0 ? `OK · ${palabra} · ${ficha.indice.length} puntos del índice · ${nGraficos} gráficos` : `NO PASA (exit ${salida})`)
}
process.exit(salida)
