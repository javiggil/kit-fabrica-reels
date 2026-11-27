#!/usr/bin/env python3
"""Fichas del radar → guiones de la cuenta, con la RECETA de su dinámica (guiones/recetas/), sin nadie delante.

Cada guion lo escribe un `claude -p` (opus) con la receta rellena con los personajes de la cuenta (su CARTA.md), su
papel, el lore, el idioma, el aviso legal y las prohibidas; el propio Claude pasa check.py antes de acabar. Se escriben
de uno en uno (la palabra de COMENTA no se puede repetir en la cuenta). Numeración: sigue la del último guion.

Uso:
    python3 guiones/escribir.py --cuenta ejemplo [--n 5]
    python3 guiones/escribir.py --cuenta ejemplo --fichas <datos>/radar/2026-11-04/fichas.json --postid De9_wrAB90p
    python3 guiones/escribir.py --yaml /tmp/c.yaml --dinamica solo --salida /tmp/g --postid X --repetir --dry-run

Las fichas salen de <rutas.datos>/radar/*/fichas.json (la más nueva manda); entran las aptas cuyo reel no tenga ya
guion en la cuenta, por interacción, como mucho dos por tema. Deja el resumen en <rutas.datos>/escritura/<fecha>/.
Interfaz para motor/: escribir(cuenta, n=..., ...) -> [ {numero, archivo, postId, ok, check} ].
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from guiones import comun  # noqa: E402
from guiones.comun import (CHECK, DINAMICAS, IG_RESEARCH, PROMPTS, RAIZ, RECETAS, argumentos_cuenta,  # noqa: E402
                           cargar_cuenta, caras_de, fecha_larga, inventario, log, postids_usados, rellenar,
                           siguiente_numero, slug)

HERRAMIENTAS = ['Read', 'Write', 'Edit', 'Glob', 'Grep', 'WebSearch', 'WebFetch', 'Bash(python3:*)', 'Bash(ls:*)',
                'Bash(cat:*)', 'Bash(head:*)', 'Bash(wc:*)', 'Bash(grep:*)', 'Bash(sed -n:*)']
MIN_ENCAJE = 7
MAX_POR_TEMA = 2


# ---------------------------------------------------------------- fichas

def leer_fichas(cuenta, fichas_path=None):
    """Todas las fichas del radar de la cuenta (o las de un archivo), una por postId; la tanda más nueva manda."""
    archivos = [Path(fichas_path)] if fichas_path else sorted((cuenta.datos / 'radar').glob('*/fichas.json'))
    por_id = {}
    for f in archivos:
        try:
            d = json.loads(f.read_text(encoding='utf-8'))
        except Exception as e:
            log(f'aviso: no puedo leer {f}: {e}')
            continue
        for x in d.get('fichas', d if isinstance(d, list) else []):
            if x.get('postId'):
                por_id[x['postId']] = {**x, '_origen': str(f)}
    return list(por_id.values())


def apta(f):
    if 'apta' in f:
        return bool(f['apta'])
    # una noticia solo de EE. UU. ya vale (decisión 22-nov-2026)
    return bool(f.get('explica_tema')) and (f.get('encaje') or 0) >= MIN_ENCAJE \
        and not f.get('repetido_de')


def elegir(fichas, n, usados, postids=None, repetir=False):
    if postids:
        out = [f for f in fichas if f['postId'] in postids]
        faltan = set(postids) - {f['postId'] for f in out}
        if faltan:
            sys.exit(f'No hay ficha para {", ".join(sorted(faltan))}')
        return out if repetir else [f for f in out if f['postId'] not in usados]
    cand = sorted((f for f in fichas if apta(f) and (repetir or f['postId'] not in usados)),
                  key=lambda f: -(f.get('interaccion') or 0))
    por_tema, out = {}, []
    for f in cand:
        k = f.get('tema_clave') or f['postId']
        por_tema[k] = por_tema.get(k, 0) + 1
        if por_tema[k] <= MAX_POR_TEMA and len(out) < n:
            out.append(f)
    return out


# ---------------------------------------------------------------- el prompt

def bloque_personajes(cuenta, dinamica):
    explica, otro = cuenta.reparto(dinamica)
    partes = []
    for p in (explica, otro):
        if not p:
            continue
        caras = caras_de(p)
        partes.append(f'## {p["nombre"]} · etiqueta `{p["etiqueta"]}:` · papel {"explica" if p is explica else "contrapunto"}\n'
                      f'Caras válidas: {", ".join(sorted(caras)) if caras else "(no constan: usa neutro, sonrisa, risa, duda, asombro, borde)"}\n\n'
                      f'{p["carta"].strip() or "(sin CARTA.md: " + str(p["ruta"]) + ")"}')
    return '\n\n'.join(partes)


def valores_receta(cuenta, dinamica, estado):
    """Lo que rellena las recetas (comunes y de la dinámica) y los prompts."""
    explica, otro = cuenta.reparto(dinamica)
    en_juego = [p for p in (explica, otro) if p]
    if otro:
        leyenda = (f'{explica["etiqueta"]}: = {explica["nombre"]}, {otro["etiqueta"]}: = {otro["nombre"]}. Cada fila es VOZ | '
                   f'PANTALLA. PLANO dice quién sale, CARA la del que habla (con «>» cambia a mitad de frase) y ESCUCHA la del '
                   f'otro. Abajo, en todo el vídeo: «{cuenta.aviso_legal}»')
    else:
        leyenda = (f'{explica["etiqueta"]}: = {explica["nombre"]}, que habla a cámara. Cada fila es VOZ | PANTALLA. PLANO dice '
                   f'quién sale y CARA la suya (con «>» cambia a mitad de frase). Abajo, en todo el vídeo: «{cuenta.aviso_legal}»')
    caras = ' · '.join(f'{p["etiqueta"]}: {", ".join(sorted(caras_de(p) or []))}' for p in en_juego)
    return {
        'MARCA': cuenta.marca, 'INSTAGRAM': cuenta.instagram, 'NICHO': cuenta.nicho, 'PUBLICO': cuenta.publico,
        'IDIOMA': cuenta.idioma, 'IDIOMA_NOMBRE': cuenta.idioma_nombre, 'MONEDA': cuenta.moneda,
        'AVISO_LEGAL': cuenta.aviso_legal, 'DINAMICA': dinamica,
        'PROHIBIDAS': ', '.join(f'«{p}»' for p in cuenta.prohibidas) or '(ninguna)',
        'EXPLICA': explica['nombre'], 'EXPLICA_ET': explica['etiqueta'],
        'CONTRAPUNTO': otro['nombre'] if otro else '', 'CONTRAPUNTO_ET': otro['etiqueta'] if otro else '',
        'ETIQUETAS': ' o '.join(f'`{p["etiqueta"]}:`' for p in en_juego),
        'PLANOS': ', '.join(p['etiqueta'] for p in en_juego) + (' o «los dos» (solo para una reacción de los dos)' if otro else ' (siempre)'),
        'CARAS': caras or '(no constan)',
        'LORE': '\n'.join(f'- {x}' for x in cuenta.lore) or '- (la cuenta no tiene lore todavía: el humor sale de las cartas)',
        'DURACION_MAX_S': int(float(cuenta.estilo.get('duracion_max_s') or 90)),
        'ESTADO': estado, 'LEYENDA': leyenda,
        # cómo se llama a cada personaje en lo publicado (cuenta.yaml → nombre_publico; decisión 4-nov-2026)
        'NOMBRES_PUBLICOS': (getattr(getattr(cuenta, 'base', None), 'nombres_publicos_texto', None)
                             or (lambda: 'Cada personaje se llama por su nombre.'))(),
    }


def receta(cuenta, dinamica, estado):
    v = valores_receta(cuenta, dinamica, estado)
    comun_txt = rellenar((RECETAS / '_comun.md').read_text(encoding='utf-8'), v)
    receta_txt = rellenar((RECETAS / f'{dinamica}.md').read_text(encoding='utf-8'), v)
    return v, comun_txt, receta_txt


def capturas_de(ficha):
    caps = [c for c in ficha.get('capturas') or [] if Path(c).exists()]
    if not caps:
        caps = sorted(str(p) for p in (IG_RESEARCH / 'projects').glob(f'*/hook-screenshots/{ficha["postId"]}_*s.jpg'))[:3]
    return caps


def transcripcion_de(ficha):
    t = ficha.get('transcripcion')
    if t and Path(t).exists():
        return t
    hits = sorted((IG_RESEARCH / 'projects').glob(f'*/transcripts/{ficha["postId"]}.txt'))
    return str(hits[0]) if hits else '(no hay transcripción: usa las capturas y el pie)'


# ---------------------------------------------------------------- escribir

def escribir(cuenta, n=1, fichas_path=None, postids=None, dinamica=None, salida=None, repetir=False, modelo='opus',
             dry_run=False, timeout=2700):
    dinamica = dinamica or cuenta.dinamica
    if dinamica not in DINAMICAS:
        sys.exit(f'Dinámica desconocida: {dinamica} (valen {", ".join(DINAMICAS)})')
    salida = Path(salida) if salida else cuenta.guiones
    hoy = date.today().isoformat()
    dir_trazas = cuenta.datos / 'escritura' / hoy
    usados = postids_usados(cuenta.guiones, salida)
    fichas = leer_fichas(cuenta, fichas_path)
    elegidas = elegir(fichas, n, usados, postids, repetir)
    log(f'{len(fichas)} fichas; {len(usados)} reels ya tienen guion; escribo {len(elegidas)} ({dinamica})')
    if not elegidas:
        return []
    estado = f'Tanda del {fecha_larga()} · fábrica de guiones, dinámica {dinamica}: v1, pendiente de revisión.'
    v, comun_txt, receta_txt = receta(cuenta, dinamica, estado)
    plantilla = (PROMPTS / 'PROMPT-escribir.md').read_text(encoding='utf-8')
    hechos = []
    for f in elegidas:
        numero = siguiente_numero(cuenta.guiones, salida)
        for h in hechos:   # en dry-run no se escribe nada: que no repitan número
            numero = max(numero, h['numero'] + 1)
        archivo = salida / f'{numero:02d}-{slug(f.get("tema_clave") or f.get("tema") or f["postId"])}.md'
        inv = inventario(cuenta.guiones, salida)
        ficha_prompt = {k: x for k, x in f.items() if not k.startswith('_') and k not in ('transcripcion', 'capturas')}
        caps = capturas_de(f)
        trans = transcripcion_de(f)
        check_cmd = f'python3 {CHECK} {" ".join(cuenta.args_cli())} {archivo}'
        prompt = rellenar(plantilla, {
            **v, 'NUMERO': f'{numero:02d}', 'ARCHIVO': str(archivo), 'PERSONAJES': bloque_personajes(cuenta, dinamica),
            'RECETA': receta_txt, 'COMUN': comun_txt, 'FICHA': json.dumps(ficha_prompt, ensure_ascii=False, indent=1),
            'TRANSCRIPCION': trans, 'CAPTURAS': ', '.join(caps) or '(no hay)',
            'PALABRAS_USADAS': ', '.join(sorted({g['palabra'].upper() for g in inv if g['palabra']})) or '(ninguna)',
            'TITULOS': '\n'.join(f'- {g["numero"]:02d} · {g["titulo"]}' for g in inv) or '- (ninguno)',
            'CHECK_CMD': check_cmd,
        })
        add_dirs = {str(RAIZ), str(cuenta.guiones), str(Path(trans).parent) if Path(trans).exists() else None,
                    *[str(Path(c).parent) for c in caps], *[str(p['ruta']) for p in cuenta.personajes if p['ruta']]}
        log(f'guion {numero:02d} ← @{f.get("cuenta")} {f["postId"]} · {f.get("tema", "")[:70]}')
        if not dry_run:
            salida.mkdir(parents=True, exist_ok=True)
        r = comun.lanzar(prompt, f'escribir-{numero:02d}', dir_trazas, cwd=salida, salida=archivo, modelo=modelo,
                         herramientas=HERRAMIENTAS, add_dirs=add_dirs, timeout=timeout, dry_run=dry_run)
        item = {'numero': numero, 'archivo': str(archivo), 'postId': f['postId'], 'dinamica': dinamica, 'ok': r.ok,
                'traza': str(r.traza), 'error': r.error[-500:] if not r.ok else ''}
        if not dry_run and archivo.exists():
            from guiones.check import revisar_archivo
            item['check'] = revisar_archivo(archivo, cuenta)
            item['ok'] = r.ok and item['check']['ok']
            log(f'  → {archivo.name}: {"bien" if item["ok"] else "con fallos"} · {item["check"]["palabra"]} · '
                f'{item["check"]["palabras_habladas"]} palabras · errores {len(item["check"]["errores"])}')
        elif not dry_run:
            log(f'  → no dejó {archivo.name}: {r.error[-300:]}')
        hechos.append(item)
    if not dry_run:
        dir_trazas.mkdir(parents=True, exist_ok=True)
        (dir_trazas / f'resumen-{date.today():%Y%m%d}-{hechos[0]["numero"]:02d}.json').write_text(
            json.dumps(hechos, ensure_ascii=False, indent=1), encoding='utf-8')
    return hechos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos_cuenta(ap)
    ap.add_argument('--n', type=int, default=1, help='cuántos guiones (por defecto 1)')
    ap.add_argument('--fichas', help='un fichas.json concreto (por defecto, todos los del radar de la cuenta)')
    ap.add_argument('--postid', action='append', default=[], help='escribir de este reel (se puede repetir)')
    ap.add_argument('--dinamica', choices=DINAMICAS, help='otra dinámica que la de la cuenta (pruebas)')
    ap.add_argument('--salida', help='otra carpeta que rutas.guiones (pruebas); la numeración sigue a las dos')
    ap.add_argument('--repetir', action='store_true', help='pruebas: deja escribir de un reel que ya tiene guion')
    ap.add_argument('--modelo', default='opus')
    a = ap.parse_args()
    cuenta = cargar_cuenta(a.cuenta, a.yaml)
    hechos = escribir(cuenta, n=a.n, fichas_path=a.fichas, postids=a.postid or None, dinamica=a.dinamica,
                      salida=a.salida, repetir=a.repetir, modelo=a.modelo, dry_run=a.dry_run)
    print(json.dumps([{k: h.get(k) for k in ('numero', 'archivo', 'postId', 'dinamica', 'ok')} for h in hechos],
                     ensure_ascii=False))
    sys.exit(0 if all(h['ok'] for h in hechos) else 1)


if __name__ == '__main__':
    main()
