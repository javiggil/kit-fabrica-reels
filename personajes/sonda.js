#!/usr/bin/env node
/*
 * SONDA DEL RIG: carga los .js de un personaje en un DOM de mentira (sin navegador) y comprueba su API.
 * La usa personajes/validar.py (y plantillas/<p>/motor/proyecto.py para ver qué globales deja cada personaje).
 *
 *   node personajes/sonda.js '{"archivos": ["/ruta/cara-a.js", "/ruta/rig-a.js"], "dupla": "/ruta/dupla.js", "global": null}'
 *
 * Imprime un JSON: globales que deja, cuál tiene montar(), si renderiza en modo solo y en modo dupla (huecos X y B),
 * qué caras, gestos y bocas cambian el dibujo (una cara que dibuja lo mismo que una cara inventada es que no existe),
 * si es determinista (el mismo t da el mismo dibujo) y los errores. No toca nada.
 */
const fs = require('fs')
const vm = require('vm')

const cfg = JSON.parse(process.argv[2] || '{}')
const CARAS = ['neutro', 'sonrisa', 'risa', 'listo', 'borde', 'esceptico', 'duda', 'asombro', 'susto', 'grito', 'aburrido', 'cansado', 'triste', 'asco', 'mirada', 'enfadado', 'orgullo']
const GESTOS = ['reposo', 'lado', 'arriba', 'saluda', 'explica', 'encoge']
const BOCAS = ['cerrada', 'entreabierta', 'abierta', 'redonda', 'sonrisa']

// ---------------------------------------------------------------- DOM de mentira: lo justo para que un rig pinte
class El {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.style = {}; this._html = ''; this.parentNode = null; this.classList = { add() {}, remove() {}, contains() { return false } } }
  setAttribute(k, v) { this.attrs[k] = String(v) }
  setAttributeNS(ns, k, v) { this.attrs[k] = String(v) }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null }
  removeAttribute(k) { delete this.attrs[k] }
  appendChild(c) { if (c.parentNode) c.parentNode.removeChild(c); this.children.push(c); c.parentNode = this; return c }
  insertBefore(c, ref) { if (c.parentNode) c.parentNode.removeChild(c); const i = ref ? this.children.indexOf(ref) : -1; if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); c.parentNode = this; return c }
  removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); c.parentNode = null; return c }
  set innerHTML(v) { this._html = String(v); this.children = [] }
  get innerHTML() { return this._html }
  set textContent(v) { this._html = String(v); this.children = [] }
  get textContent() { return this._html }
  get firstChild() { return this.children[0] || null }
  get lastChild() { return this.children[this.children.length - 1] || null }
  querySelector() { return null }
  querySelectorAll() { return [] }
  getBBox() { return { x: 0, y: 0, width: 0, height: 0 } }
  serial() { return '<' + this.tag + JSON.stringify(this.attrs) + JSON.stringify(this.style) + '>' + this._html + this.children.map((c) => c.serial()).join('') + '</' + this.tag + '>' }
}
function nuevoContexto() {
  const document = { createElementNS: (ns, t) => new El(t), createElement: (t) => new El(t), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], body: new El('body') }
  const ctx = { document, console: { log() {}, warn() {}, error() {} }, Math, JSON, Date, Object, Array, Number, String, Set, Map, WeakMap, Symbol, parseFloat, parseInt, isFinite, isNaN }
  ctx.window = ctx; ctx.self = ctx; ctx.globalThis = ctx
  return vm.createContext(ctx)
}

const out = { globales: [], global_montar: null, errores: [], avisos: [], solo: false, dupla: { X: false, B: false }, caras: {}, gestos: {}, bocas: {}, determinista: null, dibujo_vacio: null }

function carga() {
  const ctx = nuevoContexto()
  if (cfg.dupla) vm.runInContext(fs.readFileSync(cfg.dupla, 'utf8'), ctx, { filename: cfg.dupla })
  const antes = new Set(Object.keys(ctx))
  for (const a of cfg.archivos || []) vm.runInContext(fs.readFileSync(a, 'utf8'), ctx, { filename: a })
  const nuevas = Object.keys(ctx).filter((k) => !antes.has(k))
  let g = cfg.global
  if (!g) { const conMontar = nuevas.filter((k) => ctx[k] && typeof ctx[k].montar === 'function'); g = conMontar[conMontar.length - 1] || null; if (conMontar.length > 1) out.avisos.push('varios objetos con montar(): ' + conMontar.join(', ') + '; uso ' + g) }
  return { ctx, nuevas, g }
}

function plan(dupla, q, { cara = 'neutro', gesto = 'reposo', boca = 'cerrada', habla = true } = {}) {
  return { duracion: 3, dupla, escenas: [{ s: 0, e: 3, id: 'e' }], turnos: habla ? [[0, 3, q]] : [], palabras: [], parpadeos: [], boca: [[0, boca]],
    planos: [[0, 3, q, habla ? q : (q === 'X' ? 'B' : 'X'), [cara], null]], gestos: [[0, 3, gesto, q]], trozos: [], rotulos: [] }
}
function pinta(R, q, t) {
  const { ctx, g } = carga()
  const caja = new El('div')
  const OP = { quien: q, espejo: q === 'X', energia: 1, posiciones: ['der'], plano: { ancla: [260, 290], pantalla: [540, 1400], escala: 2, salida: [0, 0, 0] } }
  const r = ctx[g].montar(caja, R, OP)
  if (!r || typeof r.render !== 'function') throw new Error('montar() no devuelve { render(t) }')
  r.render(t)
  return caja.serial()
}

try {
  const { nuevas, g } = carga()
  out.globales = nuevas
  out.global_montar = g
  if (!g) throw new Error('los .js no dejan en window ningún objeto con montar(caja, R, OP)')
  // modo solo (sin dupla): varios instantes
  try { [0, 0.7, 1.9].forEach((t) => pinta(plan(false, 'B'), 'B', t)); out.solo = true } catch (e) { out.errores.push('modo solo: ' + e.message) }
  for (const q of ['X', 'B']) {
    try { pinta(plan(true, q), q, 1.5); out.dupla[q] = true } catch (e) { out.errores.push('modo dupla, hueco ' + q + ': ' + e.message) }
  }
  if (out.dupla.B) {
    const base = pinta(plan(true, 'B', { cara: 'zz-cara-que-no-existe' }), 'B', 1.5)
    const neutro = pinta(plan(true, 'B'), 'B', 1.5)
    out.dibujo_vacio = neutro.length < 400
    for (const c of CARAS) { const s = pinta(plan(true, 'B', { cara: c }), 'B', 1.5); out.caras[c] = c === 'neutro' ? true : s !== base }
    for (const gs of GESTOS) { const s = pinta(plan(true, 'B', { gesto: gs }), 'B', 1.5); out.gestos[gs] = gs === 'reposo' ? true : s !== neutro }
    const cerrada = pinta(plan(true, 'B', { boca: 'cerrada' }), 'B', 1.5)
    for (const b of BOCAS) { const s = pinta(plan(true, 'B', { boca: b }), 'B', 1.5); out.bocas[b] = b === 'cerrada' ? true : s !== cerrada }
    out.determinista = pinta(plan(true, 'B', { cara: 'risa', gesto: 'saluda' }), 'B', 1.73) === pinta(plan(true, 'B', { cara: 'risa', gesto: 'saluda' }), 'B', 1.73)
  }
} catch (e) {
  out.errores.push(e.message)
}
process.stdout.write(JSON.stringify(out))
