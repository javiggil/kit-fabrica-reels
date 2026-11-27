#!/usr/bin/env python3
"""sintetiza.py: el banco de sonidos de la serie, fabricado aquí desde cero (19-nov-2026). Sin licencias ni descargas.
Vuelve a generar todos los .wav de esta carpeta, siempre iguales: python3 sintetiza.py
En whoosh-in, riser y reversa el golpe es la ÚLTIMA muestra; en el resto, la primera."""
import wave
from pathlib import Path

import numpy as np

SR = 48000
D = Path(__file__).resolve().parent


def guarda(n, x, pico=-3):
    x = np.asarray(x, float)
    if x.ndim == 1: x = np.column_stack([x, x])
    x = x / (np.abs(x).max() + 1e-9) * 10 ** (pico / 20)
    m = min(int(0.003 * SR), len(x)); x[-m:] *= np.linspace(1, 0, m)[:, None]
    with wave.open(str(D / f'{n}.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())


def T(d): return np.arange(int(d * SR)) / SR
def rn(n, s): return np.random.default_rng(s).standard_normal(n)
def banda(x, f0, f1):
    X = np.fft.rfft(x); F = np.fft.rfftfreq(len(x), 1 / SR); X[(F < f0) | (F > f1)] = 0
    return np.fft.irfft(X, len(x))
def sen(f, t): return np.sin(2 * np.pi * np.cumsum(f * np.ones_like(t)) / SR)
def dec(t, tau, a=0.001): return np.exp(-t / tau) * np.minimum(t / a, 1)
def campana(t): return np.sin(np.pi * t / t[-1]) ** 2
def pon(y, x, seg, g=1.0):
    i = int(seg * SR); n = min(len(x), len(y) - i)
    if n > 0: y[i:i + n] += x[:n] * g
    return y
def pan(x, a):
    return np.column_stack([x * np.cos(a * np.pi / 2) * 1.41, x * np.sin(a * np.pi / 2) * 1.41])


def whoosh(dur, f0, f1, s):
    r = np.random.default_rng(s); n = int(dur * SR); N, H = 2048, 256; y = np.zeros((n + N, 2)); v = np.hanning(N)
    F = np.fft.rfftfreq(N, 1 / SR); ru = r.standard_normal((n + N, 2))
    for i in range(0, n, H):
        p = i / n; fc = f0 * (f1 / f0) ** (p ** 1.6); m = np.exp(-0.5 * (np.log2((F + 1) / fc) / (0.75 - 0.2 * p)) ** 2)
        for c in range(2): y[i:i + N, c] += np.fft.irfft(np.fft.rfft(ru[i:i + N, c] * v) * m, N) * v
    x = y[:n]; t = np.linspace(0, 1, n); x = x * (t ** 3.2 * np.minimum((1 - t) * dur / 0.006, 1))[:, None]
    a = 0.5 + 0.28 * np.sin(np.pi * t * 1.5); x[:, 0] *= np.cos(a * np.pi / 2) * 1.41; x[:, 1] *= np.sin(a * np.pi / 2) * 1.41
    return x

def bump(f0, dur, s):
    t = T(dur); f = f0 * (1 + 1.3 * np.exp(-t / 0.016)); fa = 2 * np.pi * np.cumsum(f) / SR
    x = np.tanh(1.5 * np.sin(fa) * dec(t, dur * 0.3, 0.0025)) + 0.22 * np.sin(2 * fa) * np.exp(-t / 0.04)
    return x + 0.2 * banda(rn(len(t), s) * np.exp(-t / 0.005), 0, 1400)

def onda(dur, s, grave=True):
    r = np.random.default_rng(s); n = int(dur * SR); t = np.arange(n) / SR; N, H = 2048, 256; y = np.zeros((n + N, 2)); v = np.hanning(N)
    F = np.fft.rfftfreq(N, 1 / SR); ru = r.standard_normal((n + N, 2))
    for i in range(0, n, H):
        m = 1 / (1 + (F / (110 + 2200 * np.exp(-i / SR / 0.075))) ** 4)
        for c in range(2): y[i:i + N, c] += np.fft.irfft(np.fft.rfft(ru[i:i + N, c] * v) * m, N) * v
    x = y[:n] * dec(t, dur * 0.24, 0.004)[:, None]; x = x / (np.abs(x).max() + 1e-9) * 0.75
    if grave: q = sen(42 * (1 + 0.8 * np.exp(-t / 0.03)), t) * np.exp(-t / (dur * 0.32)); x = x + 0.7 * np.column_stack([q, q])
    return x

def tick(f, s): t = T(0.07); return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.009) + 0.35 * rn(len(t), s) * np.exp(-t / 0.0025)

def golpecito(f, s, g=1.0):
    t = T(0.05)
    return g * (0.8 * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.004) + 0.5 * np.sin(2 * np.pi * 420 * t) * np.exp(-t / 0.008) + 0.7 * banda(rn(len(t), s), 1500, 9000) * np.exp(-t / 0.0015))
def clic_raton(f, s):
    y = np.zeros(int(0.16 * SR)); pon(y, golpecito(f, s), 0); return pon(y, golpecito(f * 1.18, s + 1, 0.55), 0.078)
def clic_ui(f, s):
    t = T(0.05); return np.sin(2 * np.pi * f * t) * dec(t, 0.006) + 0.45 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.003) + 0.15 * rn(len(t), s) * np.exp(-t / 0.0012)
def tecla(f, s):
    t = T(0.1); x = 0.8 * sen(f * (1 + 0.5 * np.exp(-t / 0.006)), t) * dec(t, 0.014) + 0.75 * banda(rn(len(t), s), 900, 6000) * np.exp(-t / 0.004)
    return pon(x, banda(rn(len(t), s + 7), 1200, 5000) * np.exp(-t / 0.003), 0.048, 0.22)
def pop(f):
    t = T(0.13); return sen(f * (0.6 + 0.9 * np.minimum(t / 0.045, 1)), t) * dec(t, 0.024, 0.001)
def gota(f):
    t = T(0.2); x = sen(f * (1 + 2.4 * (np.minimum(t, 0.09) / 0.09) ** 2), t) * dec(t, 0.032, 0.002); return pon(x, x[:int(0.08 * SR)], 0.075, 0.24)
def goo(f, s):
    t = T(0.34); r = np.random.default_rng(s); fm = f * (1 + 1.2 * t / t[-1]) * (1 + 0.14 * np.sin(2 * np.pi * (20 + r.random() * 8) * t))
    return np.tanh(2 * sen(fm, t)) * campana(t)
def nota(f):
    t = T(0.75); return (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.2) + 0.24 * np.sin(8 * np.pi * f * t) * np.exp(-t / 0.05) + 0.06 * np.sin(2 * np.pi * 9.2 * f * t) * np.exp(-t / 0.018)) * np.minimum(t / 0.002, 1)
def contador(f, s):
    t = T(0.03); return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.002) + 0.7 * banda(rn(len(t), s), 3000, 11000) * np.exp(-t / 0.0012)
def exito(f1, f2):
    y = np.zeros((int(1.0 * SR), 2)); t = T(0.9)
    for sg, f, g, a in ((0, f1, 0.8, 0.38), (0.095, f2, 1, 0.62)):
        x = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.004 * t)) * dec(t, 0.26, 0.003) + 0.2 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.08); pon(y, pan(x, a), sg, g)
    return y
def brillo(s):
    r = np.random.default_rng(s); y = np.zeros((int(1.0 * SR), 2)); t = T(0.5)
    for i in range(16):
        f = 3000 + r.random() * 6500; pon(y, pan(np.sin(2 * np.pi * f * t) * dec(t, 0.05 + r.random() * 0.1, 0.002), r.random()), i * 0.028 + r.random() * 0.03, 0.5 + r.random() * 0.5)
    return y
def cristal(f):
    t = T(0.8); return (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.22) + 0.5 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t / 0.09) + 0.25 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t / 0.03)) * np.minimum(t / 0.001, 1)
def aterriza(f, s):
    t = T(0.42); x = 1.2 * bump(f, 0.42, s) + 0.7 * banda(rn(len(t), s + 1), 200, 2500) * np.exp(-t / 0.03) + 0.5 * banda(rn(len(t), s + 2), 2000, 7000) * np.exp(-t / 0.012); return x
def papel(s, d=0.26):
    t = T(d); r = np.random.default_rng(s); fl = 0.55 + 0.45 * np.interp(t, np.linspace(0, d, 16), r.random(16)); return banda(rn(len(t), s), 1500, 8000) * campana(t) * fl
def swipe(s, d=0.2):
    t = T(d); x = banda(rn(len(t), s), 700, 6500) * campana(t) ** 1.5; a = t / t[-1]; a = a if s % 2 else 1 - a
    return np.column_stack([x * np.cos(a * np.pi / 2) * 1.41, x * np.sin(a * np.pi / 2) * 1.41])
def riser(dur, s):
    x = whoosh(dur, 170, 7500, s); t = T(dur)[:len(x)]; q = sen(90 * (10 ** (t / t[-1])), t) * (t / t[-1]) ** 3 * 0.34; return x + np.column_stack([q, q])
def reversa(dur, s):
    t = T(dur); x = banda(rn(len(t), s), 1800, 13000) * np.exp(-t / (dur * 0.26)); y = banda(rn(len(t), s + 1), 1800, 13000) * np.exp(-t / (dur * 0.26)); return np.column_stack([x[::-1], y[::-1]])
def interruptor(f, s):
    y = np.zeros(int(0.09 * SR)); pon(y, clic_ui(f, s), 0); return pon(y, clic_ui(f * 1.42, s + 1), 0.036, 0.8)
def burbujeo(s):
    r = np.random.default_rng(s); y = np.zeros((int(0.9 * SR), 2))
    for i in range(11): pon(y, pan(pop(420 + r.random() * 900), r.random()), r.random() * 0.68, 0.45 + r.random() * 0.55)
    return y
def cursor(s): t = T(0.32); return banda(rn(len(t), s), 500, 2400) * campana(t)
def enviar(): t = T(0.2); return sen(320 * (4.8 ** np.minimum(t / 0.14, 1)), t) * dec(t, 0.05, 0.003) + 0.3 * banda(rn(len(t), 5), 2000, 9000) * campana(t)
def recibir():
    y = np.zeros(int(0.5 * SR)); pon(y, nota(784), 0, 0.8); return pon(y, nota(1174.7), 0.07)
def trazo(s, d=0.8):
    t = T(d); r = np.random.default_rng(s); fl = np.interp(t, np.linspace(0, d, int(d * 28)), r.random(int(d * 28))) ** 2; return banda(rn(len(t), s), 2500, 9000) * fl * campana(t) ** 0.5
def sub(): t = T(0.9); return sen(54 - 18 * t / t[-1], t) * dec(t, 0.3, 0.006)
def moneda(f):
    t = T(0.42); c = (np.sin(2 * np.pi * f * t) + 0.7 * np.sin(2 * np.pi * 1.48 * f * t) + 0.4 * np.sin(2 * np.pi * 2.31 * f * t)) * np.exp(-t / 0.12) * np.minimum(t / 0.0008, 1); return pon(c, c[:int(0.3 * SR)], 0.065, 0.55)


PENTA = (523.25, 587.33, 659.25, 783.99, 880, 1046.5, 1174.66, 1318.51)
guarda('whoosh-in-corto', whoosh(0.22, 500, 6500, 1), -6); guarda('whoosh-in-medio', whoosh(0.34, 380, 6000, 2), -6); guarda('whoosh-in-largo', whoosh(0.55, 260, 5500, 3), -6)
for i, f in enumerate((58, 66, 74), 1): guarda(f'bump-suave-{i}', bump(f, 0.3, i), -3)
guarda('onda-1', onda(0.8, 11), -4); guarda('onda-2', onda(1.1, 12), -4); guarda('cola-1', onda(0.9, 13, False), -5); guarda('cola-2', onda(1.2, 14, False), -5)
guarda('tick-1', tick(1900, 21), -8); guarda('tick-2', tick(2600, 22), -8)
for i, f in enumerate((2300, 2650, 2050), 1): guarda(f'clic-raton-{i}', clic_raton(f, 30 + i))
for i, f in enumerate((1250, 1480, 1760, 1050), 1): guarda(f'clic-ui-{i}', clic_ui(f, 40 + i))
for i, f in enumerate((190, 215, 240, 205, 260, 225), 1): guarda(f'tecla-{i}', tecla(f, 50 + i))
for i, f in enumerate((430, 560, 690, 820, 980), 1): guarda(f'burbuja-{i}', pop(f))
for i, f in enumerate((520, 640, 760, 900), 1): guarda(f'gota-{i}', gota(f))
for i, f in enumerate((130, 165, 205), 1): guarda(f'goo-{i}', goo(f, 60 + i))
for i, f in enumerate(PENTA, 1): guarda(f'nota-{i}', nota(f))
for i, f in enumerate((3300, 3700, 3050), 1): guarda(f'contador-{i}', contador(f, 70 + i))
guarda('exito-1', exito(1318.5, 1975.5)); guarda('exito-2', exito(1174.7, 1760))
for i in (1, 2, 3): guarda(f'brillo-{i}', brillo(80 + i))
for i, f in enumerate((2950, 3400), 1): guarda(f'cristal-{i}', cristal(f))
for i, f in enumerate((56, 64), 1): guarda(f'aterriza-{i}', aterriza(f, 90 + i), -2)
for i in (1, 2, 3): guarda(f'papel-{i}', papel(100 + i))
for i in (1, 2, 3, 4): guarda(f'swipe-{i}', swipe(110 + i))
guarda('riser-1', riser(1.1, 121)); guarda('riser-2', riser(1.7, 122)); guarda('reversa-1', reversa(0.5, 123)); guarda('reversa-2', reversa(0.8, 124))
for i, f in enumerate((1600, 1900), 1): guarda(f'interruptor-{i}', interruptor(f, 130 + i))
for i in (1, 2, 3): guarda(f'burbujeo-{i}', burbujeo(140 + i))
for i in (1, 2): guarda(f'cursor-{i}', cursor(150 + i))
guarda('enviar-1', enviar()); guarda('recibir-1', recibir())
for i in (1, 2, 3): guarda(f'trazo-{i}', trazo(160 + i))
guarda('sub-1', sub())
for i, f in enumerate((4100, 4700, 3700), 1): guarda(f'moneda-{i}', moneda(f))
print(len(list(D.glob('*.wav'))), 'sonidos')
