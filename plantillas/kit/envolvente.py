"""Envolvente de un audio de voz para mover la boca de un personaje.

Saca un valor de 0 a 1 por fotograma (RMS normalizado al percentil 95) y lo escribe en JSON.
Uso: python envolvente.py audio.wav [fps=30] > env.json
"""
import json
import sys

import numpy as np
import soundfile as sf

ruta = sys.argv[1]
fps = int(sys.argv[2]) if len(sys.argv) > 2 else 30
datos, sr = sf.read(ruta, always_2d=True)
mono = datos.mean(axis=1)
paso = sr / fps
n = int(len(mono) / paso)
rms = np.array([np.sqrt(np.mean(mono[int(i * paso):int((i + 1) * paso)] ** 2) + 1e-12) for i in range(n)])
techo = np.percentile(rms, 95) or 1.0
env = np.clip(rms / techo, 0, 1)
# Un poco de suavizado (3 fotogramas) para que la boca no tiemble con el ruido.
env = np.convolve(env, np.ones(3) / 3, mode="same")
print(json.dumps({"fps": fps, "duracion": round(len(mono) / sr, 3), "env": [round(float(v), 3) for v in env]}))
