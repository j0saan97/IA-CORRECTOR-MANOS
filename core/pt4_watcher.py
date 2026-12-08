"""Fase 6: sube las manos etiquetadas en PT4 sin captura (imagen generada del historial).

Cada PT4_POLL_SECONDS consulta las parejas mano/etiqueta (etiquetas PT4_ETIQUETAS, jugadas
desde FECHA_MINIMA) y procesa las que no estén ya hechas. Reglas iguales que el modo
carpetas: sin nota espera, LISH = corrección. Las manos que pasan por el modo carpetas se
dejan a ese modo (manda la carpeta).
"""
import logging
import threading
import time

from config import settings
from core import pipeline, pt4_connector, state

log = logging.getLogger("pt4_watcher")

DONE = ("ok", "descartada", "carpeta")


def _say(msg: str, level: int = logging.INFO) -> None:
    print(f"{time.strftime('%H:%M:%S')}  [PT4] {msg}", flush=True)
    log.log(level, msg)


def tags() -> list[str]:
    """Etiquetas configuradas que tienen categoría en la web (RF-18)."""
    out = []
    for t in settings.PT4_ETIQUETAS:
        if t in settings.SPOT_CATEGORIAS:
            out.append(t)
        else:
            log.warning("Etiqueta '%s' sin categoría en la web: se ignora", t)
    return out


def poll(dry_run: bool = False) -> list[tuple[str, str, str]]:
    """Una pasada. Devuelve (hand_no, etiqueta, resultado) de cada pareja procesada.
    En dry-run no sube ni guarda estado, y genera las imágenes para revisarlas."""
    hechas: list[tuple[str, str, str]] = []
    carpeta = state.folder_hand_nos()
    for hand_no, tag in pt4_connector.tagged_hands(tags(), settings.FECHA_MINIMA):
        prev = state.pt4_get(hand_no, tag)
        if prev and prev[0] in DONE:
            continue
        if hand_no in carpeta:
            if not dry_run:
                state.pt4_mark(hand_no, tag, "carpeta", "la mano va por el modo carpetas")
            continue
        try:
            pipeline.process_pt4(hand_no, tag, dry_run=dry_run)
            hechas.append((hand_no, tag, "dry-run" if dry_run else "ok"))
        except pipeline.WaitingForNote as e:
            if not prev or prev[0] != "sin_nota":       # avisar una sola vez
                _say(str(e))
            hechas.append((hand_no, tag, "sin_nota"))
        except pipeline.TooOld as e:
            _say(str(e))
            hechas.append((hand_no, tag, "descartada"))
        except Exception as e:
            if not dry_run:
                state.pt4_mark(hand_no, tag, "error", str(e))
            if not prev or prev[1] != str(e):           # mismo error: no repetirlo cada minuto
                _say(f"[ERROR] {hand_no} ({tag}): {e}", logging.ERROR)
            hechas.append((hand_no, tag, "error"))
    return hechas


def loop() -> None:
    """Cada PT4_POLL_SECONDS: subida desde etiquetas (si PT4_AUTO) y correcciones LISH
    añadidas a manos ya subidas (siempre)."""
    from core import correcciones
    if settings.PT4_AUTO:
        _say(f"Mirando etiquetas de PT4 cada {settings.PT4_POLL_SECONDS} s "
             f"({', '.join(tags())}; manos desde el {settings.FECHA_MINIMA:%d/%m/%Y}).")
    _say("Mirando correcciones (LISH) nuevas en las notas de las manos ya subidas.")
    while True:
        try:
            if settings.PT4_AUTO:
                poll()
            correcciones.sync()
        except Exception as e:                           # p. ej. PT4 cerrado
            _say(f"[ERROR] no se pudo consultar PT4: {e}", logging.ERROR)
        time.sleep(settings.PT4_POLL_SECONDS)


def start_thread() -> threading.Thread:
    t = threading.Thread(target=loop, name="pt4_watcher", daemon=True)
    t.start()
    return t
