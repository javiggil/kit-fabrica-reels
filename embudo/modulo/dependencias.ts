// Lo único que el embudo pide a la app donde vive: una base Postgres (el tag `sql` de @neondatabase/serverless o uno
// con la misma forma), el `after` de next/server (trabajar después de contestar al webhook) y un `registrar()` para
// los avisos y errores (nunca con emails: el embudo ya los quita con sinEmails()). Lo da conexion.ts, el enchufe.

export type Fila = Record<string, any>

// sql`SELECT … WHERE key = ${key}` → las filas
export type Sql = (strings: TemplateStringsArray, ...values: unknown[]) => Promise<Fila[]>

export type Nivel = 'info' | 'aviso' | 'error'

export type Dependencias = {
  sql: Sql
  after: (tarea: () => Promise<unknown>) => void
  registrar: (nivel: Nivel, mensaje: string) => Promise<unknown>
}
