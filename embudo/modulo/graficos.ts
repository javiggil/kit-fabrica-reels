// Los gráficos de las guías: los bloques ```grafico del markdown del magnet (un JSON por bloque), validados y
// convertidos en datos listos para pintar. Sin React ni imports: lo prueban pruebas/graficos.mjs y lo usa también la
// puerta de la fábrica (motor/verificar-magnet.mjs), así la regla es una sola. Lo pinta Grafico.tsx, en el servidor.
//
// El bloque (todo con comillas dobles, JSON de verdad):
//   ```grafico
//   {"tipo": "barras", "titulo": "Cuánto se lleva cada apartado", "unidad": "%",
//    "datos": [{"etiqueta": "Lo básico", "valor": 50, "hasta": 60}, {"etiqueta": "Caprichos", "valor": 20, "hasta": 35}],
//    "nota": "Tramos del plan, sobre el sueldo neto.",
//    "fuente": {"texto": "Ramit Sethi, 14-dic-2024", "url": "https://…"}}
//   ```
// Tipos:
//   barras    barras horizontales (etiquetas largas sin problema). datos, o series para agrupar. «hasta» pinta un tramo
//             (de valor a hasta) y «destacado» la pinta en el color de alarma
//   lineas    la evolución de una o varias series (datos = una serie; series = varias, con las mismas etiquetas)
//   quesitos  el reparto de un todo (2-8 trozos, valores ≥ 0); «resto: true» lo pinta en gris
//   comparar  2-4 columnas grandes, una al lado de la otra; con «relacion: true» y dos columnas dice cuántas veces es
//             una la otra
//   tabla     columnas + filas (textos o números), o datos (etiqueta y valor)
//   cifra     1-3 números grandes, como la pizarra de los vídeos
// fuente: {texto, url} o una lista de 1-4. La url, http(s). Nada de HTML: todo se pinta como texto.

export const TIPOS = ['barras', 'lineas', 'quesitos', 'comparar', 'tabla', 'cifra'] as const
export type TipoGrafico = (typeof TIPOS)[number]

export type Dato = { etiqueta: string; valor: number; hasta?: number; destacado?: boolean; resto?: boolean }
export type Serie = { nombre: string; datos: Dato[] }
export type Fuente = { texto: string; url: string }
export type Celda = string | number

export type Grafico = {
  tipo: TipoGrafico
  titulo: string
  unidad: string
  datos: Dato[]                // barras, quesitos, comparar, cifra, tabla de dos columnas (y lineas de una serie)
  series: Serie[]              // lineas y barras agrupadas (vacío si no hay)
  columnas: string[]           // tabla
  filas: Celda[][]             // tabla
  nota: string
  fuentes: Fuente[]
  relacion: boolean
}

export type Lectura = { ok: true; grafico: Grafico } | { ok: false; error: string }

// ── Validación ───────────────────────────────────────────────────────────────────────────────────────

class Malo extends Error {}
const malo = (m: string): never => { throw new Malo(m) }
const esObjeto = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)

function texto(v: unknown, campo: string, max: number, opcional = false): string {
  if (v === undefined || v === null || v === '') return opcional ? '' : malo(`falta «${campo}»`)
  if (typeof v !== 'string') return malo(`«${campo}» tiene que ser un texto`)
  const t = v.replace(/\s+/g, ' ').trim()
  if (!t && !opcional) malo(`«${campo}» está vacío`)
  if (t.length > max) malo(`«${campo}» pasa de ${max} caracteres`)
  return t
}

function numero(v: unknown, campo: string): number {
  if (typeof v !== 'number' || !Number.isFinite(v)) return malo(`«${campo}» tiene que ser un número (sin comillas, con punto decimal: 0.6, 1800)`)
  return v
}

function dato(v: unknown, donde: string): Dato {
  if (!esObjeto(v)) return malo(`${donde} no es un objeto {etiqueta, valor}`)
  const d: Dato = { etiqueta: texto(v.etiqueta, `${donde}.etiqueta`, 100), valor: numero(v.valor, `${donde}.valor`) }
  if (v.hasta !== undefined && v.hasta !== null) {
    d.hasta = numero(v.hasta, `${donde}.hasta`)
    if (d.hasta <= d.valor) malo(`${donde}: «hasta» tiene que ser mayor que «valor»`)
  }
  if (v.destacado === true) d.destacado = true
  if (v.resto === true) d.resto = true
  return d
}

function listaDatos(v: unknown, donde: string, min: number, max: number): Dato[] {
  if (!Array.isArray(v)) return malo(`«${donde}» tiene que ser una lista`)
  if (v.length < min) malo(`«${donde}» necesita al menos ${min} ${min === 1 ? 'dato' : 'datos'}`)
  if (v.length > max) malo(`«${donde}» pasa de ${max} datos`)
  return v.map((x, i) => dato(x, `${donde}[${i}]`))
}

function fuentes(v: unknown): Fuente[] {
  if (v === undefined || v === null) return malo('falta «fuente» ({texto, url})')
  const lista = Array.isArray(v) ? v : [v]
  if (!lista.length) malo('«fuente» está vacía')
  if (lista.length > 4) malo('«fuente» pasa de 4')
  return lista.map((f, i) => {
    const donde = lista.length > 1 ? `fuente[${i}]` : 'fuente'
    if (!esObjeto(f)) return malo(`«${donde}» tiene que ser {texto, url}`)
    const url = texto(f.url, `${donde}.url`, 500)
    if (!/^https?:\/\/[^\s<>"']+$/i.test(url)) malo(`«${donde}.url» no es una URL http(s)`)
    return { texto: texto(f.texto, `${donde}.texto`, 160), url }
  })
}

const mismasEtiquetas = (series: Serie[]) => series.every((s) =>
  s.datos.length === series[0].datos.length && s.datos.every((d, i) => d.etiqueta === series[0].datos[i].etiqueta))

export function leerGrafico(crudo: string): Lectura {
  try {
    let j: unknown
    try { j = JSON.parse(crudo) } catch (e) { return malo(`el JSON no es válido (${(e as Error).message.slice(0, 120)})`) }
    if (!esObjeto(j)) return malo('el bloque tiene que ser un objeto JSON {…}')
    const tipo = j.tipo as TipoGrafico
    if (!TIPOS.includes(tipo)) return malo(`tipo «${String(j.tipo)}» no existe (${TIPOS.join(', ')})`)
    const g: Grafico = {
      tipo, titulo: texto(j.titulo, 'titulo', 140), unidad: texto(j.unidad, 'unidad', 16, true), nota: texto(j.nota, 'nota', 500, true),
      fuentes: fuentes(j.fuente ?? j.fuentes), datos: [], series: [], columnas: [], filas: [], relacion: j.relacion === true,
    }
    if (Array.isArray(j.series)) {
      if (tipo !== 'lineas' && tipo !== 'barras') malo(`«series» solo vale en lineas y barras`)
      if (!j.series.length || j.series.length > 6) malo('«series» va de 1 a 6')
      g.series = j.series.map((s, i) => {
        if (!esObjeto(s)) return malo(`series[${i}] tiene que ser {nombre, datos}`)
        return { nombre: texto(s.nombre, `series[${i}].nombre`, 60), datos: listaDatos(s.datos, `series[${i}].datos`, tipo === 'lineas' ? 2 : 1, tipo === 'lineas' ? 120 : 20) }
      })
      if (!mismasEtiquetas(g.series)) malo('todas las series tienen que llevar las mismas etiquetas, en el mismo orden')
      if (g.series.some((s) => s.datos.some((d) => d.hasta !== undefined))) malo('«hasta» no vale dentro de series')
    }
    switch (tipo) {
      case 'barras':
        if (!g.series.length) g.datos = listaDatos(j.datos, 'datos', 1, 30)
        break
      case 'lineas':
        if (!g.series.length) g.series = [{ nombre: g.titulo, datos: listaDatos(j.datos, 'datos', 2, 120) }]
        if (g.series.some((s) => s.datos.some((d) => d.hasta !== undefined))) malo('«hasta» no vale en lineas')
        break
      case 'quesitos':
        g.datos = listaDatos(j.datos, 'datos', 2, 8)
        if (g.datos.some((d) => d.valor < 0)) malo('en quesitos ningún valor puede ser negativo')
        if (g.datos.some((d) => d.hasta !== undefined)) malo('«hasta» no vale en quesitos')
        if (!(g.datos.reduce((s, d) => s + d.valor, 0) > 0)) malo('los quesitos suman 0')
        break
      case 'comparar':
        g.datos = listaDatos(j.datos, 'datos', 2, 4)
        if (g.datos.some((d) => d.valor < 0 || (d.hasta ?? 0) < 0)) malo('en comparar los valores van de 0 para arriba')
        if (!(Math.max(...g.datos.map((d) => d.hasta ?? d.valor)) > 0)) malo('en comparar algún valor tiene que ser mayor que 0')
        break
      case 'cifra':
        g.datos = listaDatos(j.datos, 'datos', 1, 3)
        break
      case 'tabla': {
        if (Array.isArray(j.columnas) || Array.isArray(j.filas)) {
          if (!Array.isArray(j.columnas) || j.columnas.length < 2 || j.columnas.length > 8) malo('«columnas» va de 2 a 8 textos')
          g.columnas = (j.columnas as unknown[]).map((c, i) => texto(c, `columnas[${i}]`, 60))
          if (!Array.isArray(j.filas) || !j.filas.length || j.filas.length > 40) malo('«filas» va de 1 a 40')
          g.filas = (j.filas as unknown[]).map((f, i) => {
            if (!Array.isArray(f) || f.length !== g.columnas.length) return malo(`filas[${i}] tiene que tener ${g.columnas.length} celdas`)
            return f.map((c, k): Celda => (typeof c === 'number' ? numero(c, `filas[${i}][${k}]`) : texto(c, `filas[${i}][${k}]`, 120, true)))
          })
          if (!g.filas.some((f) => f.some((c) => typeof c === 'number'))) malo('la tabla no lleva ningún dato numérico (los números, sin comillas)')
        } else {
          g.datos = listaDatos(j.datos, 'datos', 1, 40)
        }
        break
      }
    }
    if (g.relacion && (tipo !== 'comparar' || g.datos.length !== 2)) malo('«relacion» solo vale en comparar con dos datos')
    return { ok: true, grafico: g }
  } catch (e) {
    if (e instanceof Malo) return { ok: false, error: e.message }
    return { ok: false, error: 'bloque ilegible' }
  }
}

// ── Números en castellano de España ─────────────────────────────────────────────────────────────────

// Con el punto de los miles también en 1.800 (es-ES, por defecto, no lo pone hasta 10.000; las guías sí lo ponen)
const formatos = new Map<number, Intl.NumberFormat>()
function nf(decimales: number) {
  let f = formatos.get(decimales)
  if (!f) {
    f = new Intl.NumberFormat('es-ES', { maximumFractionDigits: decimales, useGrouping: 'always' as unknown as boolean })
    formatos.set(decimales, f)
  }
  return f
}

// Los decimales que trae el dato (0.6 → 1, 1800 → 0), hasta 3
export const decimalesDe = (v: number) => Math.min(3, (String(v).split('.')[1] ?? '').length)

export function formatoNumero(v: number, decimales = decimalesDe(v)) {
  return nf(decimales).format(Object.is(v, -0) ? 0 : v).replace('-', '−')
}

const NBSP = ' '
// 50 → «50 %», 1800 → «1.800 €», 3 y «años» → «3 años», 0,6 y «×» → «× 0,6»
export function conUnidad(n: string, unidad: string) {
  const u = unidad.trim()
  if (!u) return n
  if (u === '×' || u === 'x') return `×${NBSP}${n}`
  return `${n}${NBSP}${u}`
}

export const formatoValor = (v: number, unidad: string) => conUnidad(formatoNumero(v), unidad)

// El de un dato, con su tramo si lo tiene: «50-60 %»
export const formatoDato = (d: Dato, unidad: string) =>
  d.hasta === undefined ? formatoValor(d.valor, unidad) : conUnidad(`${formatoNumero(d.valor)}-${formatoNumero(d.hasta)}`, unidad)

// ── Escalas ──────────────────────────────────────────────────────────────────────────────────────────

// Marcas «redondas» del eje (1, 2, 2,5, 5 × 10^n) entre min y max, unas `cuantas`
export function marcas(min: number, max: number, cuantas = 4): number[] {
  if (min === max) { const d = Math.abs(min) || 1; min -= d / 2; max += d / 2 }
  const bruto = (max - min) / Math.max(1, cuantas)
  const pot = 10 ** Math.floor(Math.log10(bruto))
  const paso = [1, 2, 2.5, 5, 10].map((k) => k * pot).find((p) => p >= bruto) ?? 10 * pot
  const ini = Math.floor(min / paso) * paso
  const fin = Math.ceil(max / paso) * paso
  const out: number[] = []
  for (let v = ini; v <= fin + paso / 1e6; v += paso) out.push(Number(v.toPrecision(12)))
  return out
}

// El dominio de unas barras: siempre con el 0 dentro (una barra empieza en 0)
export function dominio(valores: number[]): [number, number] {
  const min = Math.min(0, ...valores), max = Math.max(0, ...valores)
  return max === min ? [0, 1] : [min, max]
}

export const porcentaje = (v: number, [min, max]: [number, number]) => ((v - min) / (max - min)) * 100

// Qué etiquetas del eje x se escriben: como mucho `max`, repartidas por igual, siempre la primera y la última
export function etiquetasVisibles(n: number, max = 6): boolean[] {
  if (n <= max) return Array(n).fill(true)
  const si = new Set(Array.from({ length: max }, (_, k) => Math.round((k * (n - 1)) / (max - 1))))
  return Array.from({ length: n }, (_, i) => si.has(i))
}

// ── Quesitos (la tarta de «Propiedades de disco» de Windows, como en los vídeos) ─────────────────────

export type Porcion = { arriba: string; lado: string | null; parte: number; indice: number }

// La tarta en perspectiva: elipse de radios rx × ry centrada en (cx, cy) con un canto de `fondo` px. Empieza arriba y va
// en el sentido del reloj. Devuelve, por trozo, la cara de arriba y la parte del canto que se ve (la de delante).
export function quesitos(valores: number[], cx = 120, cy = 70, rx = 110, ry = 62, fondo = 22): Porcion[] {
  const total = valores.reduce((s, v) => s + Math.max(0, v), 0) || 1
  const pt = (a: number, dy = 0) => `${(cx + rx * Math.cos(a)).toFixed(2)} ${(cy + dy + ry * Math.sin(a)).toFixed(2)}`
  let a0 = -Math.PI / 2
  const out: Porcion[] = []
  valores.forEach((v, indice) => {
    const parte = Math.max(0, v) / total
    if (parte <= 0) return
    const a1 = a0 + parte * 2 * Math.PI
    let arriba: string
    if (parte >= 0.9999) {
      arriba = `M${cx - rx} ${cy} A${rx} ${ry} 0 1 1 ${cx + rx} ${cy} A${rx} ${ry} 0 1 1 ${cx - rx} ${cy} Z`
    } else {
      const grande = a1 - a0 > Math.PI ? 1 : 0
      arriba = `M${cx} ${cy} L${pt(a0)} A${rx} ${ry} 0 ${grande} 1 ${pt(a1)} Z`
    }
    // el canto: lo que cae entre 0 y π (la mitad de delante), en cada vuelta
    let lado: string | null = null
    for (const base of [0, 2 * Math.PI]) {
      const i = Math.max(a0, base), f = Math.min(a1, base + Math.PI)
      if (f - i > 1e-6) {
        const g = f - i > Math.PI ? 1 : 0
        lado = (lado ?? '') + `M${pt(i)} A${rx} ${ry} 0 ${g} 1 ${pt(f)} L${pt(f, fondo)} A${rx} ${ry} 0 ${g} 0 ${pt(i, fondo)} Z`
      }
    }
    out.push({ arriba, lado, parte, indice })
    a0 = a1
  })
  return out
}
