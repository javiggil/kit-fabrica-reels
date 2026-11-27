// El enchufe del embudo con la app (ver dependencias.ts), para una app que ya tiene su lib/db.ts con `sql` y
// `registrar`: el embudo usa su base y su registro, y el after() de next/server.
// Lo puso instalar-en.sh porque encontró ../db con los dos; es de la app y no lo vuelve a tocar.
import { after as despues } from 'next/server'
import { registrar as registrarApp, sql as sqlApp } from '../db'
import type { Dependencias } from './dependencias'

export const sql: Dependencias['sql'] = sqlApp
export const after: Dependencias['after'] = (tarea) => despues(tarea)
export const registrar: Dependencias['registrar'] = (nivel, mensaje) => registrarApp(nivel, mensaje)
