// Baja el audio de los reels elegidos por el radar con la sesión del Chrome abierto (lo mismo que hace ig-research:
// las cookies salen del Chrome por CDP a un fichero temporal del proyecto, que se borra al acabar, y se le pasan a yt-dlp).
// Uso: node radar/bajar.mjs <proyecto ig-research> <seleccion.json>   → deja <proyecto>/transcripts/<postId>.m4a
import { existsSync, readFileSync, rmSync } from 'fs';
import { homedir } from 'os';
import { join } from 'path';
import { pathToFileURL } from 'url';

const SKILL = process.env.IG_RESEARCH_DIR || join(homedir(), '.claude/skills/ig-research');
const { proyecto, puerto, exportarCookies, ytdlp } = await import(pathToFileURL(join(SKILL, 'scripts/comun.js')).href);

const [nombre, seleccionArg] = process.argv.slice(2);
const dir = proyecto(nombre);
const elegidos = JSON.parse(readFileSync(seleccionArg, 'utf8'));
const cookies = join(dir, '.cookies.txt');
let ok = 0, ya = 0;
try {
  await exportarCookies(puerto(dir), cookies);   // si no hay sesión, sale con 1 y su mensaje
  for (const e of elegidos) {
    const f = join(dir, 'transcripts', `${e.postId}.m4a`);
    if (existsSync(f) || existsSync(join(dir, 'transcripts', `${e.postId}.txt`))) { ya++; continue; }
    ytdlp(['--format', 'worstaudio', '--no-warnings', '--quiet', '--cookies', cookies, '-o', f, e.url], 90000);
    if (existsSync(f)) ok++;
    process.stdout.write(existsSync(f) ? 'a' : 'x');
  }
} finally {
  rmSync(cookies, { force: true });
}
console.log(`\n${JSON.stringify({ bajados: ok, ya_estaban: ya, total: elegidos.length })}`);
