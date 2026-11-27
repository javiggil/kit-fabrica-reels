#!/usr/bin/env python3
"""La voz del bot: los textos de embudo.textos y embudo.votos de cuenta.yaml → EMBUDO_TEXTOS de la web (4-nov-2026).

Todo lo que dice el bot (los DMs y las respuestas públicas) lo dice el personaje que
lleva la cuenta, con su carácter. Los textos viven en cuenta.yaml; este script los rellena, los comprueba y los sube.

Rellena:
    {firma}     embudo.firma (cómo se presenta el bot)
    {marca}     la marca de la cuenta
    {aviso}     el aviso de privacidad ANTES de pedir el email (RGPD art. 13), el mismo de embudo/modulo/reglas.ts
    {guardado}  el aviso de que se guardó el email, con la BAJA y la privacidad
    {ejemplo_email}  nombre@correo.com (en cuenta.yaml no puede ir ningún email, ni de ejemplo)
Deja para el bot {titulo}, {url} y {privacidad}.

Comprueba (y no sube nada si falla):
    - cada pedir_email lleva el aviso y cada entrega, entrega_conocido y baja dicen cómo darse de baja;
    - ninguna palabra prohibida de la cuenta (nada de consejos, también en broma);
    - las palabras de los votos no son las de un magnet de la cuenta (manifiestos);
    - cada respuesta pública cabe holgada en un comentario (300 caracteres);
    - ningún personaje se llama por un nombre prohibido (nombre_publico en cuenta.yaml: por ejemplo, nunca «X»,
      siempre «el vecino»).

Uso:
    python3 -m motor.embudo_textos --cuenta ejemplo                       # enseña el JSON y lo comprueba
    python3 -m motor.embudo_textos --cuenta ejemplo --vercel ~/Developer/mi-web/web   # además lo sube a producción
Después de subirlo, la web tiene que volver a desplegarse para leerlo (las variables se leen al arrancar).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from motor import cuenta as C

CLAVES_LISTA = ['publica', 'pedir_email', 'entrega', 'entrega_conocido', 'entrega_sin_lista']
CLAVES_TEXTO = ['email_no_valido', 'recordar_email', 'baja', 'oferta', 'oferta_boton', 'entrega_boton']


def avisos(marca):
    # los mismos que textosPorDefecto() de embudo/modulo/reglas.ts: el contenido legal no cambia con la voz
    return {
        'aviso': f'Lo guardamos para mandarte cosas de {marca}; BAJA cuando quieras. Privacidad: {{privacidad}}',
        'guardado': f'Guardamos tu email para mandarte cosas de {marca}; te das de baja cuando quieras escribiendo BAJA aquí. '
                    'Privacidad: {privacidad}',
    }


def rellenador(c):
    """La función que pone {firma}, {marca}, {aviso}, {guardado} y {ejemplo_email} (y deja {titulo}, {url} y {privacidad})."""
    # {ejemplo_email}: el validador de cuentas no deja ningún email en el repo, ni el de ejemplo
    v = {'firma': c.firma, 'marca': c.marca, 'ejemplo_email': 'nombre' + chr(64) + 'correo.com', **avisos(c.marca)}
    return lambda t: re.sub(r'\{(firma|marca|aviso|guardado|ejemplo_email)\}', lambda m: v[m.group(1)], str(t))


def construir(c, em):
    rellena = rellenador(c)
    tx = em.get('textos') or {}
    salida = {}
    for k in CLAVES_LISTA:
        if k in tx:
            lista = tx[k] if isinstance(tx[k], list) else [tx[k]]
            salida[k] = [rellena(t) for t in lista]
    for k in CLAVES_TEXTO:
        if k in tx:
            salida[k] = rellena(tx[k])
    votos = em.get('votos') or {}
    if votos:
        salida['votos'] = {str(p): [rellena(t) for t in (l if isinstance(l, list) else [l])] for p, l in votos.items()}
    return salida


def comprobar(c, t):
    fallos = []
    # Decisión 5-nov-2026: los DMs como en su cuenta personal (comentario → botón → «¿a qué correo te lo mando?» →
    # enlace), sin la página de privacidad en el chat (parecía el lead magnet). Se queda la BAJA en la entrega.
    # La guía va en un botón de enlace (entrega_boton): el texto no lleva {url} ni BAJA (decisión 5-nov-2026)
    for k in ['oferta_boton', 'entrega_boton']:
        if k in t and len(t[k]) > 20:
            fallos.append(f'{k}: el título del botón no puede pasar de 20 caracteres (Instagram)')
    if 'baja' in t and not re.search(r'baja', t['baja'], re.I):
        fallos.append('baja tiene que decir que se ha dado de baja')
    todos = [s for k, x in t.items() if k != 'votos' for s in (x if isinstance(x, list) else [x])]
    todos += [s for l in t.get('votos', {}).values() for s in l]
    norm = lambda s: C.normalizar_palabra(s).lower()
    for p in c.prohibidas:
        for s in todos:
            if re.search(rf'(?<!\w){re.escape(norm(p))}(?!\w)', norm(s)):
                fallos.append(f'palabra prohibida «{p}» en «{s[:60]}…»')
    # los nombres que el público no lee (decisión 4-nov-2026): la misma regla que la puerta del magnet y del caption (cuenta.nombres_prohibidos_en)
    for s in todos:
        for nombre, trozo in c.nombres_prohibidos_en(s):
            publico = (getattr(c, 'nombres_prohibidos', {}) or {}).get(nombre)
            fallos.append(f'llama «{nombre}» a un personaje' + (f' (en lo publicado es «{publico}»)' if publico else '')
                          + f': «…{trozo}…»')
    for s in t.get('publica', []) + [s for l in t.get('votos', {}).values() for s in l]:
        if len(s) > 300:
            fallos.append(f'respuesta pública de más de 300 caracteres: «{s[:60]}…»')
    # las palabras de voto no pueden ser las de un magnet (si no, manda el magnet y el voto no se oye)
    try:
        dirm = c.ruta('manifiestos')
        palabras = {C.normalizar_palabra(json.loads(p.read_text()).get('palabra') or '')
                    for p in Path(dirm).glob('*.json')} - {''}
    except Exception:
        palabras = set()
    for p in t.get('votos', {}):
        if C.normalizar_palabra(p) in palabras:
            fallos.append(f'el voto {p} es la palabra de un magnet')
    return fallos


# ── Los textos de cada vídeo (embudo.textos_por_video; motor/textos_video.py) ────────────────────────────

# Las claves que puede llevar un vídeo y cuántas variaciones (las mismas que valida la web: reglas.ts, validarTextosVideo)
CLAVES_VIDEO = {'publica': (4, 6), 'pedir_email': (3, 5), 'entrega': (2, 4), 'entrega_conocido': (2, 4)}
LARGO_PUBLICA_VIDEO = 200         # la web admite 300; el vídeo, más corto
LARGO_DM = 900                    # Instagram corta en 1000
MARCADORES_BOT = {'titulo', 'url', 'privacidad'}


def comprobar_video(c, t, palabra=None):
    """Los fallos de los textos de un vídeo YA rellenos (con rellenador): las mismas comprobaciones que comprobar()
    (avisos, BAJA, {url}, prohibidas, largo) más las del vídeo: solo sus cuatro claves y cuántas, la pública en 200
    caracteres y sin gritar la PALABRA que ha comentado la persona, ningún marcador suelto ni URL escrita a mano."""
    if not isinstance(t, dict):
        return ['los textos no son un objeto JSON']
    fallos = []
    for k in t:
        if k not in CLAVES_VIDEO:
            fallos.append(f'«{k}» no es una clave de los textos de un vídeo ({", ".join(CLAVES_VIDEO)})')
    for k, (minimo, maximo) in CLAVES_VIDEO.items():
        lista = t.get(k)
        if not isinstance(lista, list) or not all(isinstance(s, str) and s.strip() for s in lista):
            fallos.append(f'{k}: tiene que ser una lista de textos'); continue
        if not minimo <= len(lista) <= maximo:
            fallos.append(f'{k}: {len(lista)} variaciones (tienen que ser {minimo})')
        if len({s.strip() for s in lista}) < len(lista):
            fallos.append(f'{k}: hay variaciones repetidas')
    if fallos:
        return fallos
    fallos += [f for f in comprobar(c, {k: t[k] for k in CLAVES_VIDEO}) if not f.startswith('el voto ')]
    for s in t['publica']:
        if len(s) > LARGO_PUBLICA_VIDEO:
            fallos.append(f'respuesta pública de {len(s)} caracteres (máximo {LARGO_PUBLICA_VIDEO}): «{s[:60]}…»')
        if palabra and any(re.search(rf'(?<!\w){re.escape(f)}(?!\w)', s)
                           for f in {palabra.strip().upper(), C.normalizar_palabra(palabra)}):
            fallos.append(f'la respuesta pública repite la palabra {palabra} que ha comentado la persona: «{s[:60]}…»')
    for k in ('pedir_email', 'entrega', 'entrega_conocido'):
        for s in t[k]:
            if len(s) > LARGO_DM:
                fallos.append(f'{k} de {len(s)} caracteres (máximo {LARGO_DM}): «{s[:60]}…»')
    for k, lista in t.items():
        for s in lista:
            sueltos = set(re.findall(r'\{(\w+)\}', s)) - MARCADORES_BOT
            if sueltos:
                fallos.append(f'{k}: marcador que nadie rellena ({", ".join(sorted(sueltos))}): «{s[:60]}…»')
            if re.search(r'https?://|www\.|@\w', s):
                fallos.append(f'{k}: URL, email o @ escritos a mano (el enlace va con {{url}}): «{s[:60]}…»')
    return fallos


def subir(web, valor):
    web = str(Path(web).expanduser())
    npx = [shutil.which('npx') or 'npx', '--yes', 'vercel@latest']
    subprocess.run(npx + ['env', 'rm', 'EMBUDO_TEXTOS', 'production', '-y'], cwd=web, capture_output=True, text=True)
    r = subprocess.run(npx + ['env', 'add', 'EMBUDO_TEXTOS', 'production'], cwd=web, input=valor, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'no se pudo subir EMBUDO_TEXTOS: {r.stderr[-500:]}')
    print('EMBUDO_TEXTOS subido a production. Para que la web lo lea hay que desplegar: si hay código del embudo por subir,\n'
          '  python3 -m motor.desplegar_web --cuenta <cuenta> -m "…"; si no, python3 -m motor.desplegar_web --cuenta <cuenta> --redeploy')


def main():
    ap = argparse.ArgumentParser(description='La voz del bot de la cuenta → EMBUDO_TEXTOS')
    C.añadir_argumento(ap)
    ap.add_argument('--vercel', metavar='WEB', help='carpeta de la web enlazada a Vercel: sube EMBUDO_TEXTOS a production')
    a = ap.parse_args()
    c = C.cargar_o_salir(a.cuenta)
    em = C._leer_yaml(c.yaml).get('embudo') or {}
    if not (em.get('textos') or em.get('votos')):
        sys.exit(f'{c.nombre}: embudo.textos está vacío. El bot habla con la voz del personaje que lleva la cuenta: '
                 'escribe sus textos en cuenta.yaml (el modelo es cuentas/ejemplo/cuenta.yaml).')
    t = construir(c, em)
    print(json.dumps(t, ensure_ascii=False, indent=1))
    fallos = comprobar(c, t)
    if fallos:
        print('\nNO VALE:', *fallos, sep='\n  - ')
        sys.exit(1)
    print(f'\nOK: voz de «{em.get("voz") or c.firma}», {sum(len(x) if isinstance(x, list) else 1 for k, x in t.items() if k != "votos")} textos'
          f' y {len(t.get("votos", {}))} votos')
    if a.vercel:
        subir(a.vercel, json.dumps(t, ensure_ascii=False))


if __name__ == '__main__':
    main()
