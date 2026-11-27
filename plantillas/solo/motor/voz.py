"""LA VOZ DE LOS PERSONAJES: del guion a voz/voz.wav, cada frase con la voz de quien la dice.

FÁBRICA: la voz de cada personaje sale de su carpeta (voz/config.json, ver personajes/CONTRATO.md) y motor/proyecto.py la
deja en config.json: la del hueco B (derecha, o el único en solo) en la raíz de «voz» y la del hueco X (izquierda) en voz.x.
Motores: f5 (clona una referencia; licencia NO comercial), chatterbox (clona una referencia; MIT), kokoro (voz de catálogo,
no clona a nadie) y say (la voz del sistema: say en Mac, System.Speech en Windows; para pruebas baratas, sin GPU). Lo que hace cada uno depende del MOTOR, no del
personaje: las pausas por comas (trocea_comas) y los huecos largos son cosa de F5; el corte de cola, de Chatterbox.

    ~/venvs/voz/bin/python motor/voz.py guion/guion.md            (desde la carpeta del reel)
    ~/venvs/voz/bin/python motor/voz.py guion/guion.md --solo 1,8 --intentos 6   (rehace solo esas frases; el resto se reutiliza)
    Sin --solo también se reutiliza toda frase que ya esté hecha con el mismo texto (voz/lineas/NN.txt), aunque cambie de fila;
    --todo lo regenera todo. Después: motor/revisa_voz.py guion/guion.md (cortes de palabra, tartamudeos, «Y» al empezar).

- Lee la columna VOZ del guion (una frase por fila).
- Aplica el diccionario de pronunciación de config.json (voz.pronunciacion, la suma de la cuenta y de cada personaje):
  el guion y los subtítulos dicen un nombre extranjero, y a la voz se le pasa cómo suena para que no lo lea en castellano.
- Genera cada frase con la referencia (voz.referencia + voz.texto_referencia), a voz.velocidad.
- Comprueba cada frase transcribiéndola (whisper de HyperFrames) contra lo que tenía que decir; si se parece
  menos de voz.parecido_minimo, la repite con otra semilla (hasta voz.intentos) y se queda la mejor.
- Cada oración de la frase se genera aparte y se juntan con voz.pausa_oraciones (0,12 s), sin el silencio que trae cada una:
  así hay pausa entre «diciéndolo.» y «Sígueme.» (método realista del 1-nov, ver genera()).
- Las junta en voz/voz.wav con voz.pausa segundos entre frases (y voz.inicio de silencio al principio).
OJO: el modelo F5-Spanish lleva licencia CC-BY-NC (no comercial). Para publicar en una cuenta que factura, chatterbox o kokoro.
"""
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

import numpy as np
import soundfile as sf

# npx es npx.cmd en Windows: subprocess no lo encuentra sin la ruta entera
NPX = shutil.which('npx') or 'npx'
# el Python de un entorno ~/venvs/<nombre> (en Windows, Scripts\python.exe)
VENV_PY = '~/venvs/{}/Scripts/python.exe' if sys.platform == 'win32' else '~/venvs/{}/bin/python'


def dispositivo():
    """'mps' (Mac con Apple Silicon), 'cuda' (NVIDIA) o 'cpu' (avisando: va muy lento)."""
    import torch
    if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available():
        return 'mps'
    if torch.cuda.is_available():
        return 'cuda'
    print('AVISO: sin GPU (ni MPS ni CUDA): la voz va en CPU y será muy lenta', flush=True)
    return 'cpu'


H = os.path.expanduser('~/.cache/huggingface/hub/models--jpgallegoar--F5-Spanish/snapshots/4765c14ffd01075479c2fde8615831acc0adca9a')


def _marcas():
    """Marcas de quién habla (las escribe motor/proyecto.py en config.json): {"X": "X", "B": "B", "<ID>": "B"…}."""
    try:
        c = json.load(open(os.path.join(os.getcwd(), 'config.json'), encoding='utf-8'))
    except (OSError, ValueError):
        c = {}
    return {k.upper(): v for k, v in (c.get('marcas') or {'X': 'X', 'B': 'B'}).items()}, c.get('hueco_por_defecto', 'B')


def frases(guion):
    marcas, defecto = _marcas()
    out = []
    for linea in open(guion, encoding='utf-8'):
        if not linea.startswith('|') or re.match(r'\|\s*-', linea) or re.match(r'\|\s*VOZ\s*\|', linea):
            continue
        celdas = [c.strip() for c in linea.strip().strip('|').split('|')]
        if celdas and celdas[0]:
            m = re.match(r'^([^\s:|]{1,24})\s*:\s*(.*)$', celdas[0], re.S)   # «X: frase», «B: frase» o el id; sin marca, el hueco por defecto
            k = ''.join(c for c in unicodedata.normalize('NFD', m.group(1)) if unicodedata.category(c) != 'Mn').upper() if m else None
            out.append((marcas[k], m.group(2).strip()) if m and k in marcas else (defecto, celdas[0]))
    return out


def filas_hook(guion):
    """Cuántas frases de voz tiene la sección «## HOOK» del guion (18-nov-2026: el hook va un pelín más lento)."""
    n, dentro = 0, False
    for linea in open(guion, encoding='utf-8'):
        if linea.startswith('## '):
            dentro = linea.strip().upper().startswith('## HOOK')
        elif dentro and linea.startswith('|') and not re.match(r'\|\s*-', linea) and not re.match(r'\|\s*VOZ\s*\|', linea):
            if linea.strip().strip('|').split('|')[0].strip():
                n += 1
    return n


def slot(cfg, quien):
    """La config de voz del personaje de ese hueco: B en la raíz de «voz», X en voz.x."""
    return cfg.get('x', {}) if quien == 'X' else cfg


def voz_say(texto, destino, c):
    """La voz del sistema, para pruebas sin GPU (motor «say»): `say` en Mac, System.Speech (PowerShell) en Windows y
    espeak-ng en Linux. c.voz = nombre de la voz (Mónica en Mac; en Windows, la del idioma si no se pone),
    c.velocidad = 1 normal."""
    vel = c.get('velocidad', 1.0)
    if sys.platform == 'darwin':
        bruto = destino + '.aiff'
        subprocess.run(['say', '-v', c.get('voz', 'Mónica'), '-r', str(int(175 * vel)), '-o', bruto, texto], check=True)
    else:
        bruto = destino + '.bruto.wav'
        txt = destino + '.txt'
        with open(txt, 'w', encoding='utf-8') as f:
            f.write(texto)
        if sys.platform == 'win32':
            q = lambda s: "'" + str(s).replace("'", "''") + "'"
            voz = c.get('voz') if c.get('voz') not in (None, 'Mónica', 'Monica') else None
            idioma = c.get('idioma_sistema', 'es-ES')
            ps = ('Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
                  + (f'$s.SelectVoice({q(voz)}); ' if voz else
                     f'$v = $s.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -eq {q(idioma)} }} | '
                     'Select-Object -First 1; if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; ')
                  + f'$s.Rate = {max(-10, min(10, round((vel - 1) * 10)))}; $s.SetOutputToWaveFile({q(bruto)}); '
                  f'$s.Speak([IO.File]::ReadAllText({q(txt)}, [Text.Encoding]::UTF8)); $s.Dispose()')
            subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], check=True)
        else:
            subprocess.run(['espeak-ng', '-v', 'es', '-s', str(int(160 * vel)), '-f', txt, '-w', bruto], check=True)
        os.remove(txt)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', bruto, '-ar', '24000', '-ac', '1', destino], check=True)
    os.remove(bruto)


def voz_kokoro(texto, destino, vx):
    """Kokoro (voz de catálogo, no clonada) con su tono y rasp por ffmpeg. vx = config del personaje (voz, velocidad, tono)."""
    bruto = destino + '.bruto.wav'
    env = dict(os.environ, HYPERFRAMES_PYTHON=os.path.expanduser(vx.get('python', VENV_PY.format('kokoro'))))
    subprocess.run([NPX, '-y', 'hyperframes', 'tts', texto, '-v', vx.get('voz', 'em_alex'), '-l', vx.get('idioma', 'es'), '-s', str(vx.get('velocidad', 1.12)), '-o', bruto],
                   check=True, capture_output=True, env=env)
    k = vx.get('tono', 0.86)
    filtro = (f'asetrate=24000*{k},aresample=24000,atempo={1 / k:.4f},equalizer=f=180:t=h:w=200:g=3,equalizer=f=3500:t=q:w=1:g=3,'
              f'acrusher=bits=10:mix=0.25:mode=log:aa=1,acompressor=threshold=-18dB:ratio=3,silenceremove=start_periods=1:start_threshold=-45dB')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', bruto, '-af', filtro, '-ar', '24000', '-ac', '1', destino], check=True)
    os.remove(bruto)


def pronuncia(texto, dic):
    for k in sorted(dic, key=len, reverse=True):
        texto = re.sub(r'(?<!\w)' + re.escape(k) + r'(?!\w)', dic[k], texto)
    return texto


def palabras(s):
    s = ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn')
    return re.findall(r'[a-z0-9ñ]+', s)


def parecido(a, b):
    return difflib.SequenceMatcher(None, palabras(a), palabras(b)).ratio()


def transcribe(wav, tmp, con_tiempos=False):
    subprocess.run([NPX, '-y', 'hyperframes', 'transcribe', wav, '-l', 'es', '-m', 'small', '--json', '-d', tmp], check=True, capture_output=True)
    ws = json.load(open(os.path.join(tmp, 'transcript.json')))
    texto = ' '.join(w['text'] for w in ws)
    return (texto, ws) if con_tiempos else texto


NUMERO_FINAL = (r'\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|'
                r'veint[a-z]*|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]*cientos|[a-z]*cientas|mil|'
                r'millon|millones|billon|billones')


def corta_cola(wav, ws, esperado, umbral_db=-42, hueco=0.08, ventana=0.7):
    """Chatterbox no se para al acabar la frase: sigue generando golpes y ruidos (como si tocaran el micro) hasta un segundo.
    Desde el final de la última palabra que tocaba decir (según la transcripción, que lo marca algo pronto) se busca dónde
    se apaga de verdad la voz (umbral_db durante «hueco» s) y se corta ahí con un fundido: ni se corta la última sílaba
    (sonaba «medio cortado», 1-nov) ni entra el golpe de después."""
    a, sr = sf.read(wav)
    if a.ndim > 1: a = a.mean(axis=1)
    fin = None
    esp = palabras(esperado)
    # 009 (3-nov-2026): solo palabras de más de dos letras; si no, la «y» de «noventa y seis» casaba con una «y» anterior
    # («Europa y Japón») cuando el transcriptor oye «1996», y la frase se cortaba ahí
    ultimas = set(w for w in esp[-2:] if len(w) > 2)
    for w in ws:
        if set(palabras(w['text'])) & ultimas: fin = w.get('end')
    # una última palabra mal oída («pimpollo» → «pinballo») no casa: entonces vale el final de la palabra N de la transcripción
    # (N = las que tenía que decir), para no cortar el final de la frase
    if ws:
        n_fin = ws[min(len(ws), len(esp)) - 1].get('end')
        if n_fin and (fin is None or 0 < n_fin - fin < 1.2): fin = n_fin
    # 008 (3-nov-2026): si la frase acaba en cifra («hoteles, doscientos ochenta y uno»), la transcripción la escribe en
    # número («281.») y la «y» de antes («restaurantes y») casaba con las últimas: se cortaba en la pausa de la coma y la
    # cifra se perdía. Una cifra transcrita después de ese punto también es de la frase.
    # QA 3-nov noche: solo si la frase acaba en número, y solo la primera cifra (con las que vayan pegadas, «2.» «837»); si
    # no, un golpe de la cola que el transcriptor oye como «1» alargaba el corte hasta el golpe.
    if fin and esp and re.fullmatch(NUMERO_FINAL, esp[-1]):
        cifra = None
        for w in ws:
            if (w.get('end') or 0) <= fin: continue
            if re.search(r'\d', w.get('text', '')):
                if cifra is None or (w.get('start') or 0) - cifra < 0.3: cifra = w['end']
                else: break
            elif cifra is not None: break
        if cifra: fin = cifra
    if not fin: return
    fr = int(sr * 0.01)
    env = np.array([np.sqrt(np.mean(a[k:k + fr] ** 2)) + 1e-9 for k in range(0, len(a) - fr, fr)])
    db = 20 * np.log10(env)
    n_hueco = max(1, int(hueco / 0.01))
    k0, k1 = int(fin / 0.01), min(len(db), int((fin + ventana) / 0.01))
    corte = None
    for k in range(k0, k1):
        if np.all(db[k:k + n_hueco] < umbral_db):
            corte = (k + 2) * fr; break
    if corte is None:   # el ruido va pegado a la voz, sin silencio: se corta en el valle de energía justo después de la palabra
        lo, hi = max(0, int((fin - 0.03) / 0.01)), min(len(db) - 5, int((fin + 0.4) / 0.01))
        suav = np.convolve(db, np.ones(5) / 5, mode='same')
        corte = (lo + int(np.argmin(suav[lo:hi]))) * fr if hi > lo else int((fin + 0.2) * sr)
    a = a[:min(len(a), corte)].copy()
    f = min(len(a), int(0.04 * sr))
    if f: a[-f:] *= np.linspace(1, 0, f)
    a = recorta(a, sr, margen=0.06)
    a, _ = cola_suelta(a, sr)
    sf.write(wav, a, sr, subtype='PCM_16')


def cola_suelta(a, sr, hueco=0.2, resto=0.3, rel_db=-40):
    """CORTE DE PALABRA (decisión 4-nov-2026): Chatterbox, al acabar la
    frase, calla medio segundo y arranca otra sílaba que no toca («quién», «qué», «té»). El transcriptor pega la última palabra
    a esa sílaba, así que corta_cola cortaba en mitad de ella. Si tras un silencio de `hueco` s queda menos de `resto` s de
    sonido hasta el final, eso es la sílaba suelta: se corta al principio del silencio, con fundido. Devuelve (audio, cortado)."""
    fr = int(sr * 0.01)
    if len(a) < 10 * fr: return a, False
    db = np.array([20 * np.log10(np.sqrt(np.mean(a[k:k + fr] ** 2)) + 1e-9) for k in range(0, len(a) - fr + 1, fr)])
    voz = db > db.max() + rel_db
    v = np.where(voz)[0]
    if not len(v): return a, False
    ult = v[-1]
    k = ult
    while k >= 0 and voz[k]: k -= 1          # principio del último trozo con sonido
    ini_resto = k + 1
    j = k
    while j >= 0 and not voz[j]: j -= 1      # silencio de antes
    if j < 0: return a, False
    if (k - j) * 0.01 < hueco or (ult - ini_resto + 1) * 0.01 >= resto: return a, False
    corte = min(len(a), (j + 1) * fr + int(0.06 * sr))
    b = a[:corte].copy()
    f = min(len(b), int(0.05 * sr))
    if f: b[-f:] *= np.linspace(1, 0, f)
    return b, True


def huecos_largos(a, sr, maximo=0.35, deja=0.2, rel_db=-40):
    """Silencios de dentro de la frase más largos que `maximo` se dejan en `deja` (decisión 4-nov). Las pausas buenas de las comas (0,15) y los puntos (0,22) no se tocan."""
    fr = int(sr * 0.01)
    if len(a) < 10 * fr: return a
    db = np.array([20 * np.log10(np.sqrt(np.mean(a[k:k + fr] ** 2)) + 1e-9) for k in range(0, len(a) - fr + 1, fr)])
    voz = db > db.max() + rel_db
    out, k, n, cola = [], 0, len(voz), int(sr * 0.012)
    while k < n:
        j = k
        while j < n and voz[j] == voz[k]: j += 1
        seg = a[k * fr:(len(a) if j >= n else j * fr)]
        if not voz[k] and 0 < k and j < n and (j - k) * 0.01 > maximo:
            m = int(sr * deja) // 2
            seg = np.concatenate([seg[:m], seg[-m:]]).copy()
            if len(seg) > 2 * cola:
                f = np.linspace(1, 0, cola); seg[m - cola:m] *= f; seg[m:m + cola] *= f[::-1]
        out.append(seg); k = j
    return np.concatenate(out)


def oraciones(texto):
    return [x.strip() for x in re.split(r'(?<=[.!?…])\s+', texto) if x.strip()]


def tramos(o, minimo=3):
    """Parte una oración en sus trozos entre comas (o dos puntos, punto y coma). Un trozo de menos de `minimo` palabras se
    junta con el siguiente (o con el anterior si es el último): F5 se come las palabras de los trozos muy cortos."""
    ts = [x.strip() for x in re.split(r'(?<=[,;:])\s+', o) if x.strip()]
    out = []
    for t in ts:
        if out and len(out[-1].split()) < minimo: out[-1] += ' ' + t
        else: out.append(t)
    if len(out) > 1 and len(out[-1].split()) < minimo:
        ultimo = out.pop(); out[-1] += ' ' + ultimo
    return out


def recorta(a, sr, umbral_db=-40, margen=0.03):
    """Quita el silencio que trae cada oración al principio y al final (deja 30 ms)."""
    v = np.where(np.abs(a) > 10 ** (umbral_db / 20))[0]
    return a[max(0, v[0] - int(sr * margen)): v[-1] + int(sr * margen)] if len(v) else a


_largos = {}
def largo_ref(ref, ref_txt):
    """Lo que dura la referencia después de que F5 la recorte (silencios y máximo de ~12 s): es lo que cuenta en fix_duration."""
    if ref not in _largos:
        from f5_tts.infer.utils_infer import preprocess_ref_audio_text
        r, _ = preprocess_ref_audio_text(ref, ref_txt, show_info=lambda *x: None)
        _largos[ref] = sf.info(r).duration
    return _largos[ref]


def genera(tts, ref, ref_txt, texto, speed, seed, destino, cfg):
    """MÉTODO DE VOZ REALISTA (1-nov-2026, aprobado con la prueba v3): F5 no sabe hacer pausas entre oraciones
    (las junta: «diciéndolosígueme»), así que cada oración se genera por separado, se le recorta su silencio y se juntan con
    voz.pausa_oraciones segundos (0,12) entre medias. Velocidad la de config (1,18): más lenta suena a lectura."""
    trozos, sr = [], 24000
    seg_min, seg_fix = cfg.get('seg_por_letra_min', 0.055), cfg.get('seg_por_letra', 0.068)
    # 3-nov-2026: F5 no para en las comas (las palabras van pegadas, sin silencio que cortar), así que con voz.trocea_comas
    # cada trozo entre comas se genera aparte y se une con voz.pausa_coma; entre oraciones, voz.pausa_punto. Las frases de
    # voz.sin_pausas (frases que van del tirón): sus oraciones se unen con 0,06 s.
    sin = any(x.lower() in texto.lower() for x in cfg.get('sin_pausas', []))
    trocea = cfg.get('trocea_comas') and not sin
    partes = []
    for o in oraciones(texto):
        ts = tramos(o) if trocea else [o]
        for t_i, t in enumerate(ts):
            fin_o = t_i == len(ts) - 1
            partes.append((t, cfg.get('pausa_punto', 0.22) if (trocea and fin_o) else cfg.get('pausa_coma', 0.15) if trocea else 0.06 if sin else cfg.get('pausa_oraciones', 0.12)))
    for j, (o, pausa_o) in enumerate(partes):
        d = destino[:-4] + f'-o{j}.wav'
        tts.infer(ref_file=ref, ref_text=ref_txt, gen_text=o, file_wave=d, speed=speed, remove_silence=True, seed=seed)
        a, sr = sf.read(d)
        if a.ndim > 1: a = a.mean(axis=1)
        a = recorta(a, sr)
        n = len(o.encode('utf-8'))
        if len(a) / sr < seg_min * n:
            # RED DE SEGURIDAD: si una referencia rápida (X) deja la oración corta, F5 se come palabras («¡La!» por «La inflación»).
            # Se repite con la duración fijada: la de la referencia ya procesada por F5 + seg_por_letra por cada letra.
            ref_len = largo_ref(ref, ref_txt)
            tts.infer(ref_file=ref, ref_text=ref_txt, gen_text=o, file_wave=d, speed=speed, remove_silence=True, seed=seed, fix_duration=ref_len + seg_fix * n)
            a, sr = sf.read(d)
            if a.ndim > 1: a = a.mean(axis=1)
            a = recorta(a, sr)
        trozos += [a, np.zeros(int(sr * pausa_o))]
    sf.write(destino, np.concatenate(trozos[:-1]), sr, subtype='PCM_16')


def lufs(wav):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', wav, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.findall(r'^\s+I:\s+(-?[\d.]+) LUFS', r, re.M)
    return float(m[-1]) if m else None


def nivela(audio, sr, quien, cfg, tmp, n, texto='', hook=False):
    """Cada frase al mismo volumen (voz.nivel_lufs) y, la de X, más grave (voz.x.tono < 1 baja el tono sin cambiar la duración).
    Se aplica al juntar: voz/lineas/ guarda la frase tal cual sale de F5, así se puede reajustar sin volver a generar."""
    ent, sal = os.path.join(tmp, f'niv-{n}-a.wav'), os.path.join(tmp, f'niv-{n}-b.wav')
    sf.write(ent, audio, sr, subtype='PCM_16')
    c = slot(cfg, quien)
    es_f5 = c.get('motor', 'chatterbox') == 'f5'
    k = c.get('tono', 1)
    filtro_x = c.get('filtro')
    # Velocidad de cada personaje al juntar (3-nov): voz.tempo para el hueco B y voz.x.tempo para el X;
    # atempo no cambia el tono y voz/lineas/ se queda sin tocar.
    tempo = c.get('tempo', 1)
    # 18-nov-2026: en el hook X va demasiado rápido y se desconecta. voz.hook_lento {"X": 0.9} frena esas frases al
    # juntar; del hook en adelante, velocidad normal
    if hook:
        tempo *= cfg.get('hook_lento', {'X': 0.9}).get(quien, 1)
    if tempo != 1:
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', ent, '-af', f'atempo={tempo}', ent + '.v.wav'], check=True)
        shutil.move(ent + '.v.wav', ent)
    if filtro_x:   # p. ej. highpass: F5 mete un zumbido de graves en la voz de X (1-nov)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', ent, '-af', filtro_x, ent + '.f.wav'], check=True)
        shutil.move(ent + '.f.wav', ent)
    if k != 1:
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', ent, '-af', f'asetrate={sr}*{k},aresample={sr},atempo={1 / k:.4f}', ent + '.t.wav'], check=True)
        shutil.move(ent + '.t.wav', ent)
    # 4-nov-2026: al juntar se limpia también lo ya generado, sin GPU: la sílaba suelta del final (corte de palabra) y los
    # silencios de más de 0,35 s dentro de una frase de F5
    b, _ = sf.read(ent)
    b, cortado = cola_suelta(b, sr)
    if cortado: print(f'   frase {n + 1}: fuera la sílaba suelta del final', flush=True)
    if es_f5: b = huecos_largos(b, sr)
    sf.write(ent, b, sr, subtype='PCM_16')
    meta, med = cfg.get('nivel_lufs'), lufs(ent)
    # 8-nov-2026 : cada personaje puede ir por encima del nivel común
    # con su voz.realce_db (el de B en la raíz, el de X en voz.x). Va aquí, antes de apretar, para que los cortes se midan
    # sobre la voz ya subida; el volumen final del vídeo lo pone python kit/exportar.py (-9 LUFS).
    if meta is not None:
        meta += float(c.get('realce_db', 0) or 0)
    filtro = f'volume={meta - med:.2f}dB,alimiter=limit=0.95:level=0' if meta is not None and med is not None and med > -70 else 'anull'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', ent, '-af', filtro, '-ar', str(sr), '-ac', '1', sal], check=True)
    a, _ = sf.read(sal)
    if cfg.get('aprieta'):                    # 3-nov: los silencios se quitan aquí, frase a frase (ya no hace falta quita_silencios.py)
        sil = cfg.get('silencios', {})
        if sil:
            # 4-nov-2026 : se aprietan los huecos de LOS DOS al juntar, también
            # las pausas de coma y punto que F5 trae de genera(). voz.silencios = {"minimo": hueco a partir del que se
            # recorta, "deja": lo que queda, "borde": inicio y final}. Es de la cuenta (cuenta.yaml → voz.silencios).
            a = aprieta(a, sr, minimo=sil.get('minimo', 0.06), deja=sil.get('deja', 0.04), borde=sil.get('borde', 0.01))
        elif not es_f5 or not cfg.get('trocea_comas'):
            a = aprieta(a, sr)
            if es_f5: a = pausas_f5(a, sr, texto, cfg, tmp, n)
        # sin voz.silencios y con trocea_comas, F5 conserva las pausas de genera() (el ritmo del 3-nov)
    return a


def aprieta(a, sr, umbral=-40, minimo=0.12, deja=0.06, borde=0.03):
    """Lo de quita_silencios.py, pero frase a frase (3-nov-2026): cada hueco interior de más de `minimo` se deja en `deja`
    y los bordes en `borde`. Así las pausas que se meten después (pausas_f5) no se las come nadie."""
    fr = int(sr * 0.01)
    if len(a) < 2 * fr: return a
    db = np.array([20 * np.log10(np.sqrt(np.mean(a[i:i + fr] ** 2)) + 1e-9) for i in range(0, len(a) - fr + 1, fr)])
    voz, n, k, out, cola = db > umbral, len(db), 0, [], int(sr * 0.012)
    while k < n:
        j = k
        while j < n and voz[j] == voz[k]: j += 1
        ini, fin = k * fr, (len(a) if j >= n else j * fr)
        seg = a[ini:fin]
        if not voz[k]:
            tope = borde if (k == 0 or j >= n) else deja
            if (fin - ini) / sr > (borde if (k == 0 or j >= n) else minimo):
                m = int(sr * tope) // 2
                seg = np.concatenate([seg[:m], seg[-m:]]) if m > 0 else seg[:0]
                if len(seg) > 2 * cola:
                    f = np.linspace(1, 0, cola); seg = seg.copy(); seg[m - cola:m] *= f; seg[m:m + cola] *= f[::-1]
        out.append(seg); k = j
    return np.concatenate(out)


def pausas_f5(a, sr, texto, cfg, tmp, n):
    """F5 lo dice todo de un tirón: no para en las comas (Chatterbox sí; 3-nov: «tiene que tener la entonación muy parecida»). Se transcribe la frase ya hecha con tiempos, se casan sus palabras con las del guion y, tras cada
    palabra del guion que acaba en coma (o dos puntos, punto y coma) o en punto (o ? !), se mete un silencio de
    voz.pausa_coma / voz.pausa_punto segundos en el valle de energía entre esa palabra y la siguiente. No se regenera nada."""
    pc, pp = cfg.get('pausa_coma', 0), cfg.get('pausa_punto', 0)
    if not (pc or pp): return a
    # frases que van del tirón, sin pausas (voz.sin_pausas: «más rápido, más al grano, más directo»)
    if any(s.lower() in texto.lower() for s in cfg.get('sin_pausas', [])): return a
    p = os.path.join(tmp, 'p')
    if not os.path.exists(p):
        subprocess.run([NPX, '-y', 'hyperframes', 'init', p, '--non-interactive', '--example=blank'], check=True, capture_output=True)
    wav = os.path.join(tmp, f'pb-{n}.wav'); sf.write(wav, a, sr, subtype='PCM_16')
    _, ws = transcribe(wav, p, con_tiempos=True)
    toks = texto.split()
    norm = lambda t: ' '.join(palabras(t))
    sm = difflib.SequenceMatcher(None, [norm(t) for t in toks], [norm(w['text']) for w in ws], autojunk=False)
    casa = {}
    for b in sm.get_matching_blocks():
        for d in range(b.size): casa[b.a + d] = b.b + d
    fr = int(sr * 0.005)
    env = np.array([np.sqrt(np.mean(a[i:i + fr] ** 2)) for i in range(0, len(a) - fr, fr)]) if len(a) > fr else np.zeros(1)
    pico = float(np.max(env)) if len(env) else 0
    cortes = []
    for i, t in enumerate(toks[:-1]):
        fin = t.rstrip('»"\')\u201d')
        dur = pp if fin[-1:] in '.?!…' else pc if fin[-1:] in ',;:' else 0
        j = casa.get(i)
        if not dur or j is None or j + 1 >= len(ws): continue
        e, s = ws[j]['end'], ws[j + 1]['start']
        lo, hi = int(max(0, e - 0.04) * sr / fr), int(max(e + 0.04, s + 0.02) * sr / fr)
        hi = min(hi, len(env) - 1)
        if hi <= lo: continue
        k = lo + int(np.argmin(env[lo:hi]))
        # solo en un valle de verdad (25 dB por debajo de lo más fuerte de la frase): si no, se partiría una palabra y la voz
        # sonaría cortada (3-nov: «se le corta la voz muchas veces»)
        if env[k] > pico * 10 ** (-25 / 20): continue
        cortes.append((k * fr + fr // 2, dur))
    if not cortes: return a
    trozos, ant, fad = [], 0, int(sr * 0.012)
    for c, dur in sorted(cortes):
        t = a[ant:c].copy()
        if len(t) > fad: t[-fad:] *= np.linspace(1, 0, fad)
        if ant and len(t) > fad: t[:fad] *= np.linspace(0, 1, fad)
        trozos += [t, np.zeros(int(sr * dur))]; ant = c
    t = a[ant:].copy()
    if ant and len(t) > fad: t[:fad] *= np.linspace(0, 1, fad)
    trozos.append(t)
    print(f'   pausas (F5) en la frase {n + 1}: {len(cortes)}', flush=True)
    return np.concatenate(trozos)


CHATTERBOX_PY = os.path.expanduser(os.environ.get('FABRICA_CHATTERBOX_PY') or VENV_PY.format('chatterbox'))
MOTOR_DIR = os.path.dirname(os.path.abspath(__file__))


def chatterbox_lote(trabajos, tmp):
    """Genera un lote de frases con Chatterbox en castellano (motor/voz_chatterbox.py, en su propio entorno)."""
    if not trabajos: return
    ruta = os.path.join(tmp, f'cb-{abs(hash(trabajos[0]["salida"])) % 10**8}.json')
    json.dump(trabajos, open(ruta, 'w', encoding='utf-8'), ensure_ascii=False)
    subprocess.run([CHATTERBOX_PY, '-I', os.path.join(MOTOR_DIR, 'voz_chatterbox.py'), ruta], check=True,
                   env=dict(os.environ, PYTORCH_ENABLE_MPS_FALLBACK='1'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ajustes(quien, cfg, P):
    """Motor, referencia y parámetros de cada personaje: el del hueco B en la raíz de voz, el del X en voz.x."""
    c = slot(cfg, quien)
    ref = os.path.join(P, c['referencia']) if c.get('referencia') else None
    txt = c.get('texto_referencia') or (open(ref[:-4] + '.txt', encoding='utf-8').read().strip() if ref and os.path.exists(ref[:-4] + '.txt') else '')
    return {'motor': c.get('motor', 'chatterbox'), 'conf': c, 'ref': ref, 'ref_txt': txt, 'velocidad': c.get('velocidad', 1.0), 'semilla': c.get('semilla', 7), 'cb': c.get('chatterbox', {})}


def main():
    guion = sys.argv[1]
    args = sys.argv[2:]
    solo = {int(x) for x in args[args.index('--solo') + 1].split(',')} if '--solo' in args else None
    if '--juntar' in args: solo = set()      # solo vuelve a juntar (y nivelar) las frases que ya hay, sin cargar F5
    intentos = int(args[args.index('--intentos') + 1]) if '--intentos' in args else None
    P = os.getcwd()
    cfg = json.load(open(os.path.join(P, 'config.json')))['voz']
    lista = frases(guion)
    # 4-nov-2026: CACHÉ POR TEXTO. Cada voz/lineas/NN.wav lleva al lado NN.txt («B|frase»). Una frase que ya existe tal cual
    # (aunque haya cambiado de fila: se decidió mover la palabra de COMENTA antes de los piques del final) se reutiliza sin
    # GPU; solo se generan las frases nuevas o cambiadas, y las de --solo. --todo lo regenera todo.
    L = os.path.join(P, 'voz', 'lineas')
    os.makedirs(L, exist_ok=True)
    guardadas = os.path.join(tempfile.mkdtemp(prefix='voz-cache-'), '')
    cache = {}
    for t in sorted(os.listdir(L)):
        if t.endswith('.txt') and os.path.exists(os.path.join(L, t[:-4] + '.wav')):
            shutil.copy(os.path.join(L, t[:-4] + '.wav'), guardadas + t[:-4] + '.wav')
            cache.setdefault(open(os.path.join(L, t), encoding='utf-8').read().strip(), guardadas + t[:-4] + '.wav')
    if '--todo' in args: cache = {}
    def reutilizable(i, q, f):
        if solo is not None and i in solo: return None
        if f'{q}|{f}' in cache: return cache[f'{q}|{f}']
        vieja = os.path.join(L, f'{i:02d}.wav')     # proyectos de antes del 4-nov (sin .txt): como antes, con --solo
        if solo is not None and os.path.exists(vieja) and not os.path.exists(vieja[:-4] + '.txt'): return vieja
        return None
    reuso = {i: reutilizable(i, q, f) for i, (q, f) in enumerate(lista, 1)}
    por_hacer = [(i, q, f) for i, (q, f) in enumerate(lista, 1) if not reuso[i]]
    print(f'frases: {len(lista)} · se reutilizan {len(lista) - len(por_hacer)} · se generan {len(por_hacer)}', flush=True)
    A = {q: ajustes(q, cfg, P) for q in ('B', 'X')}
    if any(A[q]['motor'] == 'say' for _, q, _ in por_hacer) and intentos is None:
        intentos = 1                         # say siempre dice lo mismo: repetir no sirve
    tts = None
    if any(A[q]['motor'] == 'f5' for _, q, _ in por_hacer):
        from f5_tts.api import F5TTS
        tts = F5TTS(model='F5TTS_Base', ckpt_file=H + '/model_1250000.safetensors', vocab_file=H + '/vocab.txt', device=dispositivo())
    tmp = tempfile.mkdtemp(prefix='voz-')
    extra = 100 if solo else 0
    def trabajo(i, q, f, k):
        a = A[q]
        return {'texto': pronuncia(f, cfg.get('pronunciacion', {})), 'ref': a['ref'], 'salida': os.path.join(tmp, f'{i:02d}-{k}.wav'), 'semilla': a['semilla'] + k + extra,
                'exaggeration': a['cb'].get('exaggeration', 0.5), 'cfg_weight': a['cb'].get('cfg_weight', 0.5)}
    # Chatterbox: el primer intento de todas sus frases en un solo lote (una carga del modelo)
    chatterbox_lote([trabajo(i, q, f, 0) for i, q, f in por_hacer if A[q]['motor'] == 'chatterbox'], tmp)
    if por_hacer: subprocess.run([NPX, '-y', 'hyperframes', 'init', os.path.join(tmp, 'p'), '--non-interactive', '--example=blank'], check=True, capture_output=True)
    trozos, sr = [], 24000
    for i, (quien, f) in enumerate(lista, 1):
        dicha = pronuncia(f, cfg.get('pronunciacion', {}))
        hecha = os.path.join(P, 'voz', 'lineas', f'{i:02d}.wav')
        if reuso[i]:
            if os.path.abspath(reuso[i]) != os.path.abspath(hecha): shutil.copy(reuso[i], hecha)
            open(hecha[:-4] + '.txt', 'w', encoding='utf-8').write(f'{quien}|{f}')
            audio, sr = sf.read(hecha); trozos.append((quien, audio)); print(f'{i:02d} (reutilizada) | {f}', flush=True); continue
        mejor = None
        for k in range(intentos or cfg.get('intentos', 3)):
            destino = os.path.join(tmp, f'{i:02d}-{k}.wav')
            a = A[quien]
            if a['motor'] == 'chatterbox':          # castellano (1-nov): la frase entera, Chatterbox hace las pausas
                if not os.path.exists(destino): chatterbox_lote([trabajo(i, quien, f, k)], tmp)
            elif a['motor'] == 'f5':                 # F5: una oración por llamada (método realista)
                if not a['ref']: sys.exit('La voz F5 del hueco %s no tiene referencia (voz/config.json del personaje).' % quien)
                genera(tts, a['ref'], a['ref_txt'], dicha, a['velocidad'], a['semilla'] + k + extra, destino, dict(cfg, **a['conf']) if quien == 'X' else cfg)
            elif a['motor'] == 'say':                # la voz del sistema: pruebas sin GPU
                voz_say(dicha, destino, a['conf'])
            else:                                    # kokoro: voz de catálogo
                voz_kokoro(dicha, destino, a['conf'])
            if a['motor'] == 'chatterbox':
                oido, ws = transcribe(destino, os.path.join(tmp, 'p'), con_tiempos=True)
                corta_cola(destino, ws, dicha)
            else:
                oido = transcribe(destino, os.path.join(tmp, 'p'))
            p = max(parecido(f, oido), parecido(dicha, oido))
            if not mejor or p > mejor[0]:
                mejor = (p, destino, oido)
            if p >= cfg.get('parecido_minimo', 0.85):
                break
        p, destino, oido = mejor
        shutil.copy(destino, hecha)
        open(hecha[:-4] + '.txt', 'w', encoding='utf-8').write(f'{quien}|{f}')
        audio, sr = sf.read(destino)
        trozos.append((quien, audio))
        print(f'{i:02d} {quien} {p:.2f} {"ok" if p >= cfg.get("parecido_minimo", 0.85) else "REVISAR"} | {f} | oído: {oido}', flush=True)
    for t in os.listdir(L):
        m = re.fullmatch(r'(\d+)\.(wav|txt)', t)
        if m and int(m.group(1)) > len(lista): os.remove(os.path.join(L, t))
    ap = cfg.get('aprieta')
    pausa = np.zeros(int(sr * (cfg.get('pausa_frases', 0.06) if ap else cfg.get('pausa', 0.14))))
    todo = [np.zeros(int(sr * (0.05 if ap else cfg.get('inicio', 0.25))))]
    n_hook = filas_hook(guion)
    for j, (quien, a) in enumerate(trozos):
        todo.append(nivela(a, sr, quien, cfg, tmp, j, lista[j][1], hook=j < n_hook))
        if j < len(trozos) - 1:
            # voz.pausa_antes {"fila": s} (opcional): hueco mayor antes de esas filas (007, 3-nov): el whoosh del corte
            # (de bs-0,1 a bs+0,22) se comía la primera sílaba («Comenta» → «…menta»).
            extra_antes = cfg.get('pausa_antes', {}).get(str(j + 2))
            todo.append(np.zeros(int(sr * extra_antes)) if extra_antes else pausa)
    sf.write(os.path.join(P, 'voz', 'voz.wav'), np.concatenate(todo), sr, subtype='PCM_16')
    print('voz/voz.wav:', round(sum(len(x) for x in todo) / sr, 2), 's')


if __name__ == '__main__':
    main()
