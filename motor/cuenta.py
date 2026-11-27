#!/usr/bin/env python3
"""LA CUENTA: carga y valida cuentas/<nombre>/cuenta.yaml y su env (contrato en ESPEC.md).

    from motor import cuenta
    c = cuenta.cargar('ejemplo')          # o cuenta.cargar() con FABRICA_CUENTA en el entorno
    c.ruta('finales')                  # Path absoluto (con ~ y <datos> ya expandidos)
    c.env['ZERNIO_API_KEY']            # del env de la cuenta (nunca se imprime)
    c.personajes                       # [{id, nombre, carpeta, papel, marca, ruta, carta, rig, voz}] con rutas absolutas
    c.dinamica, c.franjas(2), c.normalizar_palabra('millón') == 'MILLON'

    python3 -m motor.cuenta --cuenta ejemplo          # resumen de la cuenta (sin valores del env)

El env se lee de ~/.config/fabrica/<nombre>.env; si no existe, del `env_respaldo` del yaml (si lo hay). Las variables
del entorno del proceso con el mismo nombre mandan sobre el archivo. Los valores no se imprimen nunca: el resumen solo
dice si cada variable tiene valor.

Si algo del yaml está mal, cargar() falla con ErrorCuenta y la lista entera de lo que hay que arreglar.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]          # la raíz del paquete fabrica-reels
CUENTAS = RAIZ / 'cuentas'
HOME = Path.home()
DIR_ENV = HOME / '.config/fabrica'

DINAMICAS = ('solo', 'dupla-mal', 'dupla-bien')
PAPELES = ('explica', 'contrapunto')
DIAS = {'lunes': 0, 'martes': 1, 'miercoles': 2, 'miércoles': 2, 'jueves': 3, 'viernes': 4, 'sabado': 5, 'sábado': 5,
        'domingo': 6}
IDIOMAS = {'es-ES': 'castellano de España', 'es-MX': 'español de México', 'es-AR': 'español de Argentina',
           'es-CO': 'español de Colombia', 'en-US': 'inglés de Estados Unidos', 'en-GB': 'inglés británico',
           'pt-BR': 'portugués de Brasil', 'pt-PT': 'portugués de Portugal'}
# las variables que mira el preflight según lo que se vaya a hacer (solo si están, nunca el valor)
ENV_PUBLICAR = ['ZERNIO_API_KEY', 'RECURSOS_SECRET', 'FABRICA_SECRET']
ENV_TODAS = ['ZERNIO_API_KEY', 'ZERNIO_WEBHOOK_SECRET', 'RECURSOS_SECRET', 'FABRICA_SECRET', 'CORREO_A',
             'CORREO_PUENTE', 'CORREO_SMTP_HOST', 'CORREO_SMTP_PORT', 'CORREO_SMTP_USER', 'CORREO_SMTP_PASS',
             'ZERNIO_API_URL']
REGLAS_PORTADA = ('3 a 6 palabras, en MAYÚSCULAS. Que DÉ GANAS DE TOCAR: abre una curiosidad que solo se cierra viendo '
                  'el vídeo (una cifra sorprendente que sale en el vídeo, una pregunta directa, un contraste, «el error '
                  'que…»). Cumple las palabras prohibidas y no promete nada que el vídeo no dé: nada de clickbait falso. '
                  'Sin la PALABRA de COMENTA, sin cifras que no estén en el vídeo y sin signos raros.')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
# Ejemplos de email que el bot enseña («algo como nombre@correo.com»): no son de nadie y sí pueden ir en el repo.
EMAIL_EJEMPLO = re.compile(r'^(nombre|tu(nombre|email|correo)?|ejemplo|email|correo|usuario)@(correo|ejemplo|example|email|dominio)\.(com|es|org)$', re.I)
HHMM = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


class ErrorCuenta(Exception):
    """La cuenta no se puede cargar: el mensaje lleva la lista de lo que hay que arreglar."""


def normalizar_palabra(palabra):
    """La regla del embudo: mayúsculas, sin tildes, sin puntuación ni espacios de más (MILLÓN == MILLON)."""
    s = unicodedata.normalize('NFD', str(palabra or ''))
    s = ''.join(ch for ch in s if unicodedata.category(ch) != 'Mn').upper()
    s = re.sub(r'[^\w\s]|_', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


# ── Los nombres que el público no lee ────────────────────────────────────────────────────────────────
# Decisión 4-nov-2026. Un personaje con `nombre_publico` no se llama NUNCA por su `nombre` en lo que lee el público (guía y sus
# gráficos, caption, portada, DMs, respuestas públicas y votos); las etiquetas de los guiones («X:», PLANO: X) siguen
# igual, son técnicas. La regla es la MISMA que nombresProhibidosEn() de motor/verificar-magnet.mjs: el nombre como
# palabra suelta y con sus mayúsculas, fuera de las URLs y de los sitios donde esa palabra es otra cosa (siglo X,
# Generación X, rayos X, la red social X, Alfonso X, números romanos como «IX-X»). «×» no es X ni «Windows XP» tampoco.
_URL = re.compile(r'https?://\S+|www\.\S+')
_ENLACE_RED_X = re.compile(r'\[[^\]]*\]\(https?://(?:www\.)?(?:x|twitter)\.com\b[^)]*\)', re.I)
_ANTES_LIBRE = re.compile(r'(?:\bsiglos?|\bgeneraci[oó]n|\brayos|\bred social|\bAlfonso|\bFernando|\bCarlos|\bLuis|'
                          r'\bP[ií]o|\bLe[oó]n|\bJuan|\bGregorio|\bBenedicto|\bClemente|\bcap[ií]tulo|\btomo|\bvolumen|'
                          r'\bMalcolm|\bTwitter)\s*[(/]?\s*$', re.I)
_ROMANO_ANTES = re.compile(r'\b[IVXLCDM]+\s*(?:[-–,]|\by)\s*$')          # «IX-X», «IX y X» (con sus mayúsculas)
_DESPUES_LIBRE = re.compile(r'^\s*(?:\(\s*(?:antes|ex|anteriormente)?\s*Twitter|[-–]\s*[IVXLCDM]+\b)', re.I)


def nombres_prohibidos_en(texto, prohibidos):
    """[(nombre, trozo)] de cada vez que `texto` llama a un personaje por un nombre de `prohibidos` (lista o dict)."""
    t = _URL.sub(' ', _ENLACE_RED_X.sub(' ', str(texto or '')))
    hits = []
    for nombre in prohibidos or []:
        for m in re.finditer(rf'(?<![\w/.@#-]){re.escape(nombre)}(?![\w/-])', t):
            antes, despues = t[max(0, m.start() - 40):m.start()], t[m.end():m.end() + 40]
            if _ANTES_LIBRE.search(antes) or _ROMANO_ANTES.search(antes) or _DESPUES_LIBRE.match(despues):
                continue
            hits.append((nombre, re.sub(r'\s+', ' ', antes[-30:] + nombre + despues[:30]).strip()))
    return hits


def leer_env(ruta):
    """KEY=valor de un .env (admite «export», comillas y comentarios). Nunca imprime nada."""
    vals = {}
    try:
        for linea in Path(ruta).read_text(encoding='utf-8').splitlines():
            linea = linea.strip()
            if not linea or linea.startswith('#') or '=' not in linea:
                continue
            k, v = linea.split('=', 1)
            k = k.strip().removeprefix('export ').strip()
            vals[k] = v.strip().strip('"').strip("'")
    except (FileNotFoundError, PermissionError):
        pass
    return vals


def _leer_yaml(ruta):
    texto = Path(ruta).read_text(encoding='utf-8')
    try:
        import yaml
    except ImportError:
        # sin PyYAML: vale un cuenta.json al lado con el mismo contenido
        js = Path(ruta).with_suffix('.json')
        if js.exists():
            return json.loads(js.read_text(encoding='utf-8'))
        raise ErrorCuenta(f'Para leer {ruta} hace falta PyYAML (pip install pyyaml) o un cuenta.json al lado.')
    try:
        datos = yaml.safe_load(texto)
    except yaml.YAMLError as x:
        raise ErrorCuenta(f'{ruta} no es YAML válido: {x}')
    if not isinstance(datos, dict):
        raise ErrorCuenta(f'{ruta} tiene que ser un mapa (claves: valores)')
    return datos


def dentro_del_repo(p):
    try:
        Path(p).resolve().relative_to(RAIZ.resolve())
        return True
    except ValueError:
        return False


def _cadenas(x, camino=''):
    """Todos los textos del yaml con su camino (para buscar emails o secretos que no deberían estar)."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _cadenas(v, f'{camino}.{k}' if camino else str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _cadenas(v, f'{camino}[{i}]')
    elif isinstance(x, str):
        yield camino, x


class Cuenta:
    """La cuenta cargada. Atributos de solo lectura; los métodos devuelven rutas absolutas."""

    def __init__(self, nombre, datos, yaml_path):
        self.nombre = nombre
        self.datos = datos
        self.yaml = Path(yaml_path)
        self.raiz = RAIZ
        self.avisos = []          # cosas que no impiden cargar pero conviene mirar (las enseña el preflight)
        self.env = {}
        self.env_origen = None

    # ── acceso ───────────────────────────────────────────────────────────────────────────────────────
    def __repr__(self):
        return f'<Cuenta {self.nombre} ({self.marca})>'

    def get(self, *claves, defecto=None):
        """c.get('publicacion', 'tanda', 'hora') con defecto si falta algún nivel."""
        x = self.datos
        for k in claves:
            if not isinstance(x, dict) or k not in x or x[k] is None:
                return defecto
            x = x[k]
        return x

    def ruta(self, clave, *partes):
        """Ruta absoluta de rutas.<clave> (datos, guiones, proyectos, finales, manifiestos, contenido, copias,
        bitacora_vault…), con partes añadidas. KeyError claro si la clave no existe."""
        if clave not in self._rutas or self._rutas[clave] is None:
            raise KeyError(f'la cuenta {self.nombre} no tiene rutas.{clave}')
        return Path(self._rutas[clave], *partes)

    def tiene_ruta(self, clave):
        return self._rutas.get(clave) is not None

    def franjas(self, por_dia=None):
        """Las horas (HH:MM, en la zona de la cuenta) de un día con ese ritmo. Sin franjas para ese por_dia, las del
        ritmo más alto que haya recortadas a por_dia."""
        por_dia = int(por_dia or self.por_dia)
        f = self._franjas.get(str(por_dia))
        if f:
            return sorted(f)
        todas = sorted({h for lista in self._franjas.values() for h in lista}) or ['20:00']
        return todas[:max(1, por_dia)]

    @staticmethod
    def normalizar_palabra(p):
        return normalizar_palabra(p)

    def url_guia(self, codigo):
        return f'{self.web_base}{self.ruta_guia}/{codigo}'

    def grupos(self):
        """{número de guion: nombre del grupo de tema}. Si hay guiones.grupos_nota y se puede leer, manda la nota
        (líneas «- **Grupo:** 04, 06, 30.» de su sección guiones.grupos_seccion); si no, los del yaml."""
        por_nombre = {}
        nota = self.grupos_nota
        if nota:
            try:
                texto = Path(nota).read_text(encoding='utf-8')
                seccion = texto.split(f'## {self.grupos_seccion}', 1)[1].split('\n## ', 1)[0]
                for linea in seccion.splitlines():
                    m = re.match(r'^- \*\*(.+?):\*\*\s*([\d,\sy]+?)(?:\.|$)', linea)
                    if m:
                        por_nombre[m.group(1).strip()] = [int(x) for x in re.findall(r'\d+', m.group(2))]
            except (OSError, IndexError):
                pass
        por_nombre = por_nombre or self._grupos
        return {n: nombre for nombre, nums in por_nombre.items() for n in nums}

    def quitar_lineas(self, texto):
        """El guion sin las líneas de guiones.quitar_lineas (p. ej. una línea de estado que haría negarse a un
        claude -p a dejar el vídeo listo para publicar)."""
        if not self._quitar:
            return texto
        lineas = [l for l in texto.split('\n') if not any(r.search(l) for r in self._quitar)]
        return re.sub(r'\n{3,}', '\n\n', '\n'.join(lineas))

    # ── textos para los prompts ──────────────────────────────────────────────────────────────────────
    def carta(self, p, maximo=2500):
        """Lo que la receta necesita saber de un personaje: las secciones de carácter, habla, papel y rasgos de su
        CARTA.md (no las del dibujo), sin las líneas de guiones.quitar_lineas."""
        if p.get('caracter'):
            return str(p['caracter'])[:maximo]
        try:
            t = Path(p['carta']).read_text(encoding='utf-8')
        except OSError:
            return '(sin CARTA.md)'
        partes = re.split(r'(?m)^(?=## )', t)
        utiles = [s.strip() for s in partes[1:] if re.match(r'## .*(car[aá]cter|habla|papel|rasgo|personalidad)',
                                                              s.split('\n', 1)[0], re.I)]
        if not utiles:
            return '(su carácter, en la receta de la dinámica)'
        texto = '\n\n'.join(utiles)
        texto = self.quitar_lineas(texto)
        texto = '\n'.join(l for l in texto.splitlines() if not re.search(r'prueba privada|provisional', l, re.I))
        return texto[:maximo]

    def nombres_prohibidos_en(self, texto):
        """[(nombre, trozo)]: dónde llama `texto` a un personaje por un nombre que el público no lee (regla arriba)."""
        return nombres_prohibidos_en(texto, getattr(self, 'nombres_prohibidos', {}))

    def nombres_publicos_texto(self):
        """{{NOMBRES_PUBLICOS}}: cómo se llama a cada personaje en lo que lee el público, con la gramática."""
        prohibidos = getattr(self, 'nombres_prohibidos', {}) or {}
        if not prohibidos:
            return 'Cada personaje se llama por su nombre en todo lo que lee el público.'
        L = ['Cómo se llama a cada personaje en TODO lo que lee el público (la guía y sus gráficos, el caption, la portada, '
             'los DMs y las respuestas públicas):']
        for nombre, publico in prohibidos.items():
            p = next((x for x in self.personajes if x['nombre'] == nombre), None)
            etiqueta = f' (en los guiones, «{p["marca"]}:» y PLANO: {p["marca"]}: etiquetas internas)' if p else ''
            if not publico:
                L.append(f'- «{nombre}»{etiqueta}: ese nombre no se escribe nunca.')
                continue
            L.append(f'- {nombre}{etiqueta} → «{publico}». NUNCA «{nombre}».')
            m = re.match(r'^(el|la) (\S+) de (.+)$', publico)
            if m:
                art, sust, dueño = m.groups()
                contr = f'«al {sust} de {dueño}», «del {sust} de {dueño}»' if art == 'el' else \
                        f'«a la {sust} de {dueño}», «de la {sust} de {dueño}»'
                L.append(f'  Si {dueño} acaba de salir en la frase, «su {sust}» («{dueño} y su {sust}»; nunca «{nombre} y '
                         f'{dueño}»). Con la gramática bien: {contr}. Es una frase que se lee de corrido, no una etiqueta.')
        L.append('El verificador rechaza cualquiera de esos nombres como palabra suelta, también en los títulos, notas y '
                 'etiquetas de los gráficos: si falla, no sale.')
        return '\n'.join(L)

    def placeholders(self):
        """Los {{MARCADORES}} de cuenta que usan los prompts de motor/prompts/."""
        ps = self.personajes
        nombres = ' y '.join(p['nombre'] for p in ps)
        bloque = '\n\n'.join(f'### {p["nombre"]} ({p["papel"]}; en el guion, «{p["marca"]}:»)\n\n{self.carta(p)}' for p in ps)
        explica = next((p['nombre'] for p in ps if p['papel'] == 'explica'), ps[0]['nombre'])
        contra = next((p['nombre'] for p in ps if p['papel'] == 'contrapunto'), ps[-1]['nombre'])
        dinamica = {
            'solo': f'Un solo personaje, {ps[0]["nombre"]}, que explica a cámara.',
            'dupla-mal': f'Dupla que se lleva mal, con piques: {explica} explica y {contra} le lleva la contraria. Los '
                         'piques nunca tocan una cifra.',
            'dupla-bien': f'Dupla que se lleva bien: {explica} explica y {contra} pregunta y remata.',
        }[self.dinamica]
        prohibidas = ', '.join(f'«{p}»' for p in self.prohibidas) or '(ninguna)'
        modelos = (f'El dueño de la cuenta ha aprobado como modelos los vídeos de estos proyectos: '
                   + ', '.join(str(m) for m in self.modelos_aprobados) + '.') if self.modelos_aprobados else ''
        receta = f'La receta de la dinámica está en {self.receta}.' if self.receta else ''
        return {
            'MARCA': self.marca, 'INSTAGRAM': self.instagram or self.marca, 'IDIOMA': self.idioma_texto,
            'IDIOMA_CODIGO': self.idioma, 'MONEDA': self.moneda, 'NICHO': self.nicho or '', 'PUBLICO': self.publico or '',
            'AVISO_LEGAL': self.aviso_legal, 'AVISO_MAGNET': self.aviso_magnet, 'PROHIBIDAS': prohibidas,
            'FIRMA': self.firma, 'DINAMICA': dinamica, 'PERSONAJES': bloque, 'NOMBRES_PERSONAJES': nombres,
            'ARCHIVOS_PERSONAJES': self.archivos_personajes_texto, 'LORE': '\n'.join(f'- {x}' for x in self.lore) or '(ninguno)',
            'RECETA': receta, 'MODELOS': modelos, 'WEB_GUIA': self.url_guia('<codigo>'),
            'REGLAS_PORTADA': self.reglas_portada, 'DURACION_MAX': self.duracion_max_s,
            'NOMBRES_PUBLICOS': self.nombres_publicos_texto(),
        }

    def resumen(self):
        """Texto para --estado y para `python3 -m motor.cuenta`: sin valores del env."""
        L = [f'Cuenta {self.nombre} · {self.marca} (@{self.instagram or "?"}) · {self.idioma} · {self.moneda}',
             f'Personajes ({self.dinamica}): ' + ', '.join(
                 f'{p["nombre"]}{" («" + p["nombre_publico"] + "» en lo publicado)" if p.get("nombre_publico") else ""} '
                 f'[{p["papel"]}] {p["ruta"]}' for p in self.personajes),
             f'Plantilla: {self.plantilla} · fondo {self.fondo or "-"} · música {self.musica or "-"} ({self.musica_db} dB)',
             f'Portada: estilo {self.estilo_portada}' + (' (provisional)' if self.portada_provisional else ''),
             f'Publicación: {self.por_dia} al día · franjas {self.franjas_txt} · tanda {self.tanda_dia} {self.tanda_hora} · '
             f'aviso del día {self.aviso_manana or "no"} · aviso diario {self.aviso_diario or "no"} · {self.zona}',
             f'Embudo: {self.web_base}{self.ruta_guia}/<codigo> · firma {self.firma} · textos por vídeo {"sí" if self.textos_por_video else "no"}',
             'Rutas: ' + ', '.join(f'{k}={v}' for k, v in self._rutas.items() if v),
             f'Env: {self.env_origen or "NINGUNO"} · ' + ', '.join(f'{k} {"✓" if self.env.get(k) else "-"}' for k in ENV_TODAS)]
        return '\n'.join(L)


def _validar(nombre, d, yaml_path):
    """Lee y comprueba todo el yaml. Devuelve la Cuenta o lanza ErrorCuenta con la lista de errores."""
    errores = []
    E = errores.append
    c = Cuenta(nombre, d, yaml_path)

    def texto(clave, obligatorio=True, defecto=None):
        v = d.get(clave, defecto)
        if v is None or (isinstance(v, str) and not v.strip()):
            if obligatorio:
                E(f'falta «{clave}»')
            return defecto
        if not isinstance(v, str):
            E(f'«{clave}» tiene que ser texto')
            return defecto
        return v.strip()

    def expandir(v, datos=None):
        if v is None:
            return None
        s = str(v)
        if datos is not None:
            s = s.replace('<datos>', str(datos))
        return Path(os.path.expanduser(s))

    # identidad
    n = texto('nombre')
    if n and not re.fullmatch(r'[a-z0-9-]+', n):
        E(f'nombre «{n}» solo admite a-z, 0-9 y guiones')
    if n and n != nombre:
        E(f'nombre «{n}» no es el de la carpeta cuentas/{nombre}/')
    c.marca = texto('marca') or nombre
    c.instagram = texto('instagram', obligatorio=False)
    c.idioma = texto('idioma', obligatorio=False, defecto='es-ES')
    c.idioma_texto = IDIOMAS.get(c.idioma, c.idioma)
    c.moneda = texto('moneda', obligatorio=False, defecto='EUR')
    c.nicho = texto('nicho', obligatorio=False)
    c.publico = texto('publico', obligatorio=False)
    c.aviso_legal = texto('aviso_legal') or ''
    extra = texto('aviso_magnet_extra', obligatorio=False, defecto='')
    c.aviso_magnet = (c.aviso_legal + (' ' + extra if extra else '')).strip()
    pro = d.get('prohibidas') or []
    if not isinstance(pro, list) or not all(isinstance(x, str) and x.strip() for x in pro):
        E('«prohibidas» tiene que ser una lista de textos')
        pro = []
    c.prohibidas = [x.strip() for x in pro]
    lore = d.get('lore') or []
    c.lore = [str(x) for x in lore] if isinstance(lore, list) else []
    radar = d.get('radar') or {}
    c.radar = radar if isinstance(radar, dict) else {}

    # personajes
    pj = d.get('personajes') or {}
    c.personajes = []
    if not isinstance(pj, dict) or not pj.get('dir') or not isinstance(pj.get('lista'), list):
        E('«personajes» necesita «dir» (fuera del repo) y «lista» (1 o 2 personajes)')
    else:
        pdir = expandir(pj['dir'])
        c.personajes_dir = pdir
        if dentro_del_repo(pdir):
            E(f'personajes.dir ({pdir}) está dentro del repo: los personajes viven FUERA (ESPEC)')
        lista = pj['lista']
        if not 1 <= len(lista) <= 2:
            E(f'personajes.lista tiene {len(lista)} personajes (1 o 2)')
        ids = set()
        for i, p in enumerate(lista):
            if not isinstance(p, dict) or not p.get('id') or not p.get('carpeta'):
                E(f'personajes.lista[{i}] necesita «id» y «carpeta»'); continue
            pid = str(p['id'])
            if pid in ids:
                E(f'personaje «{pid}» repetido')
            ids.add(pid)
            papel = p.get('papel') or ('explica' if i == 0 else 'contrapunto')
            if papel not in PAPELES:
                E(f'personaje «{pid}»: papel «{papel}» (explica | contrapunto)')
            ruta = pdir / str(p['carpeta'])
            if not ruta.is_dir():
                c.avisos.append(f'no está la carpeta del personaje {pid}: {ruta}')
            c.personajes.append({'id': pid, 'nombre': str(p.get('nombre') or pid.capitalize()), 'carpeta': str(p['carpeta']),
                                 'papel': papel, 'marca': str(p.get('marca') or pid[:1].upper()), 'ruta': ruta,
                                 'carta': ruta / 'CARTA.md', 'rig': ruta / 'rig', 'voz': ruta / 'voz',
                                 'caracter': p.get('caracter')})
            npub = p.get('nombre_publico')
            if npub is not None and not (isinstance(npub, str) and npub.strip()):
                E(f'personaje «{pid}»: nombre_publico tiene que ser un texto («el vecino»)')
                npub = None
            c.personajes[-1]['nombre_publico'] = npub.strip() if npub else None
    # los nombres prohibidos: derivados de cada nombre_publico (el nombre del personaje no se dice) más los que ponga la
    # cuenta a mano en `nombres_prohibidos` (lista, o {nombre: cómo se le llama})
    c.nombres_prohibidos = {p['nombre']: p['nombre_publico'] for p in c.personajes
                            if p.get('nombre_publico') and p['nombre_publico'] != p['nombre']}
    npx = d.get('nombres_prohibidos') or []
    if isinstance(npx, list) and all(isinstance(x, str) and x.strip() for x in npx):
        c.nombres_prohibidos.update({x.strip(): c.nombres_prohibidos.get(x.strip()) for x in npx})
    elif isinstance(npx, dict) and all(isinstance(k, str) and k.strip() for k in npx):
        c.nombres_prohibidos.update({k.strip(): (str(v).strip() if v else None) for k, v in npx.items()})
    else:
        E('«nombres_prohibidos» tiene que ser una lista de textos o un mapa {nombre: cómo se le llama}')
    c.dinamica = d.get('dinamica') or 'solo'
    if c.dinamica not in DINAMICAS:
        E(f'dinamica «{c.dinamica}» ({" | ".join(DINAMICAS)})')
    elif c.personajes:
        if len(c.personajes) == 1 and c.dinamica != 'solo':
            E(f'dinamica «{c.dinamica}» con un solo personaje (con uno es «solo»)')
        if len(c.personajes) == 2 and c.dinamica == 'solo':
            E('dinamica «solo» con dos personajes (dupla-mal o dupla-bien)')

    # estilo
    est = d.get('estilo') or {}
    c.plantilla = est.get('plantilla') or ('solo' if len(c.personajes) <= 1 else 'dupla')
    if c.plantilla not in ('solo', 'dupla'):
        E(f'estilo.plantilla «{c.plantilla}» (solo | dupla)')
    c.plantilla_dir = expandir(est.get('plantilla_dir')) if est.get('plantilla_dir') else RAIZ / 'plantillas' / c.plantilla
    c.kit = expandir(est.get('kit')) if est.get('kit') else None
    c.fondo = est.get('fondo')
    c.musica = expandir(est.get('musica')) if est.get('musica') else None
    if c.musica and dentro_del_repo(c.musica):
        E(f'estilo.musica ({c.musica}) está dentro del repo: la música vive FUERA (licencia de la cuenta)')
    try:
        c.musica_db = float(est.get('musica_db', -12))
        c.duracion_max_s = int(est.get('duracion_max_s', 90))
    except (TypeError, ValueError):
        E('estilo.musica_db y estilo.duracion_max_s tienen que ser números'); c.musica_db, c.duracion_max_s = -12, 90
    # fotogramas por segundo del render (decisión 19-nov-2026). Las animaciones se cuentan en segundos, así que a 60 duran lo mismo con el doble de fotogramas.
    try:
        c.fps = int(est.get('fps', 30))
    except (TypeError, ValueError):
        c.fps = 30
    if c.fps not in (24, 25, 30, 50, 60):
        E(f'estilo.fps «{est.get("fps")}» (24 | 25 | 30 | 50 | 60)'); c.fps = 30

    # portada
    po = d.get('portada') or {}
    c.estilo_portada = str(po.get('estilo') or 'A').upper()
    if c.estilo_portada not in ('A', 'B', 'C'):
        E(f'portada.estilo «{c.estilo_portada}» (A | B | C)')
    c.portada_provisional = not po.get('estilo') or bool(po.get('provisional'))
    c.reglas_portada = str(po.get('reglas_texto') or REGLAS_PORTADA).strip()

    # publicación
    pu = d.get('publicacion') or {}
    c.zona = pu.get('zona') or 'Europe/Madrid'
    try:
        c.tz = ZoneInfo(c.zona)
    except Exception:  # noqa: BLE001
        E(f'publicacion.zona «{c.zona}» no es una zona horaria (Europe/Madrid)'); c.tz = ZoneInfo('Europe/Madrid')
    tanda = pu.get('tanda') or {}
    c.tanda_dia = str(tanda.get('dia') or 'miercoles').lower()
    c.tanda_hora = str(tanda.get('hora') or '00:30')
    if c.tanda_dia not in DIAS:
        E(f'publicacion.tanda.dia «{c.tanda_dia}» (lunes … domingo)')
    c.tanda_weekday = DIAS.get(c.tanda_dia, 2)
    if not HHMM.match(c.tanda_hora):
        E(f'publicacion.tanda.hora «{c.tanda_hora}» (HH:MM)')
    c.aviso_diario = pu.get('aviso_diario')
    if c.aviso_diario is not None and not HHMM.match(str(c.aviso_diario)):
        E(f'publicacion.aviso_diario «{c.aviso_diario}» (HH:MM o nada)')
    # el aviso del día con veto por correo (motor/avisos.py): por defecto a las 10:00; null lo apaga (y las respuestas)
    c.aviso_manana = pu.get('aviso_manana', '10:00') if 'aviso_manana' in pu else '10:00'
    if c.aviso_manana is not None and not HHMM.match(str(c.aviso_manana)):
        E(f'publicacion.aviso_manana «{c.aviso_manana}» (HH:MM o null)')
    try:
        c.respuestas_cada_min = int(pu.get('respuestas_cada_min', 15))
    except (TypeError, ValueError):
        E('publicacion.respuestas_cada_min tiene que ser un número de minutos'); c.respuestas_cada_min = 15
    if not 5 <= c.respuestas_cada_min <= 60:
        E(f'publicacion.respuestas_cada_min «{c.respuestas_cada_min}» (entre 5 y 60)')
    try:
        c.por_dia = int(pu.get('por_dia', 1))
    except (TypeError, ValueError):
        E('publicacion.por_dia tiene que ser un número'); c.por_dia = 1
    fr = pu.get('franjas') or {'1': ['20:00'], '2': ['13:00', '20:00']}
    c._franjas = {}
    if not isinstance(fr, dict):
        E('publicacion.franjas tiene que ser un mapa {"1": ["20:00"], "2": [...]}')
    else:
        for k, v in fr.items():
            if not isinstance(v, list) or not all(HHMM.match(str(h)) for h in v):
                E(f'publicacion.franjas.{k}: lista de horas HH:MM'); continue
            if len(v) != int(k):
                c.avisos.append(f'publicacion.franjas.{k} tiene {len(v)} horas')
            c._franjas[str(k)] = [str(h) for h in v]
        if str(c.por_dia) not in c._franjas:
            c.avisos.append(f'publicacion.franjas no tiene las de {c.por_dia} al día: se recortan las que haya')
    c.franjas_txt = ', '.join(c.franjas(c.por_dia))
    c.ritmo_auto = bool(pu.get('ritmo_auto', True))
    c.etiqueta_ia = pu.get('etiqueta_ia') or 'manual'
    if c.etiqueta_ia not in ('manual', 'api'):
        E(f'publicacion.etiqueta_ia «{c.etiqueta_ia}» (manual | api)')
    try:
        c.inicio = date.fromisoformat(str(pu.get('inicio'))) if pu.get('inicio') else None
    except ValueError:
        E(f'publicacion.inicio «{pu.get("inicio")}» (AAAA-MM-DD)'); c.inicio = None
    c.margen_horas = float(pu.get('margen_horas', 2))
    # opcional: los vídeos hechos no se programan solos, se quedan de reserva (motor/reserva.py)
    c.divulgativos_en_reserva = bool(pu.get('divulgativos_en_reserva', False))
    # con la reserva, la tanda solo produce si en ella hay menos de esto, y solo lo que falte
    c.reserva_minima = int(pu.get('reserva_minima', 7))
    r = pu.get('ritmo') or {}
    c.ritmo = {'auto': c.ritmo_auto, 'desde_semana': int(r.get('desde_semana', 3)),
               'umbral_caida': float(r.get('umbral_caida', 0.15)), 'min_reels': int(r.get('min_reels', 5)),
               'max_por_dia': int(r.get('max_por_dia', 2)), 'semanas_tras_bajar': int(r.get('semanas_tras_bajar', 2))}

    # zernio
    z = d.get('zernio') or {}
    c.zernio_account_id = str(z.get('account_id') or '')
    c.zernio_profile_id = str(z.get('profile_id') or '')
    if not re.fullmatch(r'[0-9a-f]{24}', c.zernio_account_id):
        E('zernio.account_id tiene que ser el id de la cuenta de Instagram en Zernio (24 hex)')
    if c.zernio_profile_id and not re.fullmatch(r'[0-9a-f]{24}', c.zernio_profile_id):
        E('zernio.profile_id tiene que ser 24 hex')
    c.clave_prefijo = str(z.get('clave_prefijo') or f'fabrica-{nombre}')

    # embudo
    em = d.get('embudo') or {}
    c.web_base = str(em.get('web_base') or '').rstrip('/')
    if not re.match(r'^https?://[^/\s]+', c.web_base):
        E('embudo.web_base tiene que ser la URL de la web (https://…)')
    c.ruta_guia = '/' + str(em.get('ruta_guia') or '/guia').strip('/')
    c.privacidad = str(em.get('privacidad') or '/privacidad')
    c.firma = str(em.get('firma') or c.marca)
    c.recuento_leads = em.get('recuento')    # ruta GET opcional de la web con los leads por recurso (ver web.py)
    # la voz del bot (embudo.voz) y, si textos_por_video, las respuestas propias de cada vídeo (motor/textos_video.py)
    c.voz = str(em.get('voz') or c.firma)
    tpv = em.get('textos_por_video', False)
    if not isinstance(tpv, bool):
        E('embudo.textos_por_video tiene que ser true o false'); tpv = False
    c.textos_por_video = tpv

    # guiones y temas
    g = d.get('guiones') or {}
    try:
        c.saltar = [int(x) for x in g.get('saltar') or []]
    except (TypeError, ValueError):
        E('guiones.saltar: lista de números de guion'); c.saltar = []
    gr = g.get('grupos') or {}
    c._grupos = {}
    if not isinstance(gr, dict):
        E('guiones.grupos: mapa {grupo: [números]}')
    else:
        for k, v in gr.items():
            try:
                c._grupos[str(k)] = [int(x) for x in v]
            except (TypeError, ValueError):
                E(f'guiones.grupos.{k}: lista de números')
    c.grupos_nota = expandir(g.get('grupos_nota')) if g.get('grupos_nota') else None
    c.grupos_seccion = str(g.get('grupos_seccion') or 'Al publicar')
    c._quitar = []
    for patron in g.get('quitar_lineas') or []:
        try:
            c._quitar.append(re.compile(str(patron), re.I))
        except re.error as x:
            E(f'guiones.quitar_lineas «{patron}»: {x}')
    c.stock_minimo_semanas = float(g.get('stock_minimo_semanas', 3))
    c.receta = expandir(g.get('receta')) if g.get('receta') else None
    c.modelos_aprobados = [expandir(x) for x in g.get('modelos_aprobados') or []]

    # producción
    pr = d.get('produccion') or {}
    c.videos_a_la_vez = int(pr.get('videos_a_la_vez', 3))
    c.retomas_auto = int(pr.get('retomas_auto', 2))
    c.intentos_contenido = int(pr.get('intentos_contenido', 2))
    mo = pr.get('modelos') or {}
    c.modelos = {'video': mo.get('video', 'opus'), 'escritor': mo.get('escritor', 'opus'), 'revisor': mo.get('revisor', 'sonnet'),
                 'respuestas': mo.get('respuestas', 'sonnet')}   # respuestas: el que interpreta lo que contesta el dueño
    c.venvs = [expandir(x) for x in pr.get('venvs') or []]

    # rutas
    ru = d.get('rutas') or {}
    datos = expandir(ru.get('datos')) if ru.get('datos') else None
    if not datos:
        E('falta rutas.datos (carpeta de la cuenta FUERA del repo: estado, manifiestos, contenido)')
    c._rutas = {'datos': datos}
    defectos = {'guiones': '<datos>/guiones', 'proyectos': '<datos>/proyectos', 'finales': '<datos>/finales',
                'manifiestos': '<datos>/manifiestos', 'contenido': '<datos>/contenido', 'logs': '<datos>/logs'}
    for k in sorted(set(ru) | set(defectos)):
        if k == 'datos':
            continue
        v = ru.get(k, defectos.get(k))
        c._rutas[k] = expandir(v, datos) if v and datos else None
    for k, v in c._rutas.items():
        if v is not None and dentro_del_repo(v):
            E(f'rutas.{k} ({v}) está dentro del repo: los datos de la cuenta viven FUERA')
        if v is not None and '<datos>' in str(v):
            E(f'rutas.{k} usa <datos> pero rutas.datos falta')

    # correo (el puente es una ruta, no un secreto; el destinatario va SIEMPRE en el env, CORREO_A)
    co = d.get('correo') or {}
    c.correo_puente_yaml = expandir(co.get('puente')) if co.get('puente') else None
    c.env_respaldo = expandir(d.get('env_respaldo')) if d.get('env_respaldo') else None

    # nada de emails ni secretos en el yaml
    for camino, valor in _cadenas(d):
        if any(not EMAIL_EJEMPLO.match(e) for e in EMAIL.findall(valor)):
            E(f'{camino} lleva un email: los emails van en el env (CORREO_A), nunca en el repo')
        if re.search(r'(sk|pk|rk)_(live|test)_|-----BEGIN|Bearer\s+\S{10,}', valor):
            E(f'{camino} parece un secreto: los secretos van en ~/.config/fabrica/{nombre}.env')

    c.archivos_personajes_texto = ('los archivos de su dibujo (rig/*.js y *.svg de su carpeta y sus copias en el '
                                   'proyecto: motor/rig-*.js, motor/cara-*.js, motor/dupla.js, personaje*.svg)')
    if errores:
        raise ErrorCuenta(f'La cuenta {nombre} ({yaml_path}) tiene {len(errores)} problema(s):\n'
                          + '\n'.join(f'  - {e}' for e in errores))
    return c


_ACTUAL = None


def cargar(nombre=None, con_env=True):
    """Lee cuentas/<nombre>/cuenta.yaml (o FABRICA_CUENTA) y su env, valida y deja la cuenta como la actual."""
    global _ACTUAL
    nombre = nombre or os.environ.get('FABRICA_CUENTA')
    if not nombre:
        raise ErrorCuenta('Falta la cuenta: --cuenta <nombre> o FABRICA_CUENTA=<nombre>. Cuentas: '
                          + ', '.join(sorted(p.parent.name for p in CUENTAS.glob('*/cuenta.yaml'))))
    yaml_path = CUENTAS / nombre / 'cuenta.yaml'
    if not yaml_path.exists():
        raise ErrorCuenta(f'No existe {yaml_path}. Cuentas: '
                          + ', '.join(sorted(p.parent.name for p in CUENTAS.glob('*/cuenta.yaml'))))
    c = _validar(nombre, _leer_yaml(yaml_path), yaml_path)
    if con_env:
        principal = DIR_ENV / f'{nombre}.env'
        origen = principal if principal.exists() else (c.env_respaldo if c.env_respaldo and c.env_respaldo.exists() else None)
        env = leer_env(origen) if origen else {}
        for k in set(env) | set(ENV_TODAS):
            if os.environ.get(k):
                env[k] = os.environ[k]
        c.env = env
        c.env_origen = origen
        if origen is None:
            c.avisos.append(f'no hay env: ni {principal}' + (f' ni {c.env_respaldo}' if c.env_respaldo else ''))
        elif dentro_del_repo(origen):
            raise ErrorCuenta(f'el env de {nombre} ({origen}) está dentro del repo: sácalo a {principal}')
    _ACTUAL = c
    os.environ['FABRICA_CUENTA'] = nombre        # los hijos (video.py, portada.py, radar…) heredan la cuenta
    return c


def actual():
    """La cuenta cargada en este proceso (o la de FABRICA_CUENTA, que se carga ahora)."""
    return _ACTUAL or cargar()


def usar(c):
    global _ACTUAL
    _ACTUAL = c
    os.environ['FABRICA_CUENTA'] = c.nombre
    return c


def añadir_argumento(ap):
    ap.add_argument('--cuenta', default=os.environ.get('FABRICA_CUENTA'),
                    help='la cuenta (cuentas/<nombre>/cuenta.yaml); por defecto FABRICA_CUENTA')


def cargar_o_salir(nombre):
    """Para los main(): carga la cuenta o sale con el mensaje claro (sin traceback)."""
    try:
        return cargar(nombre)
    except ErrorCuenta as x:
        sys.exit(str(x))


def main():
    ap = argparse.ArgumentParser(description='Carga y valida una cuenta (sin enseñar valores del env)')
    añadir_argumento(ap)
    ap.add_argument('--json', action='store_true', help='los placeholders de los prompts en JSON')
    a = ap.parse_args()
    c = cargar_o_salir(a.cuenta)
    if a.json:
        print(json.dumps(c.placeholders(), ensure_ascii=False, indent=1)); return
    print(c.resumen())
    for x in c.avisos:
        print('aviso:', x)


if __name__ == '__main__':
    main()
