// Los Reels que la fábrica deja programados en Zernio (Bearer FABRICA_SECRET).
// El código vive en lib/embudo/rutas.ts (lo pone instalar-en.sh de fabrica-reels/embudo; no se edita aquí).
export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

export { apuntarPublicacion as POST } from '__EMBUDO__/rutas'
