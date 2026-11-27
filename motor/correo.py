#!/usr/bin/env python3
"""EL CORREO de la fábrica: avisos en texto plano al dueño de la cuenta (lo programado, lo publicado, los fallos).

Por orden:
  1. CORREO_PUENTE del env (o correo.puente de cuenta.yaml): la ruta a un enviar.py compatible, que se llama así
         <python> <enviar.py> --asunto "<asunto>" --nombre "Fábrica · <marca>" [--a <CORREO_A>]   (cuerpo por stdin)
  2. SMTP con CORREO_SMTP_HOST, CORREO_SMTP_USER y CORREO_SMTP_PASS (CORREO_SMTP_PORT: 465 con SSL por defecto; 587
     con STARTTLS). De «Fábrica · <marca>» <CORREO_SMTP_USER> a CORREO_A (o al propio usuario si no hay CORREO_A).
Texto plano UTF-8, sin HTML. Los valores del env no se imprimen nunca; con --dry-run (o dry=True) solo se imprime el
asunto y el cuerpo.

Hilos (el aviso del día con veto, motor/avisos.py): enviar() devuelve el Message-ID del correo y acepta responde_a
(In-Reply-To y References: la contestación queda en el mismo hilo). El Message-ID lleva el prefijo «cartas-»: así los lectores (leer.py del puente y leer_respuestas() de aquí) saben que lo mandó el sistema y no el dueño de la cuenta.
Adjuntos (la portada): solo por SMTP, el de la cuenta (CORREO_SMTP_*) o el del puente si su _env.py tiene el buzón
(CORREO_USER/PASS sin MOTOR_CORREO_URL). El puente HTTP (/enviar) no admite adjuntos: admite_adjuntos() lo dice
y el aviso pone un enlace a la portada.
leer_respuestas(hilos): lo que el dueño contesta en esos hilos. Por el leer.py que hay junto al enviar.py del puente
(--hilo … --incluir-procesadas: solo lee; mira Enviados e INBOX y solo cuenta lo que manda el propio buzón y no lleva
«cartas-») o, sin puente, por IMAP con CORREO_IMAP_HOST y el usuario y la clave del SMTP (solo lectura, BODY.PEEK).

    python3 -m motor.correo --cuenta ejemplo --asunto "Prueba" --cuerpo texto.txt --dry-run
    echo hola | python3 -m motor.correo --cuenta ejemplo --asunto "Prueba"
"""
import argparse
import email
import imaplib
import importlib.util
import json
import mimetypes
import os
import re
import smtplib
import ssl
import subprocess
import sys
import uuid
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import formataddr, formatdate, parseaddr, parsedate_to_datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402

PY = '/Library/Frameworks/Python.framework/Versions/3.11/bin/python3'
if not os.path.exists(PY):
    PY = sys.executable


def remitente(c=None):
    c = c or _cuenta.actual()
    return f'Fábrica · {c.marca}'


def puente(c=None):
    """La ruta del enviar.py compatible (env CORREO_PUENTE o correo.puente del yaml), si existe."""
    c = c or _cuenta.actual()
    p = c.env.get('CORREO_PUENTE') or (str(c.correo_puente_yaml) if c.correo_puente_yaml else None)
    return Path(os.path.expanduser(p)) if p and Path(os.path.expanduser(p)).is_file() else None


def como_se_manda(c=None):
    """'puente', 'smtp' o None (para el preflight; no dice valores)."""
    c = c or _cuenta.actual()
    if puente(c):
        return 'puente'
    if all(c.env.get(k) for k in ('CORREO_SMTP_HOST', 'CORREO_SMTP_USER', 'CORREO_SMTP_PASS')):
        return 'smtp'
    return None


def _env_del_puente(c):
    """Las credenciales del _env.py que hay junto al enviar.py del puente , si existe; None si no.
    Nunca se imprimen."""
    p = puente(c)
    if not p or not (p.parent / '_env.py').exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location('_env_puente', p.parent / '_env.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.cargar()
    except (SystemExit, Exception):  # noqa: BLE001 · sin credenciales legibles, el puente sigue valiendo para texto
        return None


def _smtp(c):
    """{host, puerto, usuario, clave} del SMTP por el que se pueden mandar adjuntos, o None."""
    env = c.env
    if all(env.get(k) for k in ('CORREO_SMTP_HOST', 'CORREO_SMTP_USER', 'CORREO_SMTP_PASS')):
        return {'host': env['CORREO_SMTP_HOST'], 'puerto': int(env.get('CORREO_SMTP_PORT') or 465),
                'usuario': env['CORREO_SMTP_USER'], 'clave': env['CORREO_SMTP_PASS']}
    e = _env_del_puente(c) if como_se_manda(c) == 'puente' else None
    if e and not (e.get('MOTOR_CORREO_URL') and e.get('MOTOR_CORREO_TOKEN')) and e.get('CORREO_USER') and e.get('CORREO_PASS'):
        return {'host': e.get('CORREO_SMTP_HOST') or 'smtp.hostinger.com', 'puerto': int(e.get('CORREO_SMTP_PORT') or 465),
                'usuario': e['CORREO_USER'], 'clave': e['CORREO_PASS']}
    return None


def admite_adjuntos(c=None):
    """¿Puede ir la portada adjunta? Solo por SMTP (el puente HTTP no admite adjuntos)."""
    return _smtp(c or _cuenta.actual()) is not None


def nuevo_message_id(c, usuario=None):
    """«cartas-» delante: los lectores descartan por él lo que manda el sistema."""
    dominio = (usuario or '').rpartition('@')[2] or 'fabrica.local'
    return f'<cartas-fabrica-{c.nombre}-{uuid.uuid4().hex}@{dominio}>'


def _smtp_mandar(c, s, asunto, cuerpo, responde_a=None, adjuntos=()):
    msg = EmailMessage()
    msg['From'] = formataddr((remitente(c), s['usuario']))
    msg['To'] = c.env.get('CORREO_A') or s['usuario']
    msg['Subject'] = asunto
    msg['Date'] = formatdate(localtime=True)
    mid = nuevo_message_id(c, s['usuario'])
    msg['Message-ID'] = mid
    if responde_a:
        ref = responde_a if responde_a.startswith('<') else f'<{responde_a}>'
        msg['In-Reply-To'] = ref
        msg['References'] = ref
    msg.set_content(cuerpo, charset='utf-8')
    for a in adjuntos or ():
        a = Path(a)
        tipo = (mimetypes.guess_type(a.name)[0] or 'application/octet-stream').split('/', 1)
        msg.add_attachment(a.read_bytes(), maintype=tipo[0], subtype=tipo[1], filename=a.name)
    try:
        if s['puerto'] == 465:
            with smtplib.SMTP_SSL(s['host'], s['puerto'], context=ssl.create_default_context(), timeout=60) as x:
                x.login(s['usuario'], s['clave']); x.send_message(msg)
        else:
            with smtplib.SMTP(s['host'], s['puerto'], timeout=60) as x:
                x.starttls(context=ssl.create_default_context())
                x.login(s['usuario'], s['clave']); x.send_message(msg)
    except (smtplib.SMTPException, OSError) as x:
        raise RuntimeError(f'no pude mandar el correo por SMTP: {type(x).__name__}')
    return mid


def enviar(asunto, cuerpo, dry=False, c=None, responde_a=None, adjuntos=None):
    """Manda el correo y devuelve su Message-ID (None si el puente no lo dice). Con dry, lo imprime y no manda nada.
    responde_a: el Message-ID al que contesta (mismo hilo). adjuntos: rutas de ficheros (solo por SMTP; si el canal no
    los admite, se manda sin ellos: quien llama lo mira antes con admite_adjuntos()). RuntimeError si no se puede."""
    c = c or _cuenta.actual()
    adjuntos = [a for a in (adjuntos or []) if a and Path(a).is_file()]
    if dry:
        extra = (f' · En respuesta a: {responde_a}' if responde_a else '') + \
                (f' · Adjuntos: {", ".join(Path(a).name for a in adjuntos)}' if adjuntos else '')
        print(f'[correo sin mandar] De: {remitente(c)} · Asunto: {asunto}{extra}\n\n{cuerpo}', flush=True)
        return None
    if not cuerpo.strip():
        raise RuntimeError('correo: cuerpo vacío')
    s = _smtp(c) if adjuntos else None
    if s:
        return _smtp_mandar(c, s, asunto, cuerpo, responde_a, adjuntos)
    modo = como_se_manda(c)
    if modo == 'puente':
        cmd = [PY, str(puente(c)), '--asunto', asunto, '--nombre', remitente(c)]
        if c.env.get('CORREO_A'):
            cmd += ['--a', c.env['CORREO_A']]
        if responde_a:
            cmd += ['--responde-a', responde_a]
        p = subprocess.run(cmd, input=cuerpo, capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            raise RuntimeError(f'no pude mandar el correo por el puente: {p.stderr.strip()[-300:]}')
        try:
            return json.loads(p.stdout.strip().splitlines()[-1]).get('message_id')
        except (json.JSONDecodeError, IndexError, AttributeError):
            return None
    if modo == 'smtp':
        return _smtp_mandar(c, _smtp(c), asunto, cuerpo, responde_a)
    raise RuntimeError(f'la cuenta {c.nombre} no tiene cómo mandar correos: CORREO_PUENTE o CORREO_SMTP_HOST/USER/PASS '
                       'en su env')


# ── Leer las respuestas del dueño (solo lectura) ─────────────────────────────────────────────────────────

CORTES = [re.compile(x, re.I if i >= 3 else 0) for i, x in enumerate([
    r'^\s*>', r'^\s*El .{5,80} escribi[oó]:\s*$', r'^\s*On .{5,80} wrote:\s*$',
    r'^\s*-{3,}\s*(Original|Mensaje original|Forwarded).*$', r'^\s*Enviado desde mi (iPhone|iPad|Mac)',
    r'^\s*Sent from my (iPhone|iPad|Mac)'])]


def limpiar(texto):
    """El texto de la respuesta sin la cita ni la firma del móvil ."""
    salida = []
    for linea in (texto or '').replace('\r\n', '\n').split('\n'):
        if any(x.match(linea) for x in CORTES):
            break
        salida.append(linea.rstrip())
    return '\n'.join(salida).strip()


def _cuerpo_texto(msg):
    for parte in (msg.walk() if msg.is_multipart() else [msg]):
        if parte.get_content_type() == 'text/plain' and 'attachment' not in parte.get('Content-Disposition', ''):
            return parte.get_payload(decode=True).decode(parte.get_content_charset() or 'utf-8', 'replace')
    for parte in (msg.walk() if msg.is_multipart() else [msg]):
        if parte.get_content_type() == 'text/html':
            html = parte.get_payload(decode=True).decode(parte.get_content_charset() or 'utf-8', 'replace')
            return re.sub(r'<[^>]+>', '', re.sub(r'<(br|/p|/div)[^>]*>', '\n', html, flags=re.I))
    return ''


def _leer_imap(c, hilos, dias):
    env = c.env
    usuario, clave, host = env.get('CORREO_SMTP_USER'), env.get('CORREO_SMTP_PASS'), env.get('CORREO_IMAP_HOST')
    if not (usuario and clave and host):
        raise RuntimeError('sin puente con leer.py ni CORREO_IMAP_HOST + CORREO_SMTP_USER/PASS: no puedo leer respuestas')
    propio = usuario.lower()
    m = imaplib.IMAP4_SSL(host, int(env.get('CORREO_IMAP_PORT') or 993))
    m.login(usuario, clave)
    enviados = 'INBOX.Sent'
    _, cajas = m.list()
    for x in cajas or []:
        linea = x.decode()
        if '\\Sent' in linea:
            enviados = linea.split(' "." ')[-1].strip().strip('"')
    desde = (datetime.now() - timedelta(days=dias)).strftime('%d-%b-%Y')
    vistos = {}
    for caja in (enviados, 'INBOX'):
        m.select(caja, readonly=True)
        _, data = m.search(None, f'(FROM "{propio}" SINCE {desde})')
        for uid in (data[0].split() if data and data[0] else []):
            _, raw = m.fetch(uid, '(FLAGS BODY.PEEK[])')
            if b'\\Draft' in raw[0][0]:
                continue
            msg = email.message_from_bytes(raw[0][1])
            mid = (msg.get('Message-ID') or '').strip()
            if not mid or 'cartas-' in mid or mid in vistos or parseaddr(msg.get('From', ''))[1].lower() != propio:
                continue
            refs = ' '.join([msg.get('In-Reply-To', ''), msg.get('References', '')])
            hilo = next((h for h in hilos if h in refs), None)
            if not hilo:
                continue
            try:
                fecha = parsedate_to_datetime(msg.get('Date')).isoformat()
            except Exception:  # noqa: BLE001
                fecha = msg.get('Date')
            vistos[mid] = {'message_id': mid, 'hilo': hilo, 'fecha': fecha,
                           'asunto': str(make_header(decode_header(msg.get('Subject', '')))),
                           'texto': limpiar(_cuerpo_texto(msg)), 'carpeta': caja}
    m.logout()
    return sorted(vistos.values(), key=lambda r: r['fecha'] or '')


def comando_leer(c, hilos, dias=7):
    """La orden del leer.py del puente para estos hilos, o None si no hay puente con leer.py."""
    p = puente(c)
    if not p or not (p.parent / 'leer.py').exists():
        return None
    cmd = [PY, str(p.parent / 'leer.py'), '--dias', str(int(dias)), '--incluir-procesadas']
    for h in hilos:
        cmd += ['--hilo', h]
    return cmd


def leer_respuestas(hilos, dias=7, c=None):
    """Las respuestas del dueño a esos hilos (Message-ID del sistema): [{message_id, hilo, fecha, asunto, texto}], por
    fecha. Solo lee. Solo cuenta lo que manda el propio buzón (desde donde contesta el dueño), responde a uno de esos
    hilos (In-Reply-To o References) y no lleva «cartas-» (eso lo manda el sistema)."""
    c = c or _cuenta.actual()
    hilos = [h if h.startswith('<') else f'<{h}>' for h in hilos if h]
    if not hilos:
        return []
    cmd = comando_leer(c, hilos, dias)
    if cmd:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if p.returncode != 0:
            raise RuntimeError(f'leer.py del puente: {p.stderr.strip()[-300:]}')
        return [r for r in json.loads(p.stdout or '[]') if r.get('hilo') in hilos]
    return _leer_imap(c, hilos, dias)


def main():
    ap = argparse.ArgumentParser(description='Manda un correo de la fábrica (texto plano)')
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--asunto', required=True)
    ap.add_argument('--cuerpo', help='fichero de texto; sin él, stdin')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    cuerpo = Path(a.cuerpo).read_text(encoding='utf-8') if a.cuerpo else sys.stdin.read()
    try:
        enviar(a.asunto, cuerpo, dry=a.dry_run, c=c)
    except RuntimeError as x:
        sys.exit(str(x))


if __name__ == '__main__':
    main()
