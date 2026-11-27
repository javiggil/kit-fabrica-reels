#!/usr/bin/env python3
"""`claude -p` SIN NADIE DELANTE, para la fábrica (común a todas las cuentas).

El patrón:
- salida stream-json guardada entera en una
  traza .jsonl (se puede seguir con tail mientras corre), --allowedTools, --permission-mode, --add-dir, y si choca con
  el límite de uso del plan ESPERA al reinicio que anuncia el mensaje y retoma LA MISMA sesión con --resume (hasta
  REANUDACIONES veces). Si un modelo se queda sin créditos, RELEVO al siguiente (fable → opus → sonnet).
- la variante --permission-mode auto (aprueba lo rutinario y frena lo arriesgado) para el
  trabajo creativo con muchas órdenes distintas (dibujar escenas, arreglar un vídeo).

Uso:
    from claude_headless import ejecutar
    r = ejecutar('motor/prompts/qa.md', {'MP4': '/ruta/reel.mp4', ...}, cwd=proyecto, add_dirs=[...],
                 modelo='opus', permisos='acceptEdits', salida_esperada='/ruta/resultado.json', timeout=3600,
                 herramientas=[...], traza='/ruta/qa.jsonl')
    r.ok, r.datos (el JSON de la salida, si es .json), r.texto (lo último que dijo), r.sesion (para retomar)

El prompt es un .md con marcadores {{CLAVE}}; un marcador sin valor es un error (antes de gastar un solo token). Los de
la cuenta ({{MARCA}}, {{AVISO_LEGAL}}, {{PERSONAJES}}…) los da cuenta.Cuenta.placeholders(); quien llama los junta.
Si Claude acaba sin dejar el archivo de salida_esperada, se le pide una vez, en la misma sesión, que lo deje.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()


def _con_path(env):
    """El PATH con ~/.local/bin y Homebrew delante (si existen), con el separador del sistema (motor/plataforma.py)."""
    try:
        from motor import plataforma
    except ImportError:
        return env
    return plataforma.con_path(env)


# el binario de Claude Code: FABRICA_CLAUDE (p. ej. un envoltorio con un token de larga duración) o `claude` del PATH
CLAUDE = Path(os.environ.get('FABRICA_CLAUDE') or shutil.which('claude') or 'claude')
MODELO = 'opus'
REANUDACIONES = 4         # veces que se espera al reinicio del límite del plan y se retoma la sesión
RELEVO = {'fable': 'opus', 'opus': 'sonnet'}   # si un modelo se queda sin créditos, sigue el siguiente
ESPERA_MAXIMA = 12 * 3600 # el límite semanal puede estar a días: más de esto no se espera (la fábrica va una semana por delante)
# las herramientas por defecto: leer, escribir y las órdenes del motor de vídeo (sin red ni git)
HERRAMIENTAS = [
    'Read', 'Write', 'Edit', 'Glob', 'Grep',
    'Bash(python3:*)', 'Bash(npx hyperframes@0.8.142:*)', 'Bash(npx --yes hyperframes@0.8.142:*)', 'Bash(ffmpeg:*)',
    'Bash(ffprobe:*)', 'Bash(ls:*)', 'Bash(cat:*)', 'Bash(head:*)', 'Bash(tail:*)', 'Bash(wc:*)', 'Bash(grep:*)',
    'Bash(sed -n:*)', 'Bash(mkdir:*)', 'Bash(cp:*)', 'Bash(mv:*)', 'Bash(date:*)',
]

LIMITE = re.compile(r"hit your [a-z ]*limit.*?resets (\d{1,2})(?::(\d{2}))?\s*([ap]m)?", re.I | re.S)
# «session limit», «usage limit», «weekly limit» y también «monthly spend limit»
SIN_CREDITOS = re.compile(r"out of usage credits|switch to another model", re.I)
MESES = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}
LIMITE_FECHA = re.compile(r"hit your [a-z ]*limit.*?resets ([A-Z][a-z]{2}) (\d{1,2}) at (\d{1,2})(?::(\d{2}))?\s*([ap]m)", re.I | re.S)
MARCADOR = re.compile(r'\{\{([A-Z0-9_]+)\}\}')


def log(*a):
    print(datetime.now().strftime('%Y-%m-%d %H:%M'), '[claude]', *a, flush=True)


@dataclass
class Resultado:
    rc: int                       # código de salida de la última llamada (0 = bien)
    texto: str = ''               # el último «result» de la traza
    error: str = ''               # stderr o el motivo del fallo
    sesion: str | None = None     # id de la sesión, para retomarla a mano (--resume)
    modelo: str = MODELO          # el modelo con el que acabó (cambia con el relevo)
    traza: Path | None = None
    salida: Path | None = None
    datos: dict | list | None = None   # el JSON de la salida, si salida_esperada es .json y se puede leer
    modelos_agent: dict = field(default_factory=dict)   # subagentes por modelo («sin model» = heredó el del conductor)
    esperas: int = 0              # veces que esperó al reinicio del límite
    dry_run: bool = False

    @property
    def ok(self):
        if self.dry_run: return True
        if self.rc != 0: return False
        if self.salida is not None and not self.salida.exists(): return False
        if self.salida is not None and self.salida.suffix == '.json' and self.datos is None: return False
        return True


def espera_hasta(texto):
    """Segundos hasta el reinicio que anuncia «resets 7:30pm» o «resets Oct 24 at 9pm» (+3 min), o None."""
    f = LIMITE_FECHA.search(texto or '')
    if f and f.group(1).lower()[:3] in MESES:
        h, mi, ap = int(f.group(3)), int(f.group(4) or 0), f.group(5).lower()
        if ap == 'pm' and h < 12: h += 12
        if ap == 'am' and h == 12: h = 0
        ahora = datetime.now()
        reinicio = datetime(ahora.year, MESES[f.group(1).lower()[:3]], int(f.group(2)), h % 24, mi)
        if reinicio < ahora - timedelta(days=200): reinicio = reinicio.replace(year=ahora.year + 1)
        return max(0, (reinicio - ahora).total_seconds()) + 180
    m = LIMITE.search(texto or '')
    if not m: return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or '').lower()
    if ap == 'pm' and h < 12: h += 12
    if ap == 'am' and h == 12: h = 0
    ahora = datetime.now()
    reinicio = ahora.replace(hour=h % 24, minute=mi, second=0, microsecond=0)
    if reinicio <= ahora: reinicio += timedelta(days=1)
    return min((reinicio - ahora).total_seconds() + 180, 6 * 3600)


def leer_traza(crudo):
    """De la traza stream-json: el texto final, los Agent por modelo y si acabó en error. Nunca revienta."""
    texto, modelos, error = '', {}, False
    for l in crudo.splitlines():
        try:
            ev = json.loads(l)
            if not isinstance(ev, dict): continue
            if ev.get('type') == 'result' and (ev.get('result') or ev.get('is_error')):
                texto = ev.get('result') or texto
                error = bool(ev.get('is_error'))
            msg = ev.get('message')
            contenido = msg.get('content') if isinstance(msg, dict) else None
            for c in contenido if isinstance(contenido, list) else []:
                if isinstance(c, dict) and c.get('type') == 'tool_use' and c.get('name') in ('Agent', 'Task'):
                    entrada = c.get('input') if isinstance(c.get('input'), dict) else {}
                    m = entrada.get('model') or 'sin model'
                    modelos[m] = modelos.get(m, 0) + 1
        except Exception:
            continue
    return texto, modelos, error


def rellenar(plantilla, valores):
    """Pone cada {{CLAVE}}. Si queda alguno sin valor, error: mejor no lanzar que lanzar un prompt roto."""
    texto = MARCADOR.sub(lambda m: str(valores[m.group(1)]) if m.group(1) in valores else m.group(0), plantilla)
    # 18-nov-2026: se miran los marcadores de la plantilla, no los del texto ya relleno: un fallo del QA que cita «{{MARCA}}»
    # es un valor legítimo y rompía el arreglo
    faltan = sorted(set(m for m in MARCADOR.findall(plantilla) if m not in valores))
    if faltan:
        raise ValueError('faltan valores para ' + ', '.join('{{' + f + '}}' for f in faltan))
    return texto


def _leer_salida(salida):
    if salida is None or not salida.exists() or salida.suffix != '.json': return None
    try:
        return json.loads(salida.read_text(encoding='utf-8'))
    except Exception:
        return None


def ejecutar(prompt_path, placeholders, cwd, add_dirs=(), modelo=MODELO, permisos='acceptEdits', salida_esperada=None,
             timeout=3600, herramientas=None, traza=None, retomar=None, nota_retomar='', dry_run=False, env_extra=None):
    """Lanza `claude -p` con el prompt de prompt_path (marcadores {{CLAVE}} rellenados con placeholders) y espera.

    cwd             carpeta de trabajo (el proyecto del vídeo)
    add_dirs        otras carpetas a las que puede llegar (--add-dir)
    modelo          'opus' por defecto; con relevo si se queda sin créditos
    permisos        'acceptEdits' (con la lista blanca de herramientas) o 'auto' (aprueba lo rutinario y frena lo arriesgado)
    salida_esperada el archivo que tiene que dejar (resultado.json…): si no lo deja, Resultado.ok es False
    timeout         segundos en total, esperas al límite incluidas
    herramientas    --allowedTools (por defecto HERRAMIENTAS); [] para no pasar ninguna
    traza           .jsonl donde se guarda todo (por defecto, al lado de la salida)
    retomar         id de una sesión cortada: se retoma en vez de empezar
    """
    prompt = rellenar(Path(prompt_path).read_text(encoding='utf-8'), placeholders or {})
    salida = Path(salida_esperada) if salida_esperada else None
    if traza is None:
        base_traza = salida.parent if salida else Path(cwd)
        traza = base_traza / f'claude-{Path(prompt_path).stem.lower()}-{datetime.now():%Y%m%d-%H%M%S}.jsonl'
    traza = Path(traza)
    herramientas = HERRAMIENTAS if herramientas is None else herramientas
    base = ['--model', modelo, '--permission-mode', permisos]
    if herramientas: base += ['--allowedTools', *herramientas]
    base += ['--output-format', 'stream-json', '--verbose']
    if add_dirs: base += ['--add-dir', *[str(d) for d in add_dirs]]
    if dry_run:
        print(f'$ cd {shlex.quote(str(cwd))} && {CLAUDE} -p "$(<{prompt_path} con {len(placeholders or {})} marcadores: '
              f'{len(prompt)} caracteres)" {" ".join(shlex.quote(x) for x in base)} > {traza}', flush=True)
        if salida: print(f'  (tiene que dejar {salida})', flush=True)
        return Resultado(rc=0, modelo=modelo, traza=traza, salida=salida, dry_run=True)

    traza.parent.mkdir(parents=True, exist_ok=True)
    if salida: salida.parent.mkdir(parents=True, exist_ok=True)
    if not retomar or not traza.exists(): traza.write_text('')   # al retomar se sigue la misma traza
    fin = time.time() + timeout

    def seguir(sid, extra=''):
        return [str(CLAUDE), '-p', 'Se cortó (límite de uso o caída) y ya se puede seguir. Sigue exactamente donde lo '
                'dejaste, sin rehacer lo que ya está escrito en disco. Termina el trabajo con sus archivos de salida.'
                + (f' El archivo de salida es {salida}.' if salida else '') + nota_retomar + extra, '--resume', sid, *base]

    cmd = seguir(retomar) if retomar else [str(CLAUDE), '-p', prompt, *base]
    rc, err, esperas, pedida_salida = 1, '', 0, False
    # sin esto, `claude -p` mata a los subagentes en segundo plano a los 10 min sin turno
    env = {**os.environ, 'CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS': '0', **(env_extra or {})}
    env = _con_path(env)
    sesion = retomar
    for intento in range(REANUDACIONES + 2):
        if time.time() >= fin: err = f'timeout ({timeout}s)'; rc = 124; break
        inicio = traza.stat().st_size
        with open(traza, 'a') as fo:
            try:
                # stdin cerrado: si no, `claude -p` lee el de quien lo lanza y lo pega al prompt
                p = subprocess.run(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=fo, stderr=subprocess.PIPE,
                                   text=True, env=env, timeout=max(60, fin - time.time()))
                rc, err = p.returncode, p.stderr or ''
            except subprocess.TimeoutExpired:
                rc, err = 124, f'timeout ({timeout}s)'
        with open(traza, errors='replace') as fi:
            fi.seek(inicio); tramo = fi.read()
        texto_tramo, _, error_tramo = leer_traza(tramo)
        m = re.search(r'"session_id":"([0-9a-f-]{36})"', tramo)
        if m: sesion = m.group(1)
        actual = base[base.index('--model') + 1]
        fallo = error_tramo or rc != 0
        # 1. sin créditos: relevo de modelo (retomando si ya había hecho algo; si no, de cero con el siguiente)
        if fallo and SIN_CREDITOS.search(texto_tramo + err) and actual in RELEVO and intento < REANUDACIONES:
            base[base.index('--model') + 1] = RELEVO[actual]
            log(f'{actual} sin créditos del plan: sigo con {RELEVO[actual]}')
            nota = f' {actual} se ha quedado sin créditos: sigues en {RELEVO[actual]}.'
            if sesion and '"tool_use"' in tramo:
                cmd = seguir(sesion, nota)
            else:
                cmd = [str(CLAUDE), '-p', prompt + '\n\n' + nota.strip(), *base]
            continue
        # 2. límite de uso: esperar al reinicio y retomar la misma sesión
        espera = espera_hasta(texto_tramo + '\n' + err) if fallo else None
        if espera is not None and sesion and intento < REANUDACIONES and espera <= ESPERA_MAXIMA and time.time() + espera < fin:
            log(f'límite de uso del plan: espero {round(espera / 60)} min al reinicio y retomo la sesión {sesion[:8]}')
            time.sleep(espera)
            esperas += 1
            cmd = seguir(sesion)
            continue
        # 3. acabó bien pero sin su archivo de salida: se le pide una vez, en la misma sesión
        if not fallo and salida and not salida.exists() and sesion and not pedida_salida:
            pedida_salida = True
            log(f'no ha dejado {salida.name}: se lo pido en la misma sesión')
            cmd = [str(CLAUDE), '-p', f'Has terminado sin dejar el archivo de salida {salida}. Déjalo ahora con el '
                   'formato que pedía el encargo, con lo que ya has hecho (no repitas el trabajo).', '--resume', sesion, *base]
            continue
        break
    texto, modelos, error = leer_traza(traza.read_text(errors='replace'))
    if error and rc == 0: rc = 1
    r = Resultado(rc=rc, texto=texto, error=(err or '')[-4000:], sesion=sesion, modelo=base[base.index('--model') + 1],
                  traza=traza, salida=salida, datos=_leer_salida(salida), modelos_agent=modelos, esperas=esperas)
    if salida and salida.exists() and salida.suffix == '.json' and r.datos is None:
        r.error = (r.error + f'\n{salida.name} no es JSON válido').strip()
    return r


if __name__ == '__main__':
    # prueba barata: python3 claude_headless.py PROMPT.md CLAVE=valor … [--dry-run]
    import sys
    args = [a for a in sys.argv[1:] if a != '--dry-run']
    if not args: sys.exit(__doc__)
    vals = dict(a.split('=', 1) for a in args[1:])
    r = ejecutar(args[0], vals, cwd=os.getcwd(), dry_run='--dry-run' in sys.argv, timeout=600)
    print(json.dumps({'ok': r.ok, 'rc': r.rc, 'sesion': r.sesion, 'modelo': r.modelo, 'texto': r.texto[:500]}, ensure_ascii=False, indent=1))
