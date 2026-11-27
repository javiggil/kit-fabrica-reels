// La guía de un vídeo (el lead magnet): <ruta-guia>/<12 hex>, leída de la base en cada visita y sin indexar.
// El código vive en lib/embudo/paginas.tsx (lo pone instalar_en.py de fabrica-reels/embudo; no se edita aquí).
export const dynamic = 'force-dynamic'

export { PaginaGuia as default, metadataGuia as generateMetadata } from '__EMBUDO__/paginas'
