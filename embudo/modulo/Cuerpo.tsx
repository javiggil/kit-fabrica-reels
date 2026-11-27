// El cuerpo de una guía: el markdown del magnet (markdown.ts) pintado en tarjetas, una por sección (tema neutro; el
// tema win98 usa Bloques desde Win98.tsx). Todo es texto de React: nunca HTML crudo, y los enlaces solo http(s). Los
// bloques ```grafico los pinta Grafico.tsx. Componentes de servidor: no mandan JavaScript al navegador.
import type { ReactNode } from 'react'
import type { Tema } from './config'
import Grafico from './Grafico'
import { bloques, enLinea, secciones } from './markdown'
import e from './embudo.module.css'

export function Linea({ t }: { t: string }) {
  return (
    <>
      {enLinea(t).map((p, i): ReactNode =>
        p.tipo === 'negrita' ? <b key={i}>{p.texto}</b>
          : p.tipo === 'cursiva' ? <i key={i}>{p.texto}</i>
            : p.tipo === 'enlace' ? <a key={i} href={p.href} target="_blank" rel="noopener noreferrer">{p.texto}</a>
              : p.texto)}
    </>
  )
}

// Un párrafo que es solo una negrita es un «### » del magnet: un subtítulo
const subtitulo = (t: string) => /^\*\*[^*]+\*\*$/.test(t.trim()) ? t.trim().slice(2, -2) : null

type Clases = { prosa: string; tabla: string; subtitulo?: string; codigo?: string }

export function Bloques({ cuerpo, tema, clases }: { cuerpo: string; tema: Tema; clases: Clases }) {
  return (
    <div className={clases.prosa}>
      {bloques(cuerpo).map((b, i) => {
        if (b.tipo === 'grafico') return <Grafico key={i} crudo={b.crudo} tema={tema} />
        if (b.tipo === 'codigo') return <pre key={i} className={clases.codigo}>{b.texto}</pre>
        if (b.tipo === 'tabla') {
          return (
            <div key={i} className={clases.tabla} tabIndex={0} role="region" aria-label="Tabla (se desplaza de lado)">
              <table>
                <thead><tr>{b.cabeza.map((c, j) => <th key={j} scope="col"><Linea t={c} /></th>)}</tr></thead>
                <tbody>{b.filas.map((f, j) => <tr key={j}>{f.map((c, k) => <td key={k}><Linea t={c} /></td>)}</tr>)}</tbody>
              </table>
            </div>
          )
        }
        if (b.tipo === 'numerada') return <ol key={i}>{b.items.map((t, j) => <li key={j}><Linea t={t} /></li>)}</ol>
        if (b.tipo === 'lista') return <ul key={i}>{b.items.map((t, j) => <li key={j}><Linea t={t} /></li>)}</ul>
        if (b.tipo === 'cita') return <blockquote key={i}><Linea t={b.texto} /></blockquote>
        const sub = clases.subtitulo ? subtitulo(b.texto) : null
        if (sub) return <h3 key={i} className={clases.subtitulo}>{sub}</h3>
        return <p key={i}><Linea t={b.texto} /></p>
      })}
    </div>
  )
}

export default function Cuerpo({ md }: { md: string }) {
  return (
    <>
      {secciones(md).map((s, i) => (
        <section key={i} className={e.tarjeta}>
          {s.titulo && <h2 className={e.subtitulo}>{s.titulo}</h2>}
          <Bloques cuerpo={s.cuerpo} tema="neutro" clases={{ prosa: e.prosa, tabla: e.tabla }} />
        </section>
      ))}
    </>
  )
}
