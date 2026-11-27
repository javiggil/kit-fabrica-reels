// Preflight del radar: ¿hay un Chrome con depuración remota y con la sesión de Instagram iniciada?
// Solo comprueba: no navega, no abre pestañas, no escribe cookies en ningún sitio ni imprime sus valores.
// Es la misma comprobación que hace ig-research (scripts/comun.js → exportarCookies: cookie «sessionid»).
// Uso: node radar/sesion_ig.mjs [puerto]   → una línea JSON; sale con 0 (bien), 3 (sin Chrome) o 4 (sin sesión)
import { createRequire } from 'module';
import { existsSync, readFileSync } from 'fs';
import { homedir } from 'os';
import { join } from 'path';

const SKILL = process.env.IG_RESEARCH_DIR || join(homedir(), '.claude/skills/ig-research');
const require = createRequire(join(SKILL, 'package.json'));
let CDP;
try {
  CDP = require('chrome-remote-interface');
} catch {
  console.log(JSON.stringify({ ok: false, motivo: 'ig-research', detalle: `no encuentro chrome-remote-interface en ${SKILL}/node_modules` }));
  process.exit(5);
}

// el mismo puerto que usa scrape.js: ~/.browser-tools/port si existe; si no, el que se pase o 9222
function puerto() {
  if (process.argv[2]) return +process.argv[2];
  const f = join(homedir(), '.browser-tools', 'port');
  if (existsSync(f)) { const p = parseInt(readFileSync(f, 'utf8')); if (p) return p; }
  return 9222;
}

const port = puerto();
let tabs;
try {
  tabs = await CDP.List({ port });
} catch {
  console.log(JSON.stringify({ ok: false, motivo: 'chrome', puerto: port }));
  process.exit(3);
}
const pagina = tabs.find(t => t.type === 'page' && String(t.url).includes('instagram.com')) || tabs.find(t => t.type === 'page');
if (!pagina) {
  console.log(JSON.stringify({ ok: false, motivo: 'chrome', puerto: port, detalle: 'Chrome abierto pero sin ninguna pestaña' }));
  process.exit(3);
}
let c;
try {
  c = await CDP({ port, target: pagina.id });
  const { cookies } = await c.Network.getCookies({ urls: ['https://www.instagram.com/', 'https://i.instagram.com/'] });
  const s = cookies.find(k => k.name === 'sessionid');
  const caduca = s && s.expires > 0 ? new Date(s.expires * 1000).toISOString().slice(0, 10) : null;
  const ok = Boolean(s) && (!s.expires || s.expires <= 0 || s.expires * 1000 > Date.now());
  console.log(JSON.stringify({ ok, motivo: ok ? '' : 'sesion', puerto: port, pestana_instagram: String(pagina.url).includes('instagram.com'), sesion_caduca: caduca }));
  await c.close();
  process.exit(ok ? 0 : 4);
} catch (e) {
  if (c) await c.close().catch(() => {});
  console.log(JSON.stringify({ ok: false, motivo: 'chrome', puerto: port, detalle: String(e.message || e).slice(0, 200) }));
  process.exit(3);
}
