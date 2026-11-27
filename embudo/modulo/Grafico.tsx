// Un bloque ```grafico de una guía, pintado en el servidor (sin JavaScript en el navegador): HTML para lo que lleva
// texto (las etiquetas se leen igual en un móvil de 360 px que en un escritorio) y SVG solo para las formas. Con el tema
// win98 va dentro de una ventana de Windows 98, con la barra de la fuente abajo, como las escenas de los vídeos.
// Accesible: el dibujo es aria-hidden y al lado va una tabla con los datos solo para lectores de pantalla.
// Un bloque que no pasa graficos.ts se pinta como un aviso discreto y la página sigue.
import { useId, type CSSProperties, type ReactNode } from 'react'
import type { Tema } from './config'
import g from './graficos.module.css'
import {
  dominio, etiquetasVisibles, formatoDato, formatoNumero, formatoValor, leerGrafico, marcas, porcentaje, quesitos,
  type Dato, type Grafico as G, type Serie,
} from './graficos'
import Pix from './Pix'

// Los colores de las series, en el orden del quesito de los vídeos (quesito.js): azul, rojo, verde, amarillo…
const N_COLORES = 7
const color = (i: number) => `var(--g-c${(i % N_COLORES) + 1})`
const colorDe = (d: Dato, i: number) => (d.resto ? 'var(--g-resto)' : d.destacado ? 'var(--g-alarma)' : color(i))
const css = (o: Record<string, string | number>) => o as CSSProperties

export default function Grafico({ crudo, tema }: { crudo: string; tema: Tema }) {
  const id = useId()
  const l = leerGrafico(crudo)
  if (!l.ok) {
    return (
      <div className={g.roto} role="note" data-error={l.error}>
        <span aria-hidden="true">⚠</span> Aquí iba un gráfico que no se ha podido dibujar.
      </div>
    )
  }
  const d = l.grafico
  const w98 = tema === 'win98'
  return (
    <figure className={`${g.grafico} ${w98 ? g.ventana : g.figura}`} aria-labelledby={`${id}-t`}>
      <figcaption className={g.titulo} id={`${id}-t`}>
        {w98 && <Pix nombre="grafica" px={2} className={g.icono} />}
        <span className={g.tituloTexto}>{d.titulo}</span>
        {w98 && <span className={g.botones} aria-hidden="true"><i>_</i><i>□</i><i>×</i></span>}
      </figcaption>
      <div className={g.cuerpo}>
        <div className={g.lienzo}>
          <Dibujo d={d} />
          {d.tipo !== 'tabla' && d.tipo !== 'cifra' && <TablaOculta d={d} />}
        </div>
        {d.nota && <p className={g.nota}>{d.nota}</p>}
        <p className={g.fuente}>
          <span className={g.fuenteEtq}>Fuente{d.fuentes.length > 1 ? 's' : ''}:</span>{' '}
          {d.fuentes.map((f, i) => (
            <span key={i}>{i > 0 && '; '}<a href={f.url} target="_blank" rel="noopener noreferrer">{f.texto}</a></span>
          ))}
        </p>
      </div>
    </figure>
  )
}

function Dibujo({ d }: { d: G }) {
  switch (d.tipo) {
    case 'barras': return <Barras d={d} />
    case 'lineas': return <Lineas d={d} />
    case 'quesitos': return <Quesitos d={d} />
    case 'comparar': return <Comparar d={d} />
    case 'tabla': return <Tabla d={d} />
    case 'cifra': return <Cifra d={d} />
  }
}

function Leyenda({ items }: { items: { nombre: string; color: string; extra?: string }[] }) {
  return (
    <ul className={g.leyenda} aria-hidden="true">
      {items.map((it, i) => (
        <li key={i}><i className={g.chip} style={css({ '--c': it.color })} /><span>{it.nombre}</span>{it.extra && <b>{it.extra}</b>}</li>
      ))}
    </ul>
  )
}

// ── Barras horizontales (una serie, tramos o agrupadas) ──────────────────────────────────────────────

function Barras({ d }: { d: G }) {
  const series: Serie[] = d.series.length ? d.series : [{ nombre: d.titulo, datos: d.datos }]
  const agrupadas = series.length > 1
  const dom = dominio(series.flatMap((s) => s.datos.flatMap((x) => [x.valor, x.hasta ?? x.valor])))
  const cero = porcentaje(0, dom)
  const filas = series[0].datos.map((_, i) => series.map((s, k) => ({ x: s.datos[i], k })))
  // la columna de las cifras, igual de ancha en todas las filas (si no, cada barra tendría su escala)
  const val = Math.max(...series.flatMap((s) => s.datos.map((x) => formatoDato(x, d.unidad).length)))
  return (
    <div aria-hidden="true" style={css({ '--val': `${val + 0.5}ch` })}>
      {agrupadas && <Leyenda items={series.map((s, k) => ({ nombre: s.nombre, color: color(k) }))} />}
      <div className={g.barras}>
        {filas.map((f, i) => (
          <div key={i} className={g.fila}>
            <span className={g.etq}>{f[0].x.etiqueta}</span>
            <span className={g.pistas}>
              {f.map(({ x, k }) => {
                const c = agrupadas ? color(k) : colorDe(x, 0)
                const a = porcentaje(Math.min(0, x.valor), dom), b = porcentaje(Math.max(0, x.valor), dom)
                return (
                  <span key={k} className={g.par}>
                    <span className={`${g.pista} ${agrupadas ? g.fina : ''}`}>
                      {dom[0] < 0 && <i className={g.cero} style={{ left: `${cero}%` }} />}
                      <i className={g.barra} style={css({ left: `${a}%`, width: `max(${b - a}%, ${x.valor ? 3 : 0}px)`, '--c': c })} />
                      {x.hasta !== undefined && (
                        <i className={g.tramo} style={css({ left: `${porcentaje(x.valor, dom)}%`, width: `${porcentaje(x.hasta, dom) - porcentaje(x.valor, dom)}%`, '--c': c })} />
                      )}
                    </span>
                    <span className={g.val}>{formatoDato(x, d.unidad)}</span>
                  </span>
                )
              })}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Líneas: el texto en HTML y las líneas en un SVG que se estira (el trazo no se deforma) ───────────

function Lineas({ d }: { d: G }) {
  const series = d.series
  const n = series[0].datos.length
  const valores = series.flatMap((s) => s.datos.map((x) => x.valor))
  const ticks = marcas(Math.min(...valores), Math.max(...valores), 4)
  const dom: [number, number] = [ticks[0], ticks[ticks.length - 1]]
  const y = (v: number) => porcentaje(v, dom)
  const x = (i: number) => (n === 1 ? 50 : (i / (n - 1)) * 100)
  const visibles = etiquetasVisibles(n, 5)
  const anchoEje = Math.max(...ticks.map((t) => formatoNumero(t).length)) + 0.5
  const unaSerie = series.length === 1
  const ultimo = series[0].datos[n - 1]
  return (
    <div className={g.lineas} aria-hidden="true">
      {!unaSerie && (
        <Leyenda items={series.map((s, k) => ({ nombre: s.nombre, color: color(k), extra: formatoValor(s.datos[n - 1].valor, d.unidad) }))} />
      )}
      {d.unidad && <span className={g.unidadEje}>{d.unidad === '%' ? 'en %' : d.unidad}</span>}
      <div className={g.plano} style={css({ '--eje': `${anchoEje}ch` })}>
        <div className={g.ejeY}>
          {ticks.map((t) => <span key={t} style={{ bottom: `${y(t)}%` }}>{formatoNumero(t)}</span>)}
        </div>
        <div className={g.area}>
          {ticks.map((t) => <i key={t} className={`${g.rejilla} ${t === 0 ? g.rejillaCero : ''}`} style={{ bottom: `${y(t)}%` }} />)}
          <svg className={g.trazos} viewBox="0 0 100 100" preserveAspectRatio="none">
            {series.map((s, k) => (
              <polyline key={k} fill="none" stroke={color(k)} strokeWidth={3} strokeLinejoin="round" vectorEffect="non-scaling-stroke"
                points={s.datos.map((p, i) => `${x(i).toFixed(3)},${(100 - y(p.valor)).toFixed(3)}`).join(' ')} />
            ))}
          </svg>
          {n <= 40 && series.map((s, k) => s.datos.map((p, i) => (
            <i key={`${k}-${i}`} className={g.punto} style={css({ left: `${x(i)}%`, bottom: `${y(p.valor)}%`, '--c': color(k) })} />
          )))}
          {unaSerie && (
            <span className={g.ultimo} style={{ bottom: `${y(ultimo.valor)}%` }}>{formatoValor(ultimo.valor, d.unidad)}</span>
          )}
        </div>
        <div className={g.ejeX}>
          {series[0].datos.map((p, i) => visibles[i] && (
            <span key={i} className={i === 0 ? g.xIni : i === n - 1 ? g.xFin : undefined} style={{ left: `${x(i)}%` }}>{p.etiqueta}</span>
          ))}
        </div>
      </div>
    </div>
  )
}

// ── Quesitos: la tarta en perspectiva de «Propiedades de disco» ──────────────────────────────────────

function Quesitos({ d }: { d: G }) {
  const total = d.datos.reduce((s, x) => s + x.valor, 0)
  const porciones = quesitos(d.datos.map((x) => x.valor))
  const pct = (v: number) => `${formatoNumero(Math.round((v / total) * 1000) / 10, 1)} %`
  return (
    <div className={g.quesitos} aria-hidden="true">
      <svg className={g.tarta} viewBox="-4 -4 248 166" role="presentation">
        {porciones.map((p) => p.lado && (
          <g key={`l${p.indice}`}>
            <path d={p.lado} fill={colorDe(d.datos[p.indice], p.indice)} />
            <path d={p.lado} fill="var(--g-tinta)" fillOpacity={0.32} stroke="var(--g-tinta)" strokeWidth={1.6} strokeLinejoin="round" />
          </g>
        ))}
        {porciones.map((p) => (
          <path key={`a${p.indice}`} d={p.arriba} fill={colorDe(d.datos[p.indice], p.indice)} stroke="var(--g-tinta)" strokeWidth={1.6} strokeLinejoin="round" />
        ))}
      </svg>
      <ul className={g.leyenda + ' ' + g.leyendaQ}>
        {d.datos.map((x, i) => (
          <li key={i}>
            <i className={g.chip} style={css({ '--c': colorDe(x, i) })} />
            <span>{x.etiqueta}</span>
            <b>{formatoValor(x.valor, d.unidad)}{d.unidad !== '%' && <small> · {pct(x.valor)}</small>}</b>
          </li>
        ))}
      </ul>
    </div>
  )
}

// ── Comparar: columnas grandes, como «Deuda y producción» de los vídeos ──────────────────────────────

// Todas del mismo azul (el rojo es solo para la que lleva «destacado», como en los vídeos). La más alta llega al 84 %:
// encima queda sitio para su cifra.
function Comparar({ d }: { d: G }) {
  const max = Math.max(...d.datos.map((x) => x.hasta ?? x.valor)) / 0.84
  const [a, b] = d.datos
  const veces = d.relacion && a && b && Math.min(a.valor, b.valor) > 0 ? Math.max(a.valor, b.valor) / Math.min(a.valor, b.valor) : null
  return (
    <div className={g.comparar} aria-hidden="true" style={css({ '--n': d.datos.length })}>
      {veces && <span className={g.veces}>≈ {formatoNumero(Math.round(veces * 10) / 10, 1)} ×</span>}
      <div className={g.columnas}>
        {d.datos.map((x, i) => (
          <div key={i} className={g.col}>
            <div className={g.colPlano}>
              <span className={g.colVal} style={{ bottom: `${((x.hasta ?? x.valor) / max) * 100}%` }}>{formatoDato(x, d.unidad)}</span>
              <i className={g.colBarra} style={css({ height: `max(${(x.valor / max) * 100}%, ${x.valor ? 3 : 0}px)`, '--c': colorDe(x, 0) })} />
              {x.hasta !== undefined && (
                <i className={g.colTramo} style={css({ bottom: `${(x.valor / max) * 100}%`, height: `${((x.hasta - x.valor) / max) * 100}%`, '--c': colorDe(x, 0) })} />
              )}
            </div>
            <span className={g.colEtq}>{x.etiqueta}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Tabla: la vista «Detalles» del Explorador ────────────────────────────────────────────────────────

function Tabla({ d }: { d: G }) {
  const columnas = d.columnas.length ? d.columnas : ['Concepto', d.unidad ? `Valor (${d.unidad})` : 'Valor']
  const filas: ReactNode[][] = d.filas.length
    ? d.filas.map((f) => f.map((c) => (typeof c === 'number' ? formatoNumero(c) : c)))
    : d.datos.map((x) => [x.etiqueta, x.hasta === undefined ? formatoNumero(x.valor) : `${formatoNumero(x.valor)}-${formatoNumero(x.hasta)}`])
  const numerica = columnas.map((_, k) => (d.filas.length ? d.filas.every((f) => typeof f[k] === 'number' || f[k] === '') : k > 0))
  return (
    <div className={g.tablaCaja} tabIndex={0} role="region" aria-label="Tabla del gráfico (se desplaza de lado)">
      <table className={g.tabla}>
        <thead><tr>{columnas.map((c, k) => <th key={k} scope="col" className={numerica[k] ? g.num : undefined}>{c}</th>)}</tr></thead>
        <tbody>
          {filas.map((f, i) => (
            <tr key={i}>{f.map((c, k) => (k === 0
              ? <th key={k} scope="row">{c}</th>
              : <td key={k} className={numerica[k] ? g.num : undefined}>{c}</td>))}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ── Cifra: uno a tres números grandes (la pizarra de los vídeos) ─────────────────────────────────────

function Cifra({ d }: { d: G }) {
  return (
    <div className={g.cifras}>
      {d.datos.map((x, i) => (
        <p key={i} className={g.cifra}>
          <span className={`${g.cifraNum} ${x.destacado ? g.cifraAlarma : ''}`}>{formatoDato(x, d.unidad)}</span>
          <span className={g.cifraEtq}>{x.etiqueta}</span>
        </p>
      ))}
    </div>
  )
}

// ── Los datos, para lectores de pantalla ─────────────────────────────────────────────────────────────

function TablaOculta({ d }: { d: G }) {
  const series: Serie[] = d.series.length ? d.series : [{ nombre: d.unidad ? `Valor (${d.unidad})` : 'Valor', datos: d.datos }]
  return (
    <div className={g.sr}><table>
      <thead><tr><th scope="col">Dato</th>{series.map((s, k) => <th key={k} scope="col">{s.nombre}</th>)}</tr></thead>
      <tbody>
        {series[0].datos.map((x, i) => (
          <tr key={i}><th scope="row">{x.etiqueta}</th>{series.map((s, k) => <td key={k}>{formatoDato(s.datos[i], d.unidad)}</td>)}</tr>
        ))}
      </tbody>
    </table></div>
  )
}
