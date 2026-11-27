"""REVISA LA VOZ antes de montar (4-nov-2026). Desde la carpeta del reel:

    ~/venvs/voz/bin/python motor/revisa_voz.py guion/guion.md

Transcribe cada frase de voz/lineas/ (ya limpia, como sale al juntar) y avisa de lo que se oyó mal en los vídeos 01-08:
- CORTE: sílaba suelta al final (Chatterbox arranca otra palabra y se queda a medias: «hace como un té y se corta»).
- SOBRA: el transcriptor oye palabras de más al final («Banco, ¿qué?»).
- ESTIRADA: una palabra que dura mucho más de lo normal: tartamudeo («co-cómo afecta») o parón («saluda primero… hombre»).
- Y: frase con voz F5 que empieza por «Y» (F5 la dice «Yo», «O», «A»): se reescribe el guion, no se regenera.
- PARECIDO bajo (< voz.parecido_minimo).
Al final da la lista para `motor/voz.py guion/guion.md --solo N,M` (lo que se arregla regenerando) y la de filas a reescribir.
"""
import json
import os
import re
import sys

import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voz  # noqa: E402
from cifras import dicho  # noqa: E402


def en_letra(t):
    """«365» → «trescientos sesenta y cinco»: el transcriptor escribe las cifras en número y el guion en letra."""
    return re.sub(r'\d+(?:[.,]\d+)*%?', lambda m: ' '.join(dicho(m.group(0))) if dicho(m.group(0)) else m.group(0), t)

LETRAS = lambda t: len(re.sub(r'[^a-záéíóúüñ]', '', t.lower()))


def main():
    guion = sys.argv[1]
    P = os.getcwd()
    cfg = json.load(open(os.path.join(P, 'config.json')))['voz']
    minimo = cfg.get('parecido_minimo', 0.85)
    tmp = os.path.join(P, '.revisa-voz')
    if not os.path.exists(tmp):
        import subprocess
        subprocess.run([voz.NPX, '-y', 'hyperframes', 'init', tmp, '--non-interactive', '--example=blank'], check=True, capture_output=True)
    rehacer, reescribir = [], []
    for i, (q, f) in enumerate(voz.frases(guion), 1):
        w = os.path.join(P, 'voz', 'lineas', f'{i:02d}.wav')
        avisos = []
        if voz.slot(cfg, q).get('motor', 'chatterbox') == 'f5' and re.search(r'(^|[.?!…]\s+)[¿¡]?Y\s', f):
            avisos.append('Y (reescribir sin «Y» delante)'); reescribir.append(i)
        if not os.path.exists(w):
            print(f'{i:02d} {q} FALTA | {f}'); rehacer.append(i); continue
        a, sr = sf.read(w)
        if a.ndim > 1: a = a.mean(axis=1)
        a, cortado = voz.cola_suelta(a, sr)
        if cortado: avisos.append('CORTE (se limpia al juntar)')
        limpio = os.path.join(tmp, 'frase.wav'); sf.write(limpio, a, sr, subtype='PCM_16')
        oido, ws = voz.transcribe(limpio, tmp, con_tiempos=True)
        dicha = voz.pronuncia(f, cfg.get('pronunciacion', {}))
        oido_l = en_letra(oido)
        p = max(voz.parecido(f, oido_l), voz.parecido(dicha, oido_l), voz.parecido(f, oido))
        mal = False
        if p < minimo: avisos.append(f'PARECIDO {p:.2f}'); mal = True
        esp, oi = voz.palabras(dicha), voz.palabras(oido_l)
        if len(oi) > len(esp) + 1 and oi[-1] not in esp[-3:]:
            avisos.append(f'SOBRA al final: «{" ".join(oi[len(esp):])}»'); mal = True
        # la última palabra no cuenta: el transcriptor le pega el silencio del final
        for w_ in ws[:-1]:
            d = (w_.get('end') or 0) - (w_.get('start') or 0)
            if re.search(r'\d', w_['text']): continue   # cifras: su tiempo no se puede medir por letras
            if d > 0.07 * LETRAS(w_['text']) + 0.3:
                avisos.append(f'ESTIRADA «{w_["text"]}» {d:.2f}s'); mal = True
        if mal: rehacer.append(i)
        print(f'{i:02d} {q} {p:.2f} {"; ".join(avisos) or "ok"} | {f} | oído: {oido}', flush=True)
    print('\nRegenerar:', ','.join(map(str, rehacer)) or '-')
    print('Reescribir en el guion (voz F5 con «Y» delante):', ','.join(map(str, reescribir)) or '-')


if __name__ == '__main__':
    main()
