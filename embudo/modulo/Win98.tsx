// El tema win98 de /guia y /privacidad (EMBUDO_TEMA=win98): el escritorio de los vídeos (cielo, nubes y prado, como
// plantillas/fondos/prado-win98, en SVG ligero y sin imágenes), la guía en ventanas de Windows 98, un índice que lleva a
// cada apartado y la barra de tareas fija abajo con «Inicio», «<marca>.exe» y la hora. Primero el móvil (360-430 px).
// Componentes de servidor: ni una línea de JavaScript en el navegador (los enlaces del índice son anclas).
import type { ReactNode } from 'react'
import type { Config } from './config'
import { Bloques } from './Cuerpo'
import { variablesFuentes } from './fuentes'
import { bloques, secciones } from './markdown'
import { leerGrafico } from './graficos'
import Pix, { type NombrePix } from './Pix'
import w from './win98.module.css'

const dos = (n: number) => String(n).padStart(2, '0')
const hora = (zona: string) => new Intl.DateTimeFormat('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: zona }).format(new Date())
const CLASES = { prosa: w.prosa, tabla: w.tabla, subtitulo: w.h3, codigo: w.codigo }

// ── El escritorio (fondo fijo) ───────────────────────────────────────────────────────────────────────
// Las mismas capas que fondo.js (lejos, colina con su brillo y prado con hierba), con las ondas calculadas aquí una vez

const ANCHO = 1600, ALTO = 420
function onda(base: number, ondas: [number, number, number][]) {
  let d = `M0 ${ALTO} `
  for (let x = 0; x <= ANCHO; x += 20) {
    let y = base
    for (const [a, k, f] of ondas) y += a * Math.sin((2 * Math.PI * k * x) / ANCHO + f)
    d += `L${x} ${y.toFixed(1)} `
  }
  return d + `L${ANCHO} ${ALTO} Z`
}
const LEJOS = onda(150, [[26, 2, 0.4], [14, 5, 1.3], [6, 9, 2.2]])
const COLINA = onda(212, [[46, 1, 0.9], [20, 3, 2.0], [7, 7, 0.4]])
const PRADO = onda(312, [[20, 2, 2.5], [9, 5, 0.2]])
const NUBES: [number, number, number][] = [[170, 120, 0.8], [640, 250, 0.55], [1080, 95, 0.95], [1450, 270, 0.62]]
const parada = (v: string) => ({ stopColor: `var(${v})` })

function Escritorio() {
  return (
    <div className={w.escritorio} aria-hidden="true">
      <div className={w.sol} />
      <svg className={w.nubes} viewBox="0 0 1600 560" preserveAspectRatio="xMidYMin slice">
        <defs>
          <linearGradient id="w98-nube" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style={parada('--w-nube')} /><stop offset="0.7" style={parada('--w-nube')} /><stop offset="1" style={parada('--w-nube-base')} />
          </linearGradient>
        </defs>
        {NUBES.map(([x, y, k], i) => (
          <g key={i} transform={`translate(${x} ${y}) scale(${k})`} fill="url(#w98-nube)">
            <ellipse cx="0" cy="40" rx="190" ry="46" /><circle cx="-90" cy="10" r="62" /><circle cx="-10" cy="-30" r="86" />
            <circle cx="90" cy="0" r="70" /><circle cx="160" cy="28" r="44" /><circle cx="-160" cy="34" r="40" />
          </g>
        ))}
      </svg>
      <svg className={w.colinas} viewBox={`0 0 ${ANCHO} ${ALTO}`} preserveAspectRatio="xMidYMax slice">
        <defs>
          <linearGradient id="w98-lejos" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style={parada('--w-lejos-1')} /><stop offset="0.25" style={parada('--w-lejos-2')} /><stop offset="1" style={parada('--w-lejos-3')} />
          </linearGradient>
          <linearGradient id="w98-colina" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style={parada('--w-colina-1')} /><stop offset="0.12" style={parada('--w-colina-2')} />
            <stop offset="0.45" style={parada('--w-colina-3')} /><stop offset="1" style={parada('--w-colina-4')} />
          </linearGradient>
          <linearGradient id="w98-prado" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style={parada('--w-prado-1')} /><stop offset="0.3" style={parada('--w-prado-2')} /><stop offset="1" style={parada('--w-prado-3')} />
          </linearGradient>
          <pattern id="w98-hierba" width="26" height="22" patternUnits="userSpaceOnUse">
            <path d="M4 22 L7 12 M13 22 L15 14 M21 22 L19 11" style={{ stroke: 'var(--w-hierba)' }} strokeWidth="2.4" opacity="0.3" />
          </pattern>
        </defs>
        <path d={LEJOS} fill="url(#w98-lejos)" />
        <path d={COLINA} fill="url(#w98-colina)" />
        <path d={COLINA} fill="url(#w98-hierba)" />
        <ellipse cx="420" cy="196" rx="300" ry="34" style={{ fill: 'var(--w-colina-luz)' }} opacity="0.35" />
        <ellipse cx="1240" cy="240" rx="240" ry="30" style={{ fill: 'var(--w-colina-luz)' }} opacity="0.3" />
        <path d={PRADO} fill="url(#w98-prado)" />
        <path d={PRADO} fill="url(#w98-hierba)" />
      </svg>
    </div>
  )
}

// ── Piezas de Windows ────────────────────────────────────────────────────────────────────────────────

type PropsVentana = {
  barra: string; icono: NombrePix; children: ReactNode; id?: string; etiqueta?: string; className?: string
  cuerpo?: string; pie?: ReactNode; como?: 'section' | 'header' | 'nav' | 'article' | 'div'
}

function Ventana({ barra, icono, children, id, etiqueta, className, cuerpo, pie, como: Tag = 'section' }: PropsVentana) {
  return (
    <Tag id={id} className={`${w.ventana} ${className ?? ''}`} aria-labelledby={etiqueta}>
      <div className={w.barra} aria-hidden="true">
        <Pix nombre={icono} px={2} />
        <span className={w.barraTexto}>{barra}</span>
        <span className={w.botones}><i>_</i><i>□</i><i>×</i></span>
      </div>
      <div className={cuerpo ?? w.papel}>{children}</div>
      {pie}
    </Tag>
  )
}

function BarraTareas({ c, programa }: { c: Config; programa: string }) {
  const exe = `${c.nombreWeb || c.marca || 'Guia'}.exe`
  return (
    <nav className={w.tareas} aria-label="Barra de tareas">
      <a href="#arriba" className={w.boton95 + ' ' + w.inicio}><Pix nombre="logo" px={2} />Inicio</a>
      <a href={programa} className={w.boton95 + ' ' + w.programa} aria-current="page">
        <Pix nombre="documento" px={1} /><span>{exe}</span>
      </a>
      <span className={w.reloj}><time>{hora(c.zona)}</time></span>
    </nav>
  )
}

function Pie({ c, privacidad }: { c: Config; privacidad: boolean }) {
  return (
    <footer className={w.pie}>
      {c.avisoLegal && <p className={w.avisoLegal}><span>{c.avisoLegal}</span></p>}
      {privacidad && <p><a href={c.enlacePrivacidad} className={w.enlacePie}>Privacidad y baja</a></p>}
    </footer>
  )
}

function Raiz({ c, programa, children }: { c: Config; programa: string; children: ReactNode }) {
  return (
    <div className={`${w.raiz} ${variablesFuentes}`}>
      <Escritorio />
      <div className={w.pantalla} id="arriba">{children}</div>
      <BarraTareas c={c} programa={programa} />
    </div>
  )
}

// ── La guía ──────────────────────────────────────────────────────────────────────────────────────────

// Los que se pintan de verdad (un bloque roto no cuenta)
const cuantosGraficos = (cuerpo: string) => bloques(cuerpo).filter((b) => b.tipo === 'grafico' && leerGrafico(b.crudo).ok).length

type Parte = { id: string; tipo: 'apartado' | 'fuentes' | 'aviso' | 'otra'; titulo: string; num: number | null; cuerpo: string; graficos: number }

function partes(md: string) {
  const secs = secciones(md)
  const intro = secs.find((s) => !s.titulo)?.cuerpo ?? ''
  const lista: Parte[] = secs.filter((s) => s.titulo).map((s, i) => {
    const m = s.titulo.match(/^(\d+)[.)]\s+(.*)$/)
    const graficos = cuantosGraficos(s.cuerpo)
    if (m) return { id: `apartado-${m[1]}`, tipo: 'apartado', titulo: m[2], num: Number(m[1]), cuerpo: s.cuerpo, graficos }
    if (/^fuentes\b/i.test(s.titulo)) return { id: 'fuentes', tipo: 'fuentes', titulo: s.titulo, num: null, cuerpo: s.cuerpo, graficos }
    if (/^aviso\b/i.test(s.titulo)) return { id: 'aviso', tipo: 'aviso', titulo: s.titulo, num: null, cuerpo: s.cuerpo, graficos }
    return { id: `seccion-${i + 1}`, tipo: 'otra', titulo: s.titulo, num: null, cuerpo: s.cuerpo, graficos }
  })
  // ids repetidos (dos «## 3.») no rompen las anclas: el segundo lleva su puesto
  const vistos = new Set<string>()
  for (const [i, p] of lista.entries()) { if (vistos.has(p.id)) p.id = `${p.id}-${i + 1}`; vistos.add(p.id) }
  return { intro, lista }
}

const palabras = (md: string) => md.replace(/```[\s\S]*?```/g, ' ').replace(/^---[\s\S]*?---/, ' ').split(/\s+/).filter(Boolean).length

export function GuiaWin98({ c, titulo, palabra, md }: { c: Config; titulo: string; palabra: string; md: string }) {
  const { intro, lista } = partes(md)
  const apartados = lista.filter((p) => p.tipo === 'apartado')
  const nGraficos = lista.reduce((s, p) => s + p.graficos, 0) + cuantosGraficos(intro)
  const minutos = Math.max(1, Math.round(palabras(md) / 220))
  const enIndice = lista.filter((p) => p.tipo !== 'aviso')
  const archivo = `${(palabra || 'guia').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-')}.txt`
  const estado = [
    apartados.length ? `${apartados.length} apartados` : null,
    nGraficos ? `${nGraficos} ${nGraficos === 1 ? 'gráfico' : 'gráficos'}` : null,
    `${minutos} min de lectura`,
  ].filter(Boolean) as string[]

  return (
    <Raiz c={c} programa="#indice">
      <div className={w.rejilla}>
        <Ventana como="header" barra={archivo} icono="documento" className={w.hero} cuerpo={w.papelHero} etiqueta="guia-titulo"
          pie={<div className={w.estado}>{estado.map((t) => <span key={t}>{t}</span>)}</div>}>
          <p className={w.kicker}>{c.firma ? `Guía de ${c.firma}` : c.nombreWeb ? `Guía de ${c.nombreWeb}` : 'Guía'}</p>
          <h1 className={w.h1} id="guia-titulo">{titulo}<span className={w.cursor} aria-hidden="true" /></h1>
          {intro && <Bloques cuerpo={intro} tema="win98" clases={{ ...CLASES, prosa: `${w.prosa} ${w.intro}` }} />}
        </Ventana>

        {enIndice.length > 1 && (
          <Ventana como="nav" id="indice" barra="Índice" icono="carpeta" className={w.indice} cuerpo={w.lista} etiqueta="indice-titulo">
            <h2 className={w.sr} id="indice-titulo">Índice</h2>
            <ol className={w.indiceLista}>
              {enIndice.map((p) => (
                <li key={p.id}>
                  <a href={`#${p.id}`}>
                    <span className={w.indiceNum} aria-hidden="true">{p.num !== null ? dos(p.num) : <Pix nombre={p.tipo === 'fuentes' ? 'lupa' : 'documento'} px={2} />}</span>
                    <span className={w.indiceTexto}>{p.titulo}</span>
                    {p.graficos > 0 && <span className={w.indiceGraf} title="Con gráfico"><Pix nombre="grafica" px={2} /><span className={w.sr}> (con gráfico)</span></span>}
                  </a>
                </li>
              ))}
            </ol>
          </Ventana>
        )}

        <div className={w.lectura}>
          {lista.map((p, i) => {
            const siguiente = lista.slice(i + 1).find((x) => x.tipo !== 'aviso')
            if (p.tipo === 'aviso') {
              return (
                <Ventana key={p.id} id={p.id} barra="Aviso" icono="aviso" className={w.dialogo} cuerpo={w.gris} etiqueta={`${p.id}-t`}>
                  <h2 className={w.sr} id={`${p.id}-t`}>{p.titulo}</h2>
                  <div className={w.dialogoFila}>
                    <Pix nombre="aviso" px={3} />
                    <Bloques cuerpo={p.cuerpo} tema="win98" clases={CLASES} />
                  </div>
                </Ventana>
              )
            }
            const barra = p.tipo === 'apartado' && p.num !== null ? `Apartado ${dos(p.num)} de ${dos(apartados.length)}`
              : p.tipo === 'fuentes' ? 'fuentes.txt' : p.titulo
            return (
              <Ventana key={p.id} id={p.id} barra={barra} icono={p.tipo === 'fuentes' ? 'lupa' : 'documento'} etiqueta={`${p.id}-t`}
                className={p.tipo === 'fuentes' ? w.fuentes : undefined}
                pie={(
                  <div className={w.navSeccion}>
                    {enIndice.length > 1 && <a href="#indice" className={w.boton95}><span aria-hidden="true">▲</span> Índice</a>}
                    {siguiente && (
                      <a href={`#${siguiente.id}`} className={w.boton95} aria-label={`Siguiente: ${siguiente.titulo}`}>
                        Siguiente <span aria-hidden="true">▶</span>
                      </a>
                    )}
                  </div>
                )}>
                <h2 className={w.h2} id={`${p.id}-t`}>
                  {p.num !== null && <span className={w.sr}>{p.num}. </span>}{p.titulo}
                </h2>
                <Bloques cuerpo={p.cuerpo} tema="win98" clases={CLASES} />
              </Ventana>
            )
          })}
          <Pie c={c} privacidad />
        </div>
      </div>
    </Raiz>
  )
}

// ── La privacidad ────────────────────────────────────────────────────────────────────────────────────

export function PrivacidadWin98({ c, entrada, bloques: partesPriv }: { c: Config; entrada: ReactNode; bloques: { titulo: string; contenido: ReactNode }[] }) {
  return (
    <Raiz c={c} programa="#arriba">
      <div className={w.rejillaSola}>
        <Ventana como="article" barra="privacidad.txt" icono="candado" className={w.hero} cuerpo={w.papelHero} etiqueta="privacidad-titulo">
          <p className={w.kicker}>{c.nombreWeb || c.marca || 'Privacidad'}</p>
          <h1 className={w.h1} id="privacidad-titulo">Privacidad<span className={w.cursor} aria-hidden="true" /></h1>
          <div className={`${w.prosa} ${w.intro}`}><p>{entrada}</p></div>
          {partesPriv.map((b) => (
            <section key={b.titulo} className={w.bloquePriv}>
              <h2 className={w.h2}>{b.titulo}</h2>
              <div className={w.prosa}>{b.contenido}</div>
            </section>
          ))}
        </Ventana>
        <Pie c={c} privacidad={false} />
      </div>
    </Raiz>
  )
}
