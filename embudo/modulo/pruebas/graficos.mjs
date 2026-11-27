// Pruebas sin red ni base de los gráficos de las guías: los bloques ```grafico dentro del markdown (markdown.ts), la
// validación del JSON (graficos.ts: nunca rompe, dice qué falla), los números en castellano de España, las escalas y
// la tarta. Uso (Node 22.18 o más, que lee .ts sin flags):
//   node embudo/modulo/pruebas/graficos.mjs          (desde el repo fabrica-reels)
//   node lib/embudo/pruebas/graficos.mjs             (desde una app con el módulo instalado)
import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  conUnidad, dominio, etiquetasVisibles, formatoDato, formatoNumero, formatoValor, leerGrafico, marcas, porcentaje, quesitos,
} from '../graficos.ts'
import { bloques, secciones } from '../markdown.ts'

const FUENTE = { texto: 'Ramit Sethi, 14-dic-2024', url: 'https://www.iwillteachyoutoberich.com/conscious-spending' }
const json = (o) => JSON.stringify(o)
const barras = {
  tipo: 'barras', titulo: 'Cuánto se lleva cada apartado', unidad: '%', fuente: FUENTE,
  datos: [{ etiqueta: 'Lo básico', valor: 50, hasta: 60 }, { etiqueta: 'Caprichos', valor: 20, hasta: 35 }, { etiqueta: 'Inversión', valor: 10 }],
}

test('markdown: el bloque ```grafico sale entero, con sus líneas en blanco y sin partir la sección', () => {
  const md = [
    '## 1. Lo básico', '', 'Un párrafo.', '', '```grafico', '{"tipo": "cifra",', '', '## esto no es un título', '"titulo": "x"}', '```', '',
    'Otro párrafo.', '', '## 2. Siguiente', '', 'Texto.',
  ].join('\n')
  const s = secciones(md)
  assert.equal(s.length, 2)
  assert.equal(s[0].titulo, '1. Lo básico')
  const b = bloques(s[0].cuerpo)
  assert.deepEqual(b.map((x) => x.tipo), ['parrafo', 'grafico', 'parrafo'])
  assert.ok(b[1].crudo.includes('## esto no es un título'))
  assert.ok(b[1].crudo.startsWith('{"tipo"'))
})

test('markdown: un «### » dentro de un bloque no se convierte en negrita; fuera, sí', () => {
  const s = secciones('## A\n\n### Sub\n\n```grafico\n### dentro\n```\n')
  assert.ok(s[0].cuerpo.includes('**Sub**'))
  assert.ok(s[0].cuerpo.includes('### dentro'))
})

test('markdown: bloque sin cerrar, otro lenguaje y «gráfico» con tilde', () => {
  assert.deepEqual(bloques('Hola\n\n```grafico\n{"tipo":').map((x) => x.tipo), ['parrafo', 'grafico'])
  assert.deepEqual(bloques('```js\nalert(1)\n```').map((x) => x.tipo), ['codigo'])
  assert.deepEqual(bloques('```gráfico\n{}\n```').map((x) => x.tipo), ['grafico'])
  // lo de antes sigue igual
  assert.deepEqual(bloques('| a | b |\n|---|---|\n| 1 | 2 |\n\n- x\n- y').map((x) => x.tipo), ['tabla', 'lista'])
})

test('validar: un gráfico bueno de cada tipo pasa', () => {
  const buenos = [
    barras,
    { tipo: 'barras', titulo: 'Agrupadas', unidad: '%', fuente: [FUENTE, { texto: 'CaixaBank', url: 'https://www.caixabank.es/x' }],
      series: [{ nombre: 'Sethi', datos: [{ etiqueta: 'Básico', valor: 60 }, { etiqueta: 'Ahorro', valor: 10 }] },
        { nombre: '50/30/20', datos: [{ etiqueta: 'Básico', valor: 50 }, { etiqueta: 'Ahorro', valor: 20 }] }] },
    { tipo: 'lineas', titulo: 'IPC', unidad: '%', fuente: FUENTE, datos: [{ etiqueta: '2022', valor: 8.4 }, { etiqueta: '2023', valor: 3.5 }] },
    { tipo: 'quesitos', titulo: 'Reparto', unidad: '€', fuente: FUENTE,
      datos: [{ etiqueta: 'Básico', valor: 1080 }, { etiqueta: 'Caprichos', valor: 360 }, { etiqueta: 'Sin repartir', valor: 0, resto: true }] },
    { tipo: 'comparar', titulo: 'Deuda y PIB', unidad: 'billones $', relacion: true, fuente: FUENTE, datos: [{ etiqueta: 'Deuda', valor: 365 }, { etiqueta: 'PIB', valor: 118 }] },
    { tipo: 'tabla', titulo: 'Tres reglas', fuente: FUENTE, columnas: ['Regla', 'Básico (%)', 'Ahorro (%)'], filas: [['Sethi', 60, 10], ['50/30/20', 50, 20]] },
    { tipo: 'tabla', titulo: 'Simple', unidad: '€', fuente: FUENTE, datos: [{ etiqueta: 'Alquiler', valor: 650 }] },
    { tipo: 'cifra', titulo: 'El número', unidad: '×', fuente: FUENTE, datos: [{ etiqueta: 'sueldo neto', valor: 0.6, destacado: true }] },
  ]
  for (const b of buenos) {
    const r = leerGrafico(json(b))
    assert.ok(r.ok, `${b.tipo}: ${r.error}`)
    assert.equal(r.grafico.tipo, b.tipo)
    assert.ok(r.grafico.fuentes.length >= 1)
  }
  const l = leerGrafico(json(buenos[2]))
  assert.equal(l.grafico.series.length, 1, 'lineas con datos = una serie')
})

test('validar: lo malo se dice, nunca revienta', () => {
  const malos = [
    ['{', /JSON no es válido/],
    ['[1,2]', /objeto/],
    [json({ ...barras, tipo: 'tarta' }), /no existe/],
    [json({ ...barras, titulo: '' }), /titulo/],
    [json({ ...barras, fuente: undefined }), /fuente/],
    [json({ ...barras, fuente: { texto: 'x', url: 'javascript:alert(1)' } }), /URL/],
    [json({ ...barras, fuente: { texto: 'x' } }), /url/],
    [json({ ...barras, datos: [{ etiqueta: 'a', valor: '50' }] }), /número/],
    [json({ ...barras, datos: [{ etiqueta: 'a', valor: 50, hasta: 40 }] }), /hasta/],
    [json({ ...barras, datos: [] }), /al menos/],
    [json({ tipo: 'quesitos', titulo: 'q', fuente: FUENTE, datos: [{ etiqueta: 'a', valor: -1 }, { etiqueta: 'b', valor: 2 }] }), /negativo/],
    [json({ tipo: 'quesitos', titulo: 'q', fuente: FUENTE, datos: [{ etiqueta: 'a', valor: 1 }] }), /al menos 2/],
    [json({ tipo: 'lineas', titulo: 'l', fuente: FUENTE, series: [{ nombre: 'a', datos: [{ etiqueta: '1', valor: 1 }, { etiqueta: '2', valor: 2 }] },
      { nombre: 'b', datos: [{ etiqueta: '1', valor: 1 }, { etiqueta: '3', valor: 2 }] }] }), /mismas etiquetas/],
    [json({ tipo: 'tabla', titulo: 't', fuente: FUENTE, columnas: ['a', 'b'], filas: [['x', 'y']] }), /numérico/],
    [json({ tipo: 'tabla', titulo: 't', fuente: FUENTE, columnas: ['a', 'b'], filas: [['x']] }), /2 celdas/],
    [json({ ...barras, relacion: true }), /relacion/],
    [json({ ...barras, titulo: 'x'.repeat(200) }), /140/],
  ]
  for (const [crudo, re] of malos) {
    const r = leerGrafico(crudo)
    assert.equal(r.ok, false, crudo.slice(0, 80))
    assert.match(r.error, re, `${crudo.slice(0, 60)} → ${r.error}`)
  }
})

test('validar: el texto llega limpio y como texto (el HTML no se interpreta: React lo escapa)', () => {
  const r = leerGrafico(json({ ...barras, titulo: '  <b>Hola</b>\n mundo ' }))
  assert.equal(r.grafico.titulo, '<b>Hola</b> mundo')
})

test('números en castellano de España', () => {
  assert.equal(formatoNumero(1800), '1.800')
  assert.equal(formatoNumero(1234567.5), '1.234.567,5')
  assert.equal(formatoNumero(0.6), '0,6')
  assert.equal(formatoNumero(-3.25), '−3,25')
  assert.equal(formatoValor(50, '%'), '50 %')
  assert.equal(formatoValor(1080, '€'), '1.080 €')
  assert.equal(formatoValor(0.6, '×'), '× 0,6')
  assert.equal(conUnidad('3', 'años'), '3 años')
  assert.equal(formatoDato({ etiqueta: 'x', valor: 50, hasta: 60 }, '%'), '50-60 %')
})

test('escalas: marcas redondas, el 0 dentro de las barras y etiquetas que caben', () => {
  assert.deepEqual(marcas(0, 100, 4), [0, 25, 50, 75, 100])
  assert.deepEqual(marcas(3.5, 8.4, 4), [2, 4, 6, 8, 10])
  assert.deepEqual(dominio([10, 60]), [0, 60])
  assert.deepEqual(dominio([-5, 10]), [-5, 10])
  assert.equal(porcentaje(30, [0, 60]), 50)
  const v = etiquetasVisibles(20, 5)
  assert.equal(v[0], true); assert.equal(v[19], true)
  assert.ok(v.filter(Boolean).length <= 6)
  assert.equal(etiquetasVisibles(4, 5).every(Boolean), true)
})

test('tarta: un trozo por valor > 0, en orden, y el canto solo en los de delante', () => {
  const p = quesitos([60, 20, 10, 10])
  assert.equal(p.length, 4)
  assert.equal(Math.round(p.reduce((s, x) => s + x.parte, 0) * 1000), 1000)
  assert.ok(p.every((x) => /^M[\d. -]+L/.test(x.arriba)))
  // el primero (de las 12 a las 7:12, en el sentido del reloj) pasa por delante; el último (de 10:48 a 12) no
  assert.ok(p[0].lado)
  assert.equal(p[3].lado, null)
  const uno = quesitos([5, 0])
  assert.equal(uno.length, 1)
  assert.ok(uno[0].arriba.includes('A'))
})
