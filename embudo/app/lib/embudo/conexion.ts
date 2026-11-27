// El enchufe del embudo con la app (ver dependencias.ts): la base, el after() y el registro. Es el ÚNICO archivo de
// lib/embudo/ que es de la app: instalar-en.sh lo crea si no está y no lo vuelve a tocar nunca.
// Esta es la versión por defecto, para una app que no tiene los suyos: Neon con DATABASE_URL y el registro en la
// tabla embudo_registro (y en la consola, que se ve en los logs de Vercel). Si la app ya tiene su `sql` y su
// `registrar` (como un lib/db.ts propio), instalar-en.sh pone en su lugar plantillas/conexion-db-propia.ts.
import { neon } from '@neondatabase/serverless'
import { after as despues } from 'next/server'
import type { Dependencias, Fila } from './dependencias'

let cliente: ReturnType<typeof neon> | null = null

export const sql: Dependencias['sql'] = (strings, ...values) => {
  if (!cliente) {
    if (!process.env.DATABASE_URL) throw new Error('Falta DATABASE_URL')
    cliente = neon(process.env.DATABASE_URL)
  }
  return cliente(strings, ...values) as Promise<Fila[]>
}

export const after: Dependencias['after'] = (tarea) => despues(tarea)

// Nunca lleva secretos ni emails: quien llama ya los ha quitado
export const registrar: Dependencias['registrar'] = async (nivel, mensaje) => {
  console.log(`[${nivel}] ${mensaje}`)
  try {
    await sql`INSERT INTO embudo_registro (nivel, mensaje) VALUES (${nivel}, ${mensaje})`
  } catch (e) {
    console.error('No se pudo registrar', e)
  }
}
