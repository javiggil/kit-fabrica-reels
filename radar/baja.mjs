// Baja un reel de Instagram (o cualquier URL que lea yt-dlp) con las cookies del Chrome del radar (9222).
//   node radar/baja.mjs URL SALIDA.mp4 COOKIES_TEMP.txt   (las cookies se borran al acabar)
import { homedir } from 'os';
import { join } from 'path';
const { exportarCookies } = await import(join(process.env.IG_RESEARCH_DIR || join(homedir(), '.claude/skills/ig-research'), 'scripts/comun.js'));
import { execFileSync } from 'child_process';
import { rmSync } from 'fs';
const [url, out, ck] = process.argv.slice(2);
await exportarCookies(9222, ck);
try { execFileSync('yt-dlp', ['--no-warnings', '--cookies', ck, '-f', 'best', '-o', out, url], { stdio: 'inherit' }); }
finally { rmSync(ck, { force: true }); }
