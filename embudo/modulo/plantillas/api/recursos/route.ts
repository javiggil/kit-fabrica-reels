// Alta y cambio de los lead magnets (la fábrica, con Bearer RECURSOS_SECRET).
// El código vive en lib/embudo/rutas.ts (lo pone instalar-en.sh de fabrica-reels/embudo; no se edita aquí).
export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

export { altaRecurso as POST } from '__EMBUDO__/rutas'
