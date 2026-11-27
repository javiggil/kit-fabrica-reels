// El vigilante del embudo, cada 10 min por el cron de Vercel (Bearer CRON_SECRET): Reels sin publicar y comentarios
// con la palabra que el webhook no atendió. El código vive en lib/embudo/vigilante.ts (lo pone instalar_en.py).
export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'
export const maxDuration = 60

export { vigilar as GET } from '__EMBUDO__/rutas'
