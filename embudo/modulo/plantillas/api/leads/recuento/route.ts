// Los leads nuevos por recurso en un rango, sin emails, para el correo diario del motor (Bearer FABRICA_SECRET).
// El código vive en lib/embudo/rutas.ts (lo pone instalar_en.py de fabrica-reels/embudo; no se edita aquí).
export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

export { recuentoLeads as GET } from '__EMBUDO__/rutas'
