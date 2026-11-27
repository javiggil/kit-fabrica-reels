// El markdown de las guías, partido en piezas de datos (sin React ni imports, para probarlo con pruebas/probar.mjs).
// Lo pinta Cuerpo.tsx, siempre como texto de React: nunca HTML crudo. Admite secciones, prosa, tablas, listas numeradas
// y citas, que las guías traen.
// Los enlaces solo pueden ser http(s): un [x](javascript:…) se queda en texto.
// Los bloques ```grafico (un JSON por bloque, graficos.ts) salen como piezas propias; lo de dentro de un bloque ``` no se
// lee nunca como markdown (ni «## », ni líneas en blanco).

export type Seccion = { titulo: string; cuerpo: string }

const VALLA = /^\s{0,3}```/

// Parte por «## »; el «# » del título se va; un «### » es un subtítulo en negrita dentro de su sección; las
// secciones sin cuerpo no salen. Dentro de un bloque ``` todo se queda tal cual.
export function secciones(md: string): Seccion[] {
  const salida: Seccion[] = []
  let actual: Seccion = { titulo: '', cuerpo: '' }
  let enValla = false
  for (const linea of md.replace(/\r\n?/g, '\n').split('\n')) {
    if (VALLA.test(linea)) enValla = !enValla
    if (enValla || VALLA.test(linea)) { actual.cuerpo += linea + '\n'; continue }
    if (linea.startsWith('## ')) {
      if (actual.cuerpo.trim()) salida.push({ titulo: actual.titulo, cuerpo: actual.cuerpo.trim() })
      actual = { titulo: linea.slice(3).trim(), cuerpo: '' }
    } else if (!linea.startsWith('# ')) actual.cuerpo += (linea.startsWith('### ') ? `**${linea.slice(4).trim()}**` : linea) + '\n'
  }
  if (actual.cuerpo.trim()) salida.push({ titulo: actual.titulo, cuerpo: actual.cuerpo.trim() })
  return salida
}

// ── Dentro de una línea: negritas, cursivas y enlaces ────────────────────────────────────────────────

export type Trozo =
  | { tipo: 'texto'; texto: string }
  | { tipo: 'negrita'; texto: string }
  | { tipo: 'cursiva'; texto: string }
  | { tipo: 'enlace'; texto: string; href: string }

export function enLinea(t: string): Trozo[] {
  const partes: Trozo[] = []
  const re = /\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|\*([^*]+)\*/g
  let ultimo = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(t))) {
    if (m.index > ultimo) partes.push({ tipo: 'texto', texto: t.slice(ultimo, m.index) })
    if (m[1]) partes.push({ tipo: 'negrita', texto: m[1] })
    else if (m[2]) partes.push({ tipo: 'enlace', texto: m[2], href: m[3] })
    else if (m[4]) partes.push({ tipo: 'cursiva', texto: m[4] })
    ultimo = re.lastIndex
  }
  if (ultimo < t.length) partes.push({ tipo: 'texto', texto: t.slice(ultimo) })
  return partes
}

// ── Los bloques de una sección (separados por una línea en blanco) ───────────────────────────────────

export type Bloque =
  | { tipo: 'tabla'; cabeza: string[]; filas: string[][] }
  | { tipo: 'numerada'; items: string[] }
  | { tipo: 'lista'; items: string[] }
  | { tipo: 'cita'; texto: string }
  | { tipo: 'parrafo'; texto: string }
  | { tipo: 'grafico'; crudo: string }       // el JSON de un ```grafico, sin validar (lo valida graficos.ts)
  | { tipo: 'codigo'; texto: string }        // cualquier otro bloque ```, como texto

const esTabla = (l: string[]) => l.length > 1 && l.every((x) => x.trim().startsWith('|'))
const esNumerada = (l: string[]) => l.every((x) => /^\s*\d+[.)]\s+/.test(x))
const esLista = (l: string[]) => l.every((x) => /^\s*[-·*]\s+/.test(x))
const esCita = (l: string[]) => l.every((x) => x.trim().startsWith('>'))
const celdas = (l: string) => l.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim())

// Los bloques ``` primero (pueden llevar líneas en blanco dentro); lo de entre medias, por líneas en blanco. Un bloque
// sin cerrar se lleva lo que queda de la sección.
export function bloques(cuerpo: string): Bloque[] {
  const salida: Bloque[] = []
  let texto: string[] = []
  let valla: { lenguaje: string; lineas: string[] } | null = null
  for (const linea of cuerpo.replace(/\r\n?/g, '\n').split('\n')) {
    if (valla) {
      if (/^\s{0,3}```\s*$/.test(linea)) { cerrarValla(valla, salida); valla = null } else valla.lineas.push(linea)
    } else if (VALLA.test(linea)) {
      bloquesDeTexto(texto.join('\n'), salida); texto = []
      valla = { lenguaje: linea.trim().replace(/^```/, '').trim().toLowerCase(), lineas: [] }
    } else texto.push(linea)
  }
  if (valla) cerrarValla(valla, salida)
  else bloquesDeTexto(texto.join('\n'), salida)
  return salida
}

function cerrarValla(v: { lenguaje: string; lineas: string[] }, salida: Bloque[]) {
  const t = v.lineas.join('\n').trim()
  if (v.lenguaje === 'grafico' || v.lenguaje === 'gráfico') salida.push({ tipo: 'grafico', crudo: t })
  else if (t) salida.push({ tipo: 'codigo', texto: t })
}

function bloquesDeTexto(cuerpo: string, salida: Bloque[]) {
  for (const b of cuerpo.split(/\n\s*\n/)) {
    const lineas = b.split('\n').filter((l) => l.trim())
    if (!lineas.length) continue
    if (esTabla(lineas)) {
      // Fuera la línea de guiones (|---|:--:|) que separa la cabecera
      const [cabeza, ...filas] = lineas.filter((l) => !/^\s*\|?\s*:?-{2,}/.test(l)).map(celdas)
      if (cabeza) salida.push({ tipo: 'tabla', cabeza, filas })
    } else if (esNumerada(lineas)) salida.push({ tipo: 'numerada', items: lineas.map((l) => l.replace(/^\s*\d+[.)]\s+/, '')) })
    else if (esLista(lineas)) salida.push({ tipo: 'lista', items: lineas.map((l) => l.replace(/^\s*[-·*]\s+/, '')) })
    else if (esCita(lineas)) salida.push({ tipo: 'cita', texto: lineas.map((l) => l.trim().replace(/^>\s?/, '')).join(' ') })
    else salida.push({ tipo: 'parrafo', texto: lineas.join(' ') })
  }
}
