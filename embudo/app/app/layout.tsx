// La cáscara de la app del embudo: nada más que el html. Las páginas (la guía, la privacidad y /) traen su estilo.
import type { Metadata } from 'next'

const nombre = process.env.EMBUDO_NOMBRE_WEB || process.env.EMBUDO_MARCA || 'Guías'

export const metadata: Metadata = { title: nombre }

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <body style={{ margin: 0 }}>{children}</body>
    </html>
  )
}
