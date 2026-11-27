// Las letras del tema win98, las de los vídeos (plantillas/dupla/motor/fuentes): IBM Plex Mono para las ventanas, los
// títulos y los números, y Silkscreen (pixel) para las etiquetas cortas. Para leer textos largos en el móvil, Figtree:
// abierta, de buena x, con los números normales (sin ceros tachados) y cursiva de verdad. next/font las descarga al compilar y las sirve
// la propia web: el navegador no llama a Google. Solo se aplican dentro de .raiz del tema win98 (sus variables).
import { Figtree, IBM_Plex_Mono, Silkscreen } from 'next/font/google'

export const mono = IBM_Plex_Mono({ subsets: ['latin'], weight: ['500', '700'], display: 'swap', variable: '--w-fuente-mono' })
export const pixel = Silkscreen({ subsets: ['latin'], weight: ['400'], display: 'swap', preload: false, variable: '--w-fuente-pixel' })
export const lectura = Figtree({ subsets: ['latin'], style: ['normal', 'italic'], display: 'swap', variable: '--w-fuente-texto' })

export const variablesFuentes = `${mono.variable} ${pixel.variable} ${lectura.variable}`
