// Los iconos pixel de los vídeos (plantillas/dupla/motor/index.plantilla.html, PIX): el mismo dibujo, letra a letra,
// pintado en el servidor como un SVG de rectángulos. Los colores son variables CSS del tema win98 (con su valor de los
// vídeos por si faltan). Decorativos: siempre aria-hidden.
const COL: Record<string, string> = {
  k: 'var(--w-tinta, #111111)', w: 'var(--w-papel, #ffffff)', y: 'var(--w-amarillo, #f4c430)', Y: 'var(--w-amarillo-osc, #b8860b)',
  g: 'var(--w-gris, #c3c3c3)', G: 'var(--w-gris-osc, #808080)', r: 'var(--w-alarma, #e0344e)', b: 'var(--w-acento, #0b1a8c)',
  v: 'var(--w-verde, #6cc06f)', V: 'var(--w-verde-osc, #2f7d3a)', B: 'var(--w-celeste, #8fd3f0)', c: 'var(--w-celeste-osc, #3d8fc4)',
}

const M = {
  carpeta: ['................', '.kkkkkk.........', 'kyyyyyyk........', 'kyyyyyyykkkkkkk.', 'kYYYYYYYYYYYYYYk', 'kyyyyyyyyyyyyyyk', 'kyyyyyyyyyyyyyyk', 'kyyyyyyyyyyyyyyk', 'kyyyyyyyyyyyyyyk', 'kyyyyyyyyyyyyyyk', 'kyyyyyyyyyyyyyyk', 'kYYYYYYYYYYYYYYk', '.kkkkkkkkkkkkkk.'],
  documento: ['kkkkkkkkk...', 'kwwwwwwwkk..', 'kwwwwwwwkwk.', 'kwkkkkwwkkkk', 'kwwwwwwwwwwk', 'kwkkkkkkkkwk', 'kwwwwwwwwwwk', 'kwkkkkkkkkwk', 'kwwwwwwwwwwk', 'kwkkkkkkwwwk', 'kwwwwwwwwwwk', 'kwkkkkkkkkwk', 'kwwwwwwwwwwk', 'kwwwwwwwwwwk', 'kkkkkkkkkkkk'],
  aviso: ['.......kk.......', '......kyyk......', '......kyyk......', '.....kyyyyk.....', '.....kykkyk.....', '....kyykkyyk....', '....kyykkyyk....', '...kyyykkyyyk...', '...kyyykkyyyk...', '..kyyyyyyyyyyk..', '..kyyyykkyyyyk..', '.kyyyyykkyyyyyk.', '.kyyyyyyyyyyyyk.', 'kkkkkkkkkkkkkkkk'],
  grafica: ['k...............', 'k.............v.', 'k............vv.', 'k.......v...v...', 'k......vvv.vv...', 'k.....v...vv....', 'k..v.v..........', 'k.vvv...........', 'kv..............', 'kkkkkkkkkkkkkkkk'],
  logo: ['kkkk.kkkk', 'kbbk.kyyk', 'kbbk.kyyk', 'kkkk.kkkk', '.........', 'kkkk.kkkk', 'krrk.kvvk', 'krrk.kvvk', 'kkkk.kkkk'],
  lupa: ['..kkkk......', '.kBBBBk.....', 'kBwBBBBk....', 'kBBBBBBk....', 'kBBBBBBk....', '.kBBBBk.....', '..kkkkkk....', '......kkk...', '.......kkk..', '........kkk.', '.........kk.'],
  pc: ['.kkkkkkkkkkkk.', '.kggggggggggk.', '.kgccccccccgk.', '.kgccccccccgk.', '.kgccccccccgk.', '.kgccccccccgk.', '.kggggggggggk.', '.kkkkkkkkkkkk.', '....kggggk....', 'kkkkkkkkkkkkkk', 'kggggggggGGggk', 'kkkkkkkkkkkkkk'],
  candado: ['....kkkkkk....', '...kGGGGGGk...', '..kGk....kGk..', '..kGk....kGk..', '..kGk....kGk..', 'kkkkkkkkkkkkkk', 'kyyyyyyyyyyyyk', 'kyyyyykkyyyyyk', 'kyyyyykkyyyyyk', 'kyyyyyykyyyyyk', 'kyyyyyykyyyyyk', 'kYYYYYYYYYYYYk', 'kkkkkkkkkkkkkk'],
} as const

export type NombrePix = keyof typeof M

// Cada fila en tramos del mismo color (menos rectángulos que píxeles)
const cache = new Map<NombrePix, { w: number; h: number; rects: [number, number, number, string][] }>()
function dibujo(nombre: NombrePix) {
  let d = cache.get(nombre)
  if (d) return d
  const filas = M[nombre]
  const rects: [number, number, number, string][] = []
  filas.forEach((fila, y) => {
    let x = 0
    while (x < fila.length) {
      const c = fila[x]
      if (c === '.' || !COL[c]) { x++; continue }
      let x2 = x
      while (x2 + 1 < fila.length && fila[x2 + 1] === c) x2++
      rects.push([x, y, x2 - x + 1, COL[c]])
      x = x2 + 1
    }
  })
  d = { w: Math.max(...filas.map((f) => f.length)), h: filas.length, rects }
  cache.set(nombre, d)
  return d
}

export default function Pix({ nombre, px = 2, className }: { nombre: NombrePix; px?: number; className?: string }) {
  const d = dibujo(nombre)
  return (
    <svg className={className} width={d.w * px} height={d.h * px} viewBox={`0 0 ${d.w} ${d.h}`} shapeRendering="crispEdges"
      aria-hidden="true" focusable="false" style={{ display: 'block', flex: 'none' }}>
      {d.rects.map(([x, y, w, c], i) => <rect key={i} x={x} y={y} width={w + 0.04} height={1.04} fill={c} />)}
    </svg>
  )
}
