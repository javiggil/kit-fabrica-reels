#!/usr/bin/env python3
"""LA RESERVA: los vídeos ya hechos que no se publican solos.

Opcional (publicacion.divulgativos_en_reserva en cuenta.yaml): sirve si cada día publicas otra cosa (por ejemplo, un
vídeo hecho a mano) y quieres tener vídeos de la fábrica guardados para los días sin nada. Los vídeos ya
editados se quedan de reserva: sin post en Zernio y con estado «reserva» en su manifiesto. `rutina --programar` no
los coge solo; con `--programar --solo NN` sí (para los días sin nada).

    python3 -m motor.reserva --cuenta ejemplo --dry-run          # qué desprogramaría (no toca nada)
    python3 -m motor.reserva --cuenta ejemplo                    # borra de Zernio los posts aún no publicados y los
                                                              # deja en reserva
    python3 -m motor.reserva --cuenta ejemplo --solo 26,27       # solo esos
    python3 -m motor.reserva --cuenta ejemplo --listar           # la reserva de hoy

Solo toca posts que aún no han salido (DELETE /posts/{id} de Zernio no borra uno publicado). El MP4, el magnet, el
caption y la portada se quedan donde estaban; el post de antes queda apuntado en `zernio_antes` del manifiesto.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from motor import cuenta as _cuenta  # noqa: E402


def _leer(f):
    return json.loads(Path(f).read_text(encoding='utf-8'))


def _escribir(f, m):
    tmp = Path(str(f) + '.tmp')
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8')
    tmp.replace(f)


def manifiestos(c, solo=None):
    out = []
    for f in sorted(Path(c.ruta('manifiestos')).glob('[0-9][0-9]-*.json')):
        m = _leer(f)
        if isinstance(m, dict) and m.get('nn') and (solo is None or m['nn'] in solo):
            out.append((f, m))
    return out


def desprogramar(c, solo=None, dry_run=False):
    from motor import zernio
    ahora = datetime.now(timezone.utc)
    hechos = []
    for f, m in manifiestos(c, solo):
        z = m.get('zernio') or {}
        pid, cuando = z.get('post_id'), z.get('programado_para')
        if not pid or m.get('estado') != 'programado' or not cuando:
            continue
        t = datetime.fromisoformat(cuando)
        if t <= ahora:
            continue                                   # ya ha salido (o está saliendo): no se toca
        print(f'{m["video"]} · {m.get("palabra")} · {cuando} · post {pid}', flush=True)
        if dry_run:
            hechos.append(m['video'])
            continue
        zernio.borrar(pid)
        m = _leer(f)
        m['zernio_antes'] = (m.get('zernio_antes') or []) + [{**z, 'desprogramado': ahora.isoformat()}]
        m.pop('zernio', None)
        m['estado_antes'] = m.get('estado')
        m['estado'] = 'reserva'
        _escribir(f, m)
        hechos.append(m['video'])
    return hechos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _cuenta.añadir_argumento(ap)
    ap.add_argument('--solo', help='NN,MM: solo esos vídeos')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--listar', action='store_true', help='enseña la reserva y sale')
    a = ap.parse_args()
    c = _cuenta.cargar_o_salir(a.cuenta)
    _cuenta.usar(c)
    solo = {x.strip().zfill(2) for x in a.solo.split(',')} if a.solo else None
    if a.listar:
        for _, m in manifiestos(c, solo):
            if m.get('estado') == 'reserva':
                print(f'{m["nn"]}  {m["video"]:<36} {m.get("palabra") or ""}')
        return
    hechos = desprogramar(c, solo, a.dry_run)
    print(f'{"desprogramaría" if a.dry_run else "desprogramados"}: {len(hechos)}')


if __name__ == '__main__':
    main()
