#!/usr/bin/env python3
"""Las respuestas del bot propias de cada vídeo (4-nov-2026; común a todas las cuentas).

Cada vídeo lleva sus propias respuestas: cuando comentan la palabra, el bot contesta algo como «muchas gracias, te lo
enviamos», pero con el toque del personaje y personalizado para ese vídeo. El esquema siempre es el mismo; cada vídeo
tiene tres o cuatro variantes que se alternan al azar.

Con `embudo.textos_por_video: true` en cuenta.yaml, al hacer el magnet (contenido.preparar, después del caption) un
`claude -p` con la voz de la cuenta (embudo.voz, las cartas de los personajes y embudo.textos como modelo de tono)
escribe, a partir de la ficha del guion, el título de la guía y la palabra (motor/prompts/textos-video.md):
    publica[4]            la respuesta pública al comentario (≤ 200 caracteres, con el tema del vídeo)
    pedir_email[3]        el DM que pide el email, con {aviso}
    entrega[2]            el DM con la guía, con {url} y {guardado}
    entrega_conocido[2]   a quien ya nos dio el email, con {url}, BAJA y {privacidad}
Se rellenan {firma}, {aviso} y {guardado} (motor/embudo_textos.py) y pasan el verificador (comprobar_video: marcadores,
prohibidas y largos) con UNA ronda de arreglo. Si siguen sin pasar, el vídeo usa los de la cuenta: no se aplaza por esto.

Dejan en la carpeta del contenido textos-video.json (lo que escribió Claude) y textos.json ({estado, textos, fallos});
en el manifiesto, `textos` (los rellenos, los que van a la web en POST /api/recursos; null si usa los de la cuenta).
Con false, nada de esto: genéricos o los de la cuenta.

Uso (normalmente lo llaman contenido.preparar y `rutina --textos --solo NN`):
    python3 -m motor.textos_video --cuenta ejemplo --manifiesto <NN-slug>.json [--dry-run]
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402
from motor import embudo_textos  # noqa: E402
from motor.claude_headless import ejecutar  # noqa: E402

PROMPT = Path(__file__).resolve().parent / 'prompts' / 'textos-video.md'
MODELO = 'opus'
TIMEOUT = 20 * 60
HERRAMIENTAS = ['Read', 'Write', 'Edit', 'Glob', 'Grep']


def C():
    return _cuenta.actual()


def log(msg):
    print(f'[{datetime.now():%H:%M:%S}] {msg}', flush=True)


def _leer_json(ruta):
    try:
        return json.loads(Path(ruta).read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None


def _escribir_json(ruta, datos):
    ruta = Path(ruta)
    tmp = ruta.with_suffix(ruta.suffix + '.tmp')
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(ruta)


def textos_cuenta(c):
    """Los textos de la cuenta (embudo.textos, sin rellenar) de las cuatro claves: el modelo de tono del prompt."""
    tx = (_cuenta._leer_yaml(c.yaml).get('embudo') or {}).get('textos') or {}
    modelo = {k: tx[k] for k in embudo_textos.CLAVES_VIDEO if tx.get(k)}
    return json.dumps(modelo, ensure_ascii=False, indent=1) if modelo else '(la cuenta no tiene textos propios: inventa el tono con la voz de arriba)'


def _arreglos(fallos):
    if not fallos:
        return ''
    lista = '\n'.join(f'- {f}' for f in fallos)
    return (f'## ARREGLO (segunda y última ronda)\n\nYa hay unos textos en el fichero de salida que NO pasaron el '
            f'verificador (los marcadores {{aviso}} y {{guardado}} ya salen puestos en estos fallos). Léelos y arregla '
            f'exactamente esto, sin tocar lo que está bien:\n\n{lista}')


def rellenar_textos(c, crudo):
    """Lo que escribió Claude → los textos con {firma}, {aviso} y {guardado} puestos (solo las cuatro claves)."""
    if not isinstance(crudo, dict):
        return crudo
    rellena = embudo_textos.rellenador(c)
    return {k: [rellena(s) for s in v] if isinstance(v, list) else v for k, v in crudo.items()}


def generar(dir_, guion, ficha, palabra, titulo_guia, manifiesto=None, modelo=None):
    """Escribe y verifica los textos de un vídeo. Devuelve {estado: 'ok' | 'cuenta' | 'no', textos, fallos, rondas}:
    'cuenta' = no pasaron (el vídeo usa los de la cuenta); 'no' = la cuenta no los quiere (textos_por_video false).
    Nunca lanza: un fallo de Claude o del disco es 'cuenta'."""
    c = C()
    if not c.textos_por_video:
        return {'estado': 'no', 'textos': None, 'fallos': [], 'rondas': 0}
    dir_ = Path(dir_)
    salida = dir_ / 'textos-video.json'
    resumen = {'estado': 'cuenta', 'textos': None, 'fallos': [], 'rondas': 0, 'palabra': palabra,
               'fecha': f'{datetime.now():%Y-%m-%d %H:%M}'}
    try:
        base = {**c.placeholders(), 'VOZ': c.voz, 'TEXTOS_CUENTA': textos_cuenta(c), 'FICHA': ficha.get('texto') or '',
                'TITULO_GUIA': titulo_guia or ficha.get('titulo') or '(la guía del vídeo)', 'PALABRA': palabra,
                'GUION': guion, 'SALIDA': salida}
        fallos = None
        for ronda in (1, 2):
            if ronda == 1 and salida.exists():
                salida.unlink()
            log(f'{palabra}: textos del bot para este vídeo (ronda {ronda}, {modelo or MODELO})')
            ejecutar(PROMPT, {**base, 'ARREGLOS': _arreglos(fallos)}, cwd=dir_, add_dirs=[], modelo=modelo or MODELO,
                     permisos='acceptEdits', salida_esperada=salida, timeout=TIMEOUT, herramientas=HERRAMIENTAS)
            crudo = _leer_json(salida)
            textos = rellenar_textos(c, crudo)
            fallos = (embudo_textos.comprobar_video(c, textos, palabra) if crudo is not None
                      else ['Claude no dejó un textos-video.json válido'])
            resumen.update(rondas=ronda, fallos=fallos)
            log(f'{palabra}: textos {"OK" if not fallos else f"NO PASAN ({len(fallos)} fallos)"}')
            if not fallos:
                resumen.update(estado='ok', textos=textos)
                break
    except Exception as x:  # noqa: BLE001 · los textos son un extra: el vídeo sigue con los de la cuenta
        resumen['fallos'] = resumen['fallos'] + [f'se cayó: {str(x)[:300]}']
    try:
        _escribir_json(dir_ / 'textos.json', resumen)
        if manifiesto:
            m = _leer_json(manifiesto) or {}
            m['textos'] = resumen['textos']
            m['textos_motivo'] = None if resumen['estado'] == 'ok' else '; '.join(resumen['fallos'])[:500]
            _escribir_json(manifiesto, m)
    except OSError as x:
        log(f'{palabra}: no he podido guardar los textos: {x}')
    if resumen['estado'] != 'ok':
        log(f'{palabra}: el vídeo usará los textos de la cuenta')
    return resumen


def desde_manifiesto(manifiesto, modelo=None):
    """Los textos de un vídeo cuyo magnet ya está hecho (rutina --textos): lee la ficha del guion y el título de la guía."""
    from motor import contenido, web
    m = _leer_json(manifiesto) or {}
    cont = m.get('contenido') or {}
    mag = cont.get('magnet')
    if not m.get('palabra') or not mag or not Path(mag).exists():
        raise RuntimeError(f'{m.get("video") or manifiesto}: sin palabra o sin magnet.md')
    dir_ = Path(cont.get('dir') or Path(mag).parent)
    guion = dir_ / 'guion.md'
    if not guion.exists():
        guion.write_text(contenido.limpiar_guion(Path(m['guion']).read_text(encoding='utf-8')), encoding='utf-8')
    titulo = web.leer_magnet(mag)[0].get('title')
    return generar(dir_, guion, contenido.leer_ficha(m['guion']), m['palabra'], titulo, manifiesto=manifiesto, modelo=modelo)


def main():
    ap = argparse.ArgumentParser(description='Las respuestas del bot propias de un vídeo')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--manifiesto', required=True)
    ap.add_argument('--dry-run', action='store_true', help='solo enseña qué haría (sin claude)')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    if a.dry_run:
        print(f'textos_por_video={c.textos_por_video} · {PROMPT.name} con {MODELO} sobre {a.manifiesto}')
        return
    r = desde_manifiesto(a.manifiesto)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r['estado'] in ('ok', 'no') else 1)


if __name__ == '__main__':
    main()
