// La configuración del embudo: todo lo que cambia de una cuenta a otra (marca, firma, aviso legal, la web, las rutas,
// los textos y los colores) sale de variables de entorno, con valores por defecto neutros. Aquí no hay ningún
// secreto ni ningún dato de una cuenta: se leen de process.env en cada llamada (Vercel los pone).
// Las variables (la lista completa, con lo que hace cada una, en embudo/app/.env.ejemplo):
//   EMBUDO_MARCA          de quién son las «cosas» que se le mandarán («cosas de Ana»). Por defecto, «esta cuenta»
//   EMBUDO_NOMBRE_WEB     cómo se llama la cuenta en la cabecera y el título de /guia y /privacidad (por defecto, la marca)
//   EMBUDO_FIRMA          cómo se presenta el bot («Soy Ana»). Sin firma, no se presenta
//   EMBUDO_AVISO_LEGAL    la línea del pie de la guía y la privacidad («Personajes inventados…»). Sin él, no hay línea
//   EMBUDO_BASE           la URL pública de la web (https://…, sin barra al final). Por defecto, la de producción de Vercel
//   EMBUDO_RUTA_GUIA      dónde vive la guía (/guia). Tiene que ser la misma con la que se instaló (--ruta-guia)
//   EMBUDO_RUTA_PRIVACIDAD  la privacidad: una ruta de la web (/privacidad) o una URL entera de fuera
//   EMBUDO_TAREA          el nombre del vigilante y el prefijo de lo que apunta en el registro (embudo-ig)
//   EMBUDO_ICONO          la imagen de la cabecera (/icon.svg). Sin ella, solo el nombre
//   EMBUDO_COLOR_FONDO, EMBUDO_COLOR_TARJETA, EMBUDO_COLOR_TEXTO, EMBUDO_COLOR_SUAVE, EMBUDO_COLOR_ACENTO
//                         los colores de /guia y /privacidad; con uno puesto, la página deja el modo oscuro automático
//   EMBUDO_TEMA           cómo se ven /guia y /privacidad: «neutro» (por defecto, claro u oscuro según el sistema) o
//                         «win98» (el escritorio de los vídeos: cielo y prado de fondo, ventanas de Windows 98 y barra
//                         de tareas). Los gráficos de las guías salen con los dos
//   EMBUDO_ZONA           la zona de la hora de la barra de tareas del tema win98 (por defecto Europe/Madrid)
//   EMBUDO_TEXTOS         JSON con los textos del bot que cambian (las claves de Textos en reglas.ts)
//   EMBUDO_PRIVACIDAD_RESPONSABLE, EMBUDO_PRIVACIDAD_CONTACTO   los huecos de /privacidad (quién y dónde escribir)
//   ZERNIO_API_KEY, ZERNIO_ACCOUNT_ID, ZERNIO_WEBHOOK_SECRET, ZERNIO_API_URL   el cable con Instagram (zernio.ts)
//   RECURSOS_SECRET, FABRICA_SECRET, CRON_SECRET   los Bearer de la fábrica y del cron (rutas.ts)
import { mezclarTextos, textosPorDefecto, type Textos } from './reglas'

const env = (k: string) => (process.env[k] ?? '').trim()

// «guia», «/guia/» o «/recursos/guia» → «/guia», «/recursos/guia»
export const normalizarRuta = (r: string) => `/${r.replace(/^\/+|\/+$/g, '')}`

function base() {
  const b = env('EMBUDO_BASE')
    || (process.env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}` : 'http://localhost:3000')
  return b.replace(/\/+$/, '')
}

// EMBUDO_TEXTOS se parsea una vez por valor: un JSON roto deja los textos de por defecto y un aviso en la consola
let textosCache: { clave: string; textos: Textos } | null = null
function textos(marca: string, firma: string): Textos {
  const crudo = env('EMBUDO_TEXTOS')
  const clave = `${marca}\u0000${firma}\u0000${crudo}`
  if (textosCache?.clave === clave) return textosCache.textos
  let extra: unknown = null
  if (crudo) {
    try { extra = JSON.parse(crudo) } catch { console.error('EMBUDO_TEXTOS no es un JSON válido: se usan los textos de por defecto') }
  }
  const t = mezclarTextos(textosPorDefecto({ marca, firma }), extra)
  textosCache = { clave, textos: t }
  return t
}

export type Tema = 'neutro' | 'win98'
export const TEMAS: readonly Tema[] = ['neutro', 'win98']

function zona() {
  const z = env('EMBUDO_ZONA') || 'Europe/Madrid'
  try { new Intl.DateTimeFormat('es-ES', { timeZone: z }); return z } catch { return 'Europe/Madrid' }
}

export type Colores = { fondo: string; tarjeta: string; texto: string; suave: string; acento: string }

// Los de por defecto (claro) de embudo.module.css; si la cuenta pone alguno, se completan con estos
export const COLORES_CLAROS: Colores = { fondo: '#f7f7f5', tarjeta: '#ffffff', texto: '#1c1c1e', suave: '#6b6b70', acento: '#2a6df4' }

function colores(): Colores | null {
  const c = {
    fondo: env('EMBUDO_COLOR_FONDO'), tarjeta: env('EMBUDO_COLOR_TARJETA'), texto: env('EMBUDO_COLOR_TEXTO'),
    suave: env('EMBUDO_COLOR_SUAVE'), acento: env('EMBUDO_COLOR_ACENTO'),
  }
  if (!Object.values(c).some(Boolean)) return null
  // Solo colores CSS sencillos (#hex, rgb(), hsl(), un nombre): van a un style y no pueden colar nada más
  const limpio = (v: string, def: string) => (/^(#[0-9a-f]{3,8}|(rgb|hsl)a?\([\d\s.,%/]+\)|[a-z]{3,20})$/i.test(v) ? v : def)
  return {
    fondo: limpio(c.fondo, COLORES_CLAROS.fondo), tarjeta: limpio(c.tarjeta, COLORES_CLAROS.tarjeta),
    texto: limpio(c.texto, COLORES_CLAROS.texto), suave: limpio(c.suave, COLORES_CLAROS.suave), acento: limpio(c.acento, COLORES_CLAROS.acento),
  }
}

export function config() {
  const marca = env('EMBUDO_MARCA')
  const firma = env('EMBUDO_FIRMA')
  const web = base()
  const rutaGuia = normalizarRuta(env('EMBUDO_RUTA_GUIA') || '/guia')
  const priv = env('EMBUDO_RUTA_PRIVACIDAD') || '/privacidad'
  const urlPrivacidad = /^https?:\/\//.test(priv) ? priv : `${web}${normalizarRuta(priv)}`
  return {
    marca,
    firma,
    // El nombre de la web: el de la cabecera y el título de las páginas (Mi Marca)
    nombreWeb: env('EMBUDO_NOMBRE_WEB') || marca,
    avisoLegal: env('EMBUDO_AVISO_LEGAL'),
    base: web,
    rutaGuia,
    urlGuia: (codigo: string) => `${web}${rutaGuia}/${codigo}`,
    // El enlace a la privacidad dentro de la web (para el pie de la guía): relativo si es nuestra
    enlacePrivacidad: /^https?:\/\//.test(priv) ? priv : normalizarRuta(priv),
    urlPrivacidad,
    tarea: env('EMBUDO_TAREA') || 'embudo-ig',
    tema: (TEMAS as readonly string[]).includes(env('EMBUDO_TEMA').toLowerCase()) ? (env('EMBUDO_TEMA').toLowerCase() as Tema) : 'neutro',
    zona: zona(),
    icono: env('EMBUDO_ICONO'),
    colores: colores(),
    textos: textos(marca, firma),
    privacidad: {
      responsable: env('EMBUDO_PRIVACIDAD_RESPONSABLE') || '[RESPONSABLE]',
      contacto: env('EMBUDO_PRIVACIDAD_CONTACTO') || '[CONTACTO]',
    },
  }
}

export type Config = ReturnType<typeof config>
