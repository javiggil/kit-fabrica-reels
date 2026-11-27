#!/usr/bin/env python3
"""EL HOOK DEL ORIGINAL (decisión 18-nov-2026): si el reel original enseña un texto o una imagen en el hook, el nuestro también.

    python3 -m motor.hook_original <guion NN-slug.md> --dir <carpeta> [--marca «Mi Marca»] [--modelo sonnet]

Solo el hook. El texto se pone los mismos segundos que en el original y la imagen se abre en una ventana de Windows.
Baja el reel de la «Referencia» de la ficha del guion, saca sus primeros segundos, un claude los mira
(prompts/hook-original.md) y deja <carpeta>/hook-original.json, con las imágenes recortadas en <carpeta>/imagen-N.png.

Si el guion no trae referencia o el reel no se puede bajar, deja {"sin_original": motivo} y la fábrica sigue con un aviso.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import claude_headless  # noqa: E402

PROMPT = RAIZ / 'motor' / 'prompts' / 'hook-original.md'
WHISPER = Path.home() / '.cache/hyperframes/whisper/models/ggml-medium.bin'
SEGUNDOS = 14          # lo que se mira del principio del original: ningún hook llega más lejos
HERRAMIENTAS = ['Read', 'Write', 'Bash(ffmpeg:*)', 'Bash(ffprobe:*)', 'Bash(ls:*)']


def referencia(texto):
    """La URL de la línea «**Referencia:**» de la ficha; los reels de Instagram, sin el usuario en medio."""
    m = re.search(r'\*\*Referencia:\*\*[^\n]*?(https?://[^\s)»]+)', texto)
    if not m:
        return None
    url = m.group(1).rstrip('.,;')
    c = re.search(r'instagram\.com/(?:[\w.]+/)?(?:reel|reels|p)/([\w-]+)', url)
    return f'https://www.instagram.com/reel/{c.group(1)}/' if c else url


def hook_ficha(texto):
    m = re.search(r'\*\*Hook del original:\*\*\s*([^\n]+)', texto)
    return m.group(1).strip() if m else '(la ficha no lo trae)'


def corre(orden, timeout=600):
    return subprocess.run([str(x) for x in orden], capture_output=True, text=True, timeout=timeout)


def bajar(url, destino):
    if destino.exists() and destino.stat().st_size > 0:
        return None
    r = corre(['yt-dlp', '--no-warnings', '-q', '-f', 'mp4/best', '-o', destino, url])
    if r.returncode or not destino.exists():
        return (r.stderr or r.stdout or 'yt-dlp no ha dejado el vídeo').strip()[-300:]
    return None


def medidas(video):
    r = corre(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
               '-of', 'csv=p=0', video])
    a, b = r.stdout.strip().split('\n')[0].split(',')[:2]
    return int(a), int(b)


def fotogramas(video, carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    for f in carpeta.glob('s*.png'):
        f.unlink()
    for i in range(SEGUNDOS * 2):
        s = i / 2
        corre(['ffmpeg', '-v', 'error', '-y', '-ss', s, '-i', video, '-frames:v', 1, '-vf', 'scale=540:-2',
               carpeta / f's{s:05.1f}.png'])
    hoja = carpeta.parent / 'hoja-original.png'
    corre(['ffmpeg', '-v', 'error', '-y', '-t', SEGUNDOS, '-i', video, '-vf', 'fps=2,scale=270:-2,tile=7x4',
           '-frames:v', 1, hoja])
    return hoja


def transcribe(video, carpeta):
    wav = carpeta / 'audio.wav'
    corre(['ffmpeg', '-v', 'error', '-y', '-t', SEGUNDOS + 4, '-i', video, '-ar', 16000, '-ac', 1, wav])
    if not WHISPER.exists():
        return '(sin transcripción: falta el modelo de whisper)'
    r = corre(['whisper-cli', '-m', WHISPER, '-l', 'auto', '-np', '-f', wav])
    return r.stdout.strip() or '(no se oye nada)'


def recortes(datos, video, carpeta, ancho, alto):
    n = 0
    for e in datos.get('elementos') or []:
        if e.get('tipo') != 'imagen' or not e.get('recorte_pct'):
            continue
        n += 1
        r = e['recorte_pct']
        w, h = int(ancho * r['ancho'] / 100), int(alto * r['alto'] / 100)
        x, y = int(ancho * r['x'] / 100), int(alto * r['y'] / 100)
        s = e.get('fotograma_s', e.get('desde_s', 0))
        destino = carpeta / f'imagen-{n}.png'
        corre(['ffmpeg', '-v', 'error', '-y', '-ss', s, '-i', video, '-frames:v', 1, '-vf', f'crop={w}:{h}:{x}:{y}', destino])
        if destino.exists():
            e['archivo'] = destino.name


def analizar(guion, carpeta, marca='la cuenta', idioma='español', modelo='sonnet'):
    """Deja <carpeta>/hook-original.json y lo devuelve."""
    guion, carpeta = Path(guion), Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / 'hook-original.json'
    if salida.exists():
        return json.loads(salida.read_text(encoding='utf-8'))
    def sin(motivo):
        d = {'sin_original': motivo}
        salida.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        return d
    texto = guion.read_text(encoding='utf-8')
    url = referencia(texto)
    if not url:
        return sin('el guion no trae referencia')
    video = carpeta / 'original.mp4'
    fallo = bajar(url, video)
    if fallo:
        return sin(f'no se ha podido bajar {url}: {fallo}')
    ancho, alto = medidas(video)
    fotos = carpeta / 'fotogramas'
    hoja = fotogramas(video, fotos)
    r = claude_headless.ejecutar(
        PROMPT, {'MARCA': marca, 'IDIOMA': idioma, 'GUION': guion, 'HOOK_FICHA': hook_ficha(texto), 'ORIGINAL': video,
                 'ANCHO': ancho, 'ALTO': alto, 'FOTOGRAMAS': fotos, 'HOJA': hoja, 'CARPETA': carpeta,
                 'TRANSCRIPCION': transcribe(video, carpeta), 'SALIDA': salida},
        cwd=carpeta, add_dirs=[carpeta], modelo=modelo, permisos='acceptEdits', salida_esperada=salida,
        timeout=1800, herramientas=HERRAMIENTAS, traza=carpeta / 'claude.jsonl')
    if not isinstance(r.datos, dict):
        salida.unlink(missing_ok=True)
        return {'sin_original': f'claude no ha dejado el análisis (rc {r.rc})'}
    datos = r.datos
    recortes(datos, video, carpeta, ancho, alto)
    salida.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding='utf-8')
    return datos


def copiar_imagenes(datos, carpeta, proyecto):
    """Las imágenes recortadas, a <proyecto>/hook-original/ para que las escenas las usen."""
    destino = Path(proyecto) / 'hook-original'
    for e in datos.get('elementos') or []:
        if e.get('archivo'):
            destino.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(carpeta) / e['archivo'], destino / e['archivo'])


def bloque(datos):
    """Lo que se les cuenta a los prompts de escenas y de QA."""
    if not datos or datos.get('sin_original'):
        return f'(sin datos del original: {(datos or {}).get("sin_original", "no se ha analizado")}. Esta regla no aplica.)'
    L = [f'El hook del original dura hasta el segundo {datos.get("hook_hasta_s", "?")}.']
    if datos.get('clave_visual'):
        L.append(f'Lo que hace que se entienda: {datos["clave_visual"]}')
    elementos = datos.get('elementos') or []
    if not elementos:
        L.append('No lleva ningún texto ni imagen en pantalla aparte de los subtítulos.')
    for e in elementos:
        tramo = f'del segundo {e.get("desde_s")} al {e.get("hasta_s")}'
        if e.get('tipo') == 'texto':
            L.append(f'- TEXTO {tramo}, GIGANTE con TEXTO_HOOK salvo que sea un cartel del decorado: «{e.get("traduccion") or e.get("original")}» (original: «{e.get("original")}»; {e.get("donde", "")})')
        else:
            ruta = f'hook-original/{e["archivo"]}' if e.get('archivo') else '(sin recorte: dibújala)'
            L.append(f'- IMAGEN {tramo}: {e.get("descripcion", "")} · archivo {ruta}')
    return '\n'.join(L)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('guion')
    ap.add_argument('--dir', required=True)
    ap.add_argument('--marca', default='Mi Marca')
    ap.add_argument('--modelo', default='sonnet')
    a = ap.parse_args()
    d = analizar(a.guion, a.dir, marca=a.marca, modelo=a.modelo)
    print(bloque(d))
