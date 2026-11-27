"""CHATTERBOX EN CASTELLANO: genera frases con Chatterbox Multilingual y los pesos de español de España
(ResembleAI/Chatterbox-Multilingual-es-es, licencia MIT). Elegido el 1-nov-2026 para la voz de X (castellano).

    ~/venvs/chatterbox/bin/python -I motor/voz_chatterbox.py trabajos.json
    trabajos.json = [{"texto", "ref", "salida", "semilla", "exaggeration", "cfg_weight"}, ...]

Lo llama motor/voz.py (que corre en el entorno de F5) para las frases de los personajes con «motor»: «chatterbox».
- Una sola carga del modelo para todas las frases del lote.
- La frase entera va en una llamada: Chatterbox ya hace las pausas de la puntuación (no hace falta el truco de F5).
- Pesos: el T3 de es-ES sobre el modelo multilingüe base; el decodificador (s3gen) es el del base, porque el s3gen_v3
  del repositorio es-ES no encaja con chatterbox-tts 0.1.7 (1-nov). Si se actualiza la librería, probar el suyo.
- Todo lo que genera Chatterbox lleva una marca de agua inaudible (Perth) de Resemble.
"""
import glob
import json
import os
import sys
from pathlib import Path

import torch
import torchaudio as ta
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
from huggingface_hub import snapshot_download

BASE = 'ResembleAI/chatterbox'
ES_ES = 'ResembleAI/Chatterbox-Multilingual-es-es'


def carpeta_pesos():
    base = Path(snapshot_download(BASE, allow_patterns=['ve.pt', 't3_mtl23ls_v2.safetensors', 's3gen.pt', 'grapheme_mtl_merged_expanded_v1.json', 'conds.pt', 'Cangjie5_TC.json']))
    eses = Path(snapshot_download(ES_ES, allow_patterns=['t3_es_es.safetensors', 'grapheme_mtl_merged_expanded_v1.json']))
    ck = Path(os.path.expanduser('~/.cache/fabrica-reels/chatterbox-es-es'))   # solo enlaces a la caché de Hugging Face: se rehace solo
    ck.mkdir(parents=True, exist_ok=True)
    enlaces = {'ve.pt': base / 've.pt', 'conds.pt': base / 'conds.pt', 'Cangjie5_TC.json': base / 'Cangjie5_TC.json', 's3gen.pt': base / 's3gen.pt',
               'grapheme_mtl_merged_expanded_v1.json': eses / 'grapheme_mtl_merged_expanded_v1.json', 't3_mtl23ls_v2.safetensors': eses / 't3_es_es.safetensors'}
    for k, v in enlaces.items():
        (ck / k).unlink(missing_ok=True)
        (ck / k).symlink_to(v)
    return ck


def main():
    trabajos = json.load(open(sys.argv[1], encoding='utf-8'))
    if not trabajos:
        return
    # Mac con Apple Silicon: MPS; Windows/Linux con NVIDIA: CUDA; si no, CPU (funciona, pero muy lento)
    if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available():
        dev = 'mps'
    elif torch.cuda.is_available():
        dev = 'cuda'
    else:
        dev = 'cpu'
        print('AVISO: sin GPU (ni MPS ni CUDA): Chatterbox va en CPU y será muy lento', file=sys.stderr, flush=True)
    m = ChatterboxMultilingualTTS.from_local(carpeta_pesos(), dev)
    for t in trabajos:
        torch.manual_seed(int(t.get('semilla', 7)))
        w = m.generate(t['texto'], language_id='es', audio_prompt_path=t['ref'],
                       exaggeration=float(t.get('exaggeration', 0.5)), cfg_weight=float(t.get('cfg_weight', 0.5)))
        ta.save(t['salida'], w, m.sr)
        print('chatterbox', os.path.basename(t['salida']), round(w.shape[-1] / m.sr, 2), 's', flush=True)


if __name__ == '__main__':
    main()
