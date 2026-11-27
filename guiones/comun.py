"""Lo que comparten radar/ y guiones/: la cuenta (vista estable sobre motor/cuenta.py), `claude -p` sin nadie delante,
los guiones que ya tiene la cuenta, las palabras de COMENTA usadas y las caras válidas de cada personaje.

La cuenta sale SIEMPRE de motor/cuenta.py → cargar(nombre) (contrato de ESPEC.md). Para probar sin tocar cuentas/
se puede pasar un yaml suelto con --yaml (o FABRICA_CUENTA_YAML): entonces se lee con un cargador mínimo que sigue el
mismo contrato (expande ~ y <datos>, valida lo justo). Nada de aquí lleva el nombre de una cuenta.
"""
import json
import os
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent          # la raíz de fabrica-reels
HOME = Path.home()
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

RECETAS = RAIZ / 'guiones' / 'recetas'
PROMPTS = RAIZ / 'guiones' / 'prompts'
CHECK = RAIZ / 'guiones' / 'check.py'
IG_RESEARCH = Path(os.environ.get('IG_RESEARCH_DIR', HOME / '.claude/skills/ig-research'))
DINAMICAS = ('solo', 'dupla-mal', 'dupla-bien')
IDIOMAS = {'es': 'castellano', 'en': 'inglés', 'pt': 'portugués', 'fr': 'francés', 'it': 'italiano', 'de': 'alemán'}
PAISES = {'ES': 'España', 'MX': 'México', 'AR': 'Argentina', 'CO': 'Colombia', 'CL': 'Chile', 'PE': 'Perú',
          'US': 'Estados Unidos', 'GB': 'Reino Unido', 'BR': 'Brasil', 'PT': 'Portugal', 'FR': 'Francia',
          'IT': 'Italia', 'DE': 'Alemania'}
# caras de la plantilla que no salen del EXPR de la carta pero que el rig acepta (alias de la plantilla dupla)
CARAS_BASE = {'neutro'}


def log(*a):
    print(datetime.now().strftime('%Y-%m-%d %H:%M'), *a, flush=True)


# ---------------------------------------------------------------- normalizar

def sin_tildes(s):
    return ''.join(ch for ch in unicodedata.normalize('NFD', str(s)) if unicodedata.category(ch) != 'Mn')


def normalizar_palabra(p):
    """Mayúsculas, sin tildes ni puntuación (MILLÓN = MILLON). La misma regla que el embudo."""
    return re.sub(r'[^A-Z0-9]', '', sin_tildes(p).upper())


def slug(s, largo=48):
    s = re.sub(r'[^a-z0-9]+', '-', sin_tildes(s).lower()).strip('-')
    return s[:largo].rstrip('-') or 'guion'


def fecha_larga(d=None):
    d = d or date.today()
    return f'{d.day}-{["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"][d.month - 1]}-{d.year}'


# ---------------------------------------------------------------- la cuenta

def _g(obj, *nombres, defecto=None):
    """Lee un campo de un objeto o de un dict, probando varios nombres. Nunca revienta."""
    for n in nombres:
        if obj is None:
            break
        if isinstance(obj, dict) and n in obj and obj[n] is not None:
            return obj[n]
        v = getattr(obj, n, None)
        if v is not None and not callable(v):
            return v
    return defecto


def _cargar_minimo(nombre, yaml_path):
    """Cargador mínimo del cuenta.yaml (solo para pruebas o mientras no exista motor/cuenta.py)."""
    import yaml
    ruta = Path(yaml_path) if yaml_path else RAIZ / 'cuentas' / str(nombre) / 'cuenta.yaml'
    if not ruta.exists():
        sys.exit(f'No encuentro la cuenta: {ruta}')
    c = yaml.safe_load(ruta.read_text(encoding='utf-8')) or {}
    faltan = [k for k in ('nombre', 'idioma', 'nicho', 'aviso_legal', 'personajes', 'rutas') if not c.get(k)]
    if faltan:
        sys.exit(f'{ruta}: faltan campos {", ".join(faltan)}')
    c['_yaml'] = str(ruta)
    return c


class Cuenta:
    """Vista estable de la cuenta para radar/ y guiones/, sobre lo que devuelva motor.cuenta.cargar()."""

    def __init__(self, base, yaml_path=None):
        self.base = base
        self.yaml = yaml_path
        # el yaml tal cual: motor/cuenta.py lo guarda en c.datos (dict); el cargador mínimo ES el dict
        crudo = next((x for x in (_g(base, n) for n in ('datos', 'yaml', 'raw', 'config')) if isinstance(x, dict)), {})
        self.crudo = crudo if crudo else (base if isinstance(base, dict) else {})
        g = lambda *n, defecto=None: _g(base, *n, defecto=_g(crudo, *n, defecto=defecto))
        self.nombre = g('nombre')
        self.marca = g('marca', defecto=self.nombre)
        self.instagram = g('instagram', defecto='')
        self.idioma = g('idioma', defecto='es-ES')
        self.moneda = g('moneda', defecto='EUR')
        self.nicho = g('nicho', defecto='')
        self.publico = g('publico', defecto='')
        self.aviso_legal = g('aviso_legal', defecto='')
        self.prohibidas = list(g('prohibidas', defecto=[]) or [])
        self.radar = dict(g('radar', defecto={}) or {})
        self.dinamica = g('dinamica', defecto='solo') or 'solo'
        self.lore = list(g('lore', defecto=[]) or [])
        self.insultos = list(g('insultos', defecto=[]) or [])
        self.estilo = dict(g('estilo', defecto={}) or {})
        self._norm = getattr(base, 'normalizar_palabra', None)
        # rutas: c.ruta('datos') si el motor lo da; si no, del yaml con ~ y <datos> expandidos
        rutas = dict(g('rutas', defecto={}) or {})
        self.datos = self._ruta('datos', rutas)
        self.guiones = self._ruta('guiones', rutas) or (self.datos / 'guiones' if self.datos else None)
        if not self.datos:
            sys.exit('La cuenta no tiene rutas.datos')
        self.personajes = self._personajes(g('personajes', defecto={}))

    def _ruta(self, clave, rutas):
        f = getattr(self.base, 'ruta', None)
        if callable(f):
            try:
                r = f(clave)
                if r:
                    return Path(r).expanduser()
            except Exception:
                pass
        v = rutas.get(clave)
        if not v:
            return None
        datos = str(rutas.get('datos', ''))
        return Path(os.path.expanduser(str(v).replace('<datos>', os.path.expanduser(datos))))

    def _personajes(self, pj):
        """Lista de {id, carpeta, papel, etiqueta, ruta, nombre, carta}, en el orden del yaml."""
        lista = _g(pj, 'lista', defecto=None)
        dir_ = _g(pj, 'dir', defecto=None)
        resueltos = getattr(self.base, 'personajes', None)   # c.personajes del motor: dicts con rutas absolutas
        del_yaml = (self.crudo.get('personajes') or {}).get('lista') or []
        if lista is None and isinstance(resueltos, (list, tuple)):
            lista = resueltos
        out, etiquetas = [], set()
        for i, p in enumerate(lista or []):
            pid = str(_g(p, 'id', defecto=f'p{i + 1}'))
            carpeta = _g(p, 'carpeta', defecto=pid)
            ruta = _g(p, 'ruta', 'dir', 'path', defecto=None)
            if ruta is None and isinstance(resueltos, (list, tuple)) and i < len(resueltos):
                r = resueltos[i]
                ruta = r if isinstance(r, (str, Path)) else _g(r, 'ruta', 'dir', 'path')
            if ruta is None and dir_:
                ruta = Path(os.path.expanduser(str(dir_))) / str(carpeta)
            ruta = Path(os.path.expanduser(str(ruta))) if ruta else None
            # la etiqueta del guion («X:»): «marca» en el yaml de la fábrica; si no, la inicial del id
            etiqueta = str(_g(p, 'marca', 'etiqueta', defecto=pid[:1].upper()))
            if etiqueta in etiquetas:
                etiqueta = pid.upper()
            etiquetas.add(etiqueta)
            carta = ''
            if ruta and (ruta / 'CARTA.md').exists():
                carta = (ruta / 'CARTA.md').read_text(encoding='utf-8')
            m = re.match(r'#\s*(.+?)(?:\s+·.*)?$', carta.splitlines()[0]) if carta else None
            yml = del_yaml[i] if i < len(del_yaml) and isinstance(del_yaml[i], dict) else {}
            # el nombre: el del yaml si lo pone; si no, el de su CARTA.md («# Jubilado X · carta…»); si no, el id
            nombre = yml.get('nombre') or (m.group(1).strip() if m else None) or _g(p, 'nombre', defecto=pid)
            caracter = yml.get('caracter') or _g(p, 'caracter', defecto=None)
            if caracter:
                carta = f'Carácter (lo pone la cuenta, manda sobre la carta): {caracter}\n\n{carta}'
            out.append({'id': pid, 'carpeta': carpeta, 'papel': _g(p, 'papel', defecto='explica'), 'etiqueta': etiqueta,
                        'ruta': ruta, 'nombre': str(nombre), 'carta': carta})
        if not out:
            sys.exit('La cuenta no tiene personajes.lista')
        return out

    # ---- lo que se usa fuera
    def normalizar_palabra(self, p):
        return self._norm(p) if callable(self._norm) else normalizar_palabra(p)

    @property
    def idioma_nombre(self):
        lengua, _, pais = str(self.idioma).partition('-')
        nombre = IDIOMAS.get(lengua.lower(), lengua)
        if lengua.lower() == 'es' and pais.upper() == 'ES':
            return 'castellano de España'
        return f'{nombre} de {PAISES.get(pais.upper(), pais)}' if pais else nombre

    @property
    def pais(self):
        return PAISES.get(str(self.idioma).partition('-')[2].upper(), '')

    def reparto(self, dinamica=None):
        """(explica, contrapunto) según la dinámica. En «solo» sale uno: el que explica."""
        dinamica = dinamica or self.dinamica
        explica = next((p for p in self.personajes if p['papel'] == 'explica'), self.personajes[0])
        if dinamica == 'solo':
            return explica, None
        otro = next((p for p in self.personajes if p is not explica), None)
        if otro is None:
            sys.exit(f'La dinámica {dinamica} pide dos personajes y la cuenta tiene uno')
        return explica, otro

    def args_cli(self):
        """Lo que hay que pasar a otro script para que cargue esta misma cuenta."""
        return ['--yaml', str(self.yaml)] if self.yaml else ['--cuenta', str(self.nombre)]


def cargar_cuenta(nombre=None, yaml_path=None):
    nombre = nombre or os.environ.get('FABRICA_CUENTA')
    yaml_path = yaml_path or os.environ.get('FABRICA_CUENTA_YAML')
    if yaml_path:
        return Cuenta(_cargar_minimo(nombre, yaml_path), yaml_path=yaml_path)
    if not nombre:
        sys.exit('Falta --cuenta <nombre> (o FABRICA_CUENTA)')
    try:
        from motor.cuenta import cargar, ErrorCuenta   # el contrato de ESPEC.md
    except ImportError:
        log('aviso: no hay motor/cuenta.py; leo el yaml con el cargador mínimo')
        return Cuenta(_cargar_minimo(nombre, None))
    try:
        # radar y guiones no usan secretos: si el env falta, la cuenta carga igual (con_env lo lee si está)
        return Cuenta(cargar(nombre))
    except ErrorCuenta as e:
        sys.exit(str(e))


def argumentos_cuenta(ap):
    ap.add_argument('--cuenta', default=os.environ.get('FABRICA_CUENTA'), help='nombre de la cuenta (o FABRICA_CUENTA)')
    ap.add_argument('--yaml', help='solo pruebas: un cuenta.yaml suelto en vez de cuentas/<nombre>/cuenta.yaml')
    ap.add_argument('--dry-run', action='store_true', help='enseña lo que haría sin gastar tokens ni escribir')


# ---------------------------------------------------------------- claude -p

def headless():
    """motor/claude_headless.py de la fábrica."""
    from motor import claude_headless
    return claude_headless


def rellenar(texto, valores):
    """Pone cada {{CLAVE}} de texto. Un marcador sin valor es un error (antes de gastar un token)."""
    marc = re.compile(r'\{\{([A-Z0-9_]+)\}\}')
    salida = marc.sub(lambda m: str(valores[m.group(1)]) if m.group(1) in valores else m.group(0), texto)
    faltan = sorted(set(marc.findall(salida)))
    if faltan:
        raise ValueError('faltan valores para ' + ', '.join('{{' + f + '}}' for f in faltan))
    return salida


def lanzar(prompt_texto, nombre, dir_trazas, cwd, salida, modelo='opus', herramientas=None, add_dirs=(), timeout=3600,
           dry_run=False):
    """Escribe el prompt ya relleno en dir_trazas y lanza `claude -p` con él. Devuelve el Resultado de claude_headless."""
    ch = headless()
    dir_trazas = Path(dir_trazas)
    if not dry_run:
        dir_trazas.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%H%M%S')
    prompt_path = dir_trazas / f'prompt-{nombre}-{stamp}.md'
    if dry_run:
        import tempfile
        prompt_path = Path(tempfile.gettempdir()) / f'fabrica-prompt-{nombre}-{stamp}.md'
    prompt_path.write_text(prompt_texto.replace('{{', '{ {'), encoding='utf-8')   # ya va relleno
    return ch.ejecutar(prompt_path, {}, cwd=cwd, add_dirs=[str(d) for d in add_dirs if d], modelo=modelo,
                       permisos='acceptEdits', salida_esperada=salida, timeout=timeout,
                       herramientas=herramientas, traza=dir_trazas / f'claude-{nombre}-{stamp}.jsonl', dry_run=dry_run)


# ---------------------------------------------------------------- guiones de la cuenta

GUION_RE = re.compile(r'^(\d{2,3})-[^/]+\.md$')
POST_RE = re.compile(r'instagram\.com/(?:[\w.]+/)?(?:p|reel|reels)/([A-Za-z0-9_-]+)')
PALABRA_FICHA_RE = re.compile(r'Palabra de COMENTA:\*\*\s*[«"]?([^\s(«»".,;]+)', re.I)
COMENTA_RE = re.compile(r'(?i:\bcomenta)\s+[«"]?([A-ZÁÉÍÓÚÜÑ0-9]{2,})\b')


def archivos_guion(*dirs, recursivo=True):
    """Los NN-slug.md de las carpetas dadas (con subcarpetas como fuera/: también cuentan para no repetir)."""
    vistos, out = set(), []
    for d in dirs:
        if not d or not Path(d).exists():
            continue
        for f in sorted(Path(d).rglob('*.md') if recursivo else Path(d).glob('*.md')):
            if GUION_RE.match(f.name) and f.resolve() not in vistos:
                vistos.add(f.resolve())
                out.append(f)
    return out


def siguiente_numero(*dirs):
    nums = [int(GUION_RE.match(f.name).group(1)) for f in archivos_guion(*dirs, recursivo=False)]
    return (max(nums) if nums else 0) + 1


def palabra_de(texto):
    m = PALABRA_FICHA_RE.search(texto)
    if m:
        return m.group(1)
    m = COMENTA_RE.search(texto)
    return m.group(1) if m else None


def inventario(*dirs):
    """Lo que ya existe: [{archivo, numero, titulo, palabra, postids}] de todos los guiones de la cuenta."""
    out = []
    for f in archivos_guion(*dirs):
        t = f.read_text(encoding='utf-8', errors='replace')
        titulo = next((l[2:].strip() for l in t.splitlines() if l.startswith('# ')), f.stem)
        out.append({'archivo': str(f), 'numero': int(GUION_RE.match(f.name).group(1)), 'titulo': titulo,
                    'palabra': palabra_de(t), 'postids': sorted(set(POST_RE.findall(t)))})
    return out


def postids_usados(*dirs):
    return {p for g in inventario(*dirs) for p in g['postids']}


# ---------------------------------------------------------------- caras válidas

def caras_de(personaje):
    """Las caras con nombre del rig del personaje (EXPR de la carta + los alias de la plantilla).
    También vale un caras.json en la carpeta o una línea «Caras: a, b, c» en la CARTA. None si no se sabe."""
    ruta = personaje.get('ruta')
    if not ruta or not Path(ruta).exists():
        return None
    ruta = Path(ruta)
    if (ruta / 'caras.json').exists():
        try:
            return set(json.loads((ruta / 'caras.json').read_text()))
        except Exception:
            pass
    m = re.search(r'^\s*Caras:\s*(.+)$', personaje.get('carta', ''), re.M | re.I)
    if m:
        return {c.strip().lower() for c in re.split(r'[,;]', m.group(1)) if c.strip()}
    caras = set()
    for js in (ruta / 'rig').glob('*.js') if (ruta / 'rig').exists() else []:
        t = js.read_text(encoding='utf-8', errors='replace')
        b = re.search(r'const EXPR\s*=\s*\{(.*?)\n\s*\}', t, re.S)
        if b:
            caras |= set(re.findall(r'^\s*(\w+)\s*:', b.group(1), re.M))
        for a in re.finditer(r'CARAS\w*\s*=\s*Object\.assign\(\{([^\n;]*?)\}\s*,\s*[\w.]+\s*\)', t):
            caras |= set(re.findall(r'(\w+)\s*:', a.group(1)))
    caras = {c for c in caras if c != 'ref'}
    return (caras | CARAS_BASE) if caras else None
