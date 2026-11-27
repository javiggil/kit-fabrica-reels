// Sincroniza el módulo del embudo (../modulo) dentro de esta app con ../instalar_en.py, en Mac, Windows y Linux.
// Lo lanzan los scripts de package.json (predev, prebuild…). Si la app está fuera del repo (sin ../instalar_en.py),
// no hace nada. El Python: FABRICA_PYTHON, o python3 / python / py del PATH.
import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const app = join(dirname(fileURLToPath(import.meta.url)), '..')
const instalador = join(app, '..', 'instalar_en.py')
if (!existsSync(instalador)) process.exit(0)
const candidatos = process.env.FABRICA_PYTHON ? [process.env.FABRICA_PYTHON] : ['python3', 'python', 'py']
for (const py of candidatos) {
  const r = spawnSync(py, [instalador, app, ...process.argv.slice(2)], { stdio: 'inherit' })
  if (r.error && r.error.code === 'ENOENT') continue
  process.exit(r.status ?? 1)
}
console.error('No encuentro Python (python3, python o py): instálalo o pon FABRICA_PYTHON')
process.exit(1)
