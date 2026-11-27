// Las dos páginas del embudo: la guía de un vídeo (el lead magnet, <ruta-guia>/<12 hex>) y la privacidad. Los
// page.tsx de la app solo las reexportan (plantillas/ los pone instalar_en.py). Sin piezas de la app: su propio
// markdown (Cuerpo.tsx) y su propio estilo (embudo.module.css). La marca, el aviso legal y los colores, de config.ts.
// Con EMBUDO_TEMA=win98, las dos se pintan con el tema de los vídeos (Win98.tsx); los gráficos salen con los dos.
import type { Metadata } from 'next'
import { notFound } from 'next/navigation'
import { connection } from 'next/server'
import { cache, type CSSProperties, type ReactNode } from 'react'
import { config } from './config'
import { sql } from './conexion'
import Cuerpo from './Cuerpo'
import e from './embudo.module.css'
import { codigoValido } from './reglas'
import { GuiaWin98, PrivacidadWin98 } from './Win98'

// Que no se indexe: además de esto, la cabecera X-Robots-Tag de next.config (la ve también un `curl -I`)
const NOINDEX: Metadata['robots'] = { index: false, follow: false, nocache: true, googleBot: { index: false, follow: false } }

const titulo = (t: string) => {
  const nombre = config().nombreWeb
  return t && nombre ? `${t} · ${nombre}` : t || nombre || 'Guía'
}

// La cáscara de las dos: colores, cabecera con el nombre de la cuenta y pie con el aviso legal
function Marco({ etiqueta, pie, children }: { etiqueta: string; pie?: ReactNode; children: ReactNode }) {
  const c = config()
  const estilo = c.colores
    ? ({ '--fondo': c.colores.fondo, '--tarjeta': c.colores.tarjeta, '--texto': c.colores.texto, '--suave': c.colores.suave,
      '--acento': c.colores.acento, colorScheme: 'light' } as CSSProperties)
    : undefined
  return (
    <div className={e.raiz} style={estilo}>
      <main className={e.columna}>
        <a href="/" className={e.cabecera}>
          {c.icono && <img src={c.icono} alt="" width={44} height={44} />}
          <span className={e.etiqueta}>{etiqueta}</span>
        </a>
        {children}
        <footer className={e.pie}>
          {c.avisoLegal && <span>{c.avisoLegal}</span>}
          {pie}
        </footer>
      </main>
    </div>
  )
}

// ── La guía ──────────────────────────────────────────────────────────────────────────────────────────
// Se lee de la base en cada visita, así existe en cuanto la fábrica la da de alta con POST /api/recursos, sin push ni
// deploy. No se indexa y no sale en ningún sitemap. 404 si el código no existe o el recurso está apagado.

type Guia = { titulo: string; cuerpo_md: string; palabra: string | null }

// Una sola consulta por visita aunque la pidan la metadata y la página
const guia = cache(async (codigo: string): Promise<Guia | null> => {
  if (!codigoValido(codigo)) return null
  const [r] = await sql`SELECT titulo, cuerpo_md, palabra FROM recursos WHERE codigo = ${codigo} AND activo`
  return (r as Guia) ?? null
})

type PropsGuia = { params: Promise<{ codigo: string }> }

export async function metadataGuia({ params }: PropsGuia): Promise<Metadata> {
  const g = await guia((await params).codigo)
  return { title: titulo(g?.titulo ?? ''), robots: NOINDEX }
}

export async function PaginaGuia({ params }: PropsGuia) {
  const g = await guia((await params).codigo)
  if (!g) notFound()
  const c = config()
  if (c.tema === 'win98') return <GuiaWin98 c={c} titulo={g.titulo} palabra={g.palabra ?? ''} md={g.cuerpo_md} />
  return (
    <Marco etiqueta={c.nombreWeb ? `${c.nombreWeb} · guía` : 'Guía'} pie={<a href={c.enlacePrivacidad}>Privacidad y baja</a>}>
      <h1 className={e.titulo}>{g.titulo}</h1>
      <Cuerpo md={g.cuerpo_md} />
    </Marco>
  )
}

// ── La privacidad ────────────────────────────────────────────────────────────────────────────────────
// Quién trata los emails, para qué y cómo darse de baja. Los huecos (responsable y contacto) salen de
// EMBUDO_PRIVACIDAD_RESPONSABLE y EMBUDO_PRIVACIDAD_CONTACTO: esos datos van en las variables de Vercel, nunca en el
// repo. Sin ellos se ven [RESPONSABLE] y [CONTACTO], como recordatorio de que faltan.

export async function metadataPrivacidad(): Promise<Metadata> {
  return { title: titulo('Privacidad') }
}

function Bloque({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className={e.tarjeta}>
      <h2 className={e.subtitulo}>{titulo}</h2>
      <div className={e.prosa}>{children}</div>
    </section>
  )
}

// El texto, una vez para los dos temas
function textoPrivacidad(c: ReturnType<typeof config>) {
  const { responsable, contacto } = c.privacidad
  const de = c.marca || 'esta cuenta'
  const chat = c.firma || c.marca
  const entrada = `Cuando comentas la palabra de un vídeo de ${de} y nos dejas tu email por mensaje directo, guardamos unos pocos datos. Aquí está cuáles, para qué y cómo borrarte.`
  const bloques: { titulo: string; contenido: ReactNode }[] = [
    { titulo: 'Quién los trata', contenido: (
      <>
        <p>Responsable: {responsable}.</p>
        <p>Contacto para cualquier cosa de tus datos: {contacto}.</p>
      </>
    ) },
    { titulo: 'Qué guardamos', contenido: (
      <>
        <ul>
          <li>Tu email.</li>
          <li>Tu usuario de Instagram y el identificador que Instagram da a nuestra conversación.</li>
          <li>Qué guía pediste y cuándo nos diste el email.</li>
        </ul>
        <p>Nada más: ni datos bancarios, ni lo que escribes aparte de lo necesario para mandarte la guía.</p>
      </>
    ) },
    { titulo: 'Para qué', contenido: (
      <>
        <ul>
          <li>Mandarte la guía que pediste.</li>
          <li>Escribirte más adelante con cosas de {de} (guías nuevas y novedades). Es lo que aceptas al dejarnos el email después de nuestro aviso.</li>
        </ul>
        <p>La base es tu consentimiento. Puedes retirarlo cuando quieras y no te afecta para nada: la guía es tuya igual.</p>
      </>
    ) },
    { titulo: 'Cómo darte de baja', contenido: (
      <>
        <ul>
          <li>Escribe <b>BAJA</b> en el chat de Instagram{chat ? ` con ${chat}` : ''}, o</li>
          <li>escríbenos a {contacto}.</li>
        </ul>
        <p>Desde ese momento no te mandamos nada más.</p>
      </>
    ) },
    { titulo: 'Cuánto tiempo y con quién', contenido: (
      <>
        <p>Al darte de baja dejamos de escribirte, pero guardamos tu email marcado como baja para no volver a apuntarte. Si quieres que lo borremos todo, escríbenos a {contacto}. No vendemos tus datos ni se los damos a nadie para su publicidad.</p>
        <p>Para funcionar usamos proveedores que los tratan por encargo nuestro: Instagram (Meta) y Zernio para los mensajes, Vercel para la web y Neon para la base de datos. Algunos pueden estar fuera de la Unión Europea; en ese caso, con las garantías que pide la ley.</p>
      </>
    ) },
    { titulo: 'Tus derechos', contenido: (
      <p>Puedes pedir ver, corregir, llevarte o borrar tus datos, oponerte a su uso o limitarlo, escribiendo a {contacto}. Si crees que no lo hacemos bien, puedes reclamar ante la Agencia Española de Protección de Datos (aepd.es).</p>
    ) },
  ]
  return { entrada, bloques }
}

export async function PaginaPrivacidad() {
  const c = config()
  const { entrada, bloques } = textoPrivacidad(c)
  if (c.tema === 'win98') {
    await connection()   // la hora de la barra de tareas: la de cada visita, no la del build
    return <PrivacidadWin98 c={c} entrada={entrada} bloques={bloques} />
  }
  return (
    <Marco etiqueta={c.nombreWeb || 'Privacidad'}>
      <h1 className={e.titulo}>Privacidad</h1>
      <p className={e.entrada}>{entrada}</p>
      {bloques.map((b) => <Bloque key={b.titulo} titulo={b.titulo}>{b.contenido}</Bloque>)}
    </Marco>
  )
}
