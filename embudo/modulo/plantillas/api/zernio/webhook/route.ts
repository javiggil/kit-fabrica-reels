// Webhook de Zernio para el Instagram de la cuenta: comentarios, DMs y el estado de los Reels programados.
// El código vive en lib/embudo/rutas.ts (lo pone instalar_en.py de fabrica-reels/embudo; no se edita aquí).
export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'
export const maxDuration = 60

export { webhookZernio as POST } from '__EMBUDO__/rutas'
