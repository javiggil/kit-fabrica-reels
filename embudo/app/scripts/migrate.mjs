// Aplica db/schema.sql contra DATABASE_URL. Uso: DATABASE_URL=... npm run db:migrate
// Es idempotente (todo es IF NOT EXISTS): se puede repetir tras cada cambio del esquema.
import { readFileSync } from 'node:fs'
import { neon } from '@neondatabase/serverless'

const seco = process.argv.includes('--dry-run')
// Fuera los comentarios primero (también los de final de línea), luego una sentencia por `;`
const statements = readFileSync(new URL('../db/schema.sql', import.meta.url), 'utf8')
  .replace(/--.*$/gm, '').split(/;\s*$/m).map(s => s.trim()).filter(Boolean)
if (seco) {
  console.log(`--dry-run: ${statements.length} sentencias, sin tocar la base`)
  process.exit(0)
}
const url = process.env.DATABASE_URL_UNPOOLED || process.env.DATABASE_URL
if (!url) { console.error('Falta DATABASE_URL'); process.exit(1) }
const sql = neon(url)
for (const s of statements) await sql.query(s)
console.log(`Esquema aplicado (${statements.length} sentencias)`)
