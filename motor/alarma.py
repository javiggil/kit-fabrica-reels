#!/usr/bin/env python3
"""LA ALARMA DE HUECOS (común a todas las cuentas; nace el 12-nov-2026).

Qué pasó: la tanda del miércoles 11-nov encontró 0 vídeos listos para la semana del 12 al 18 y lo único que hizo fue
apuntarlo al pie del correo resumen, bajo «AVISOS», en un correo que acababa con «es solo para que lo sepas». Nadie se
enteró a tiempo; del 13 al 18 se habrían quedado seis días sin Reel. Por eso lo grave va en su propio correo.

Lo que hace:
- huecos(dias): las franjas de publicación de los próximos `dias` días (desde ahora) que NO tienen post en Zernio.
  Mira Zernio de verdad (también lo programado a mano), no solo los manifiestos.
- avisar(asunto, cuerpo): lo grave sale por el correo de la cuenta (motor/correo.py) con «⚠️» delante. Solo correo
  (decisión 12-nov).
- vigia(): lo lanza cada día el aviso de las 10:00 (--aviso-dia). Si en los próximos DIAS_VIGIA días hay alguna franja
  sin vídeo, manda la alarma, una vez al día (alarma.json en la carpeta de datos), con el asunto empezando por «⚠️».
  También a mano: python3 -m motor.rutina --cuenta ejemplo --vigia [--dry-run]"""
from datetime import datetime, timedelta

DIAS_VIGIA = 3          # la alarma diaria mira los 3 días siguientes: tiempo de sobra para rehacer un vídeo
DIAS_TANDA = 7          # el correo de la tanda mira la semana entera

R = None                # motor/rutina.py, ya configurada (lo pone quien llama: con python3 -m, rutina es __main__)


def avisar(asunto, cuerpo, dry=False, sin_correo=False):
    """Por correo (motor/correo.py), con el asunto empezando por ⚠️. Solo correo: decisión 12-nov-2026, «las alarmas solo
    en mail»."""
    R.enviar(asunto, cuerpo, dry=dry, sin_correo=sin_correo)


def huecos(dias, dry=False, ahora=None, est=None):
    """[datetime] de las franjas sin post entre ahora (+ el margen de la rutina) y el final del día hoy+dias."""
    ahora = ahora or datetime.now(R.ZONA)
    hoy = ahora.date()
    hasta = hoy + timedelta(days=dias)
    est = est if est is not None else R.cargar_estado()
    env = None if dry else R.web.leer_env()
    ocupadas = R.ocupadas_de(hoy, hasta, dry, env=env)
    return R.huecos_libres(hoy, hasta, 7 * 4 * 2, ocupadas, est, ahora=ahora)


def texto_huecos(hs):
    dias = sorted({t.date() for t in hs})
    return (f'{len(dias)} día{"s" if len(dias) != 1 else ""} sin vídeo', dias)


def cuerpo_huecos(hs, listos):
    marca = R.MARCA
    _, dias = texto_huecos(hs)
    L = [f'⚠️ {marca}: hay franjas SIN NINGÚN REEL programado en Instagram.', '']
    L += [f'  - {R.cuando_txt(t)}' for t in hs]
    L.append('')
    if listos:
        L.append(f'Hay {len(listos)} vídeo(s) listos sin programar ({", ".join(listos)}). Para rellenar los huecos:')
        L.append(f'  cd {R.RAIZ} && python3 -m motor.rutina --cuenta {R.C.nombre} --programar --solo '
                 + ','.join(n.split('-')[0] for n in listos))
    else:
        L.append('No hay ningún vídeo listo para rellenarlos: hay que retomar los de cuarentena o producir más.')
        L.append(f'  Estado: cd {R.RAIZ} && python3 -m motor.rutina --cuenta {R.C.nombre} --estado')
    L.append('')
    L.append('Este aviso se repite cada día a las 10:00 mientras quede un hueco.')
    return '\n'.join(L) + '\n'


def listos_sin_programar(dry=False):
    out = []
    for _, m in R.manifiestos():
        ok, _ = R.listo(m, dry, True)      # también la reserva: es con lo que se rellena un día sin noticia
        if ok:
            out.append(m['video'])
    return out


def ruta_estado():
    return R.FABRICA / 'alarma.json'


def vigia(dry=False, sin_correo=False, ahora=None, forzar=False):
    """La alarma diaria. Devuelve las franjas sin vídeo de los próximos DIAS_VIGIA días."""
    ahora = ahora or datetime.now(R.ZONA)
    try:
        hs = huecos(DIAS_VIGIA, dry=dry, ahora=ahora)
    except Exception as x:  # noqa: BLE001 · si no se puede mirar, también se avisa: no saberlo es lo peligroso
        avisar(f'⚠️ {R.MARCA} · no he podido comprobar si hay Reels los próximos días',
               f'La comprobación diaria de huecos ha fallado: {str(x)[:300]}\n\nMíralo en Zernio.\n',
               dry=dry, sin_correo=sin_correo)
        return None
    if not hs:
        R.log(f'vigía: los próximos {DIAS_VIGIA} días tienen todas sus franjas con Reel')
        return []
    hoy = ahora.date().isoformat()
    ruta = ruta_estado()
    est = R.leer_json(ruta, {}) or {}
    if est.get('ultima') == hoy and not forzar and not dry:
        R.log('vigía: hay huecos, pero la alarma de hoy ya salió')
        return hs
    resumen, _ = texto_huecos(hs)
    primero = hs[0]
    cuando = 'HOY' if primero.date() == ahora.date() else ('MAÑANA' if primero.date() == ahora.date() + timedelta(days=1)
                                                          else R.cuando_txt(primero, '%d-%m'))
    asunto = f'⚠️ {R.MARCA} · {resumen}: {cuando} no sale ningún Reel'
    avisar(asunto, cuerpo_huecos(hs, listos_sin_programar(dry)), dry=dry, sin_correo=sin_correo)
    if not dry and not sin_correo:
        R.escribir_json(ruta, {'ultima': hoy, 'huecos': [t.isoformat() for t in hs]})
    return hs

