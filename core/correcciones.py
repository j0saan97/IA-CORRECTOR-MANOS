"""Correcciones añadidas en PT4 a manos YA subidas: se envía solo la corrección.

Cada minuto se lee la nota de PT4 de las manos que están en la web. Si tiene LISH y esa
corrección es nueva o distinta de la última enviada, se manda a api_correccion.php, que
sustituye la corrección de la web (manda PT4) y marca la mano como revisada. No se vuelve
a subir la mano: ni imagen, ni duda, ni categorías. Si en PT4 se borra el LISH, la web no
se toca.
"""
import logging
import time

from core import library_uploader, pt4_connector, state
from core.note_parser import split_note

log = logging.getLogger("correcciones")


def _say(msg: str, level: int = logging.INFO) -> None:
    print(f"{time.strftime('%H:%M:%S')}  [CORRECCIÓN] {msg}", flush=True)
    log.log(level, msg)


def pending() -> list[tuple[str, str]]:
    """(hand_no, corrección) que hay que enviar: LISH en PT4 distinto del último enviado."""
    hands = sorted(state.uploaded_hand_nos())
    out = []
    for hand_no, nota in pt4_connector.notes_for(hands).items():
        corr = split_note(nota)[1]
        if corr and corr != state.correccion_get(hand_no):
            out.append((hand_no, corr))
    return out


_last_error: dict[str, str] = {}


def sync(dry_run: bool = False) -> list[tuple[str, str]]:
    """Envía las correcciones pendientes. Devuelve (hand_no, resultado)."""
    hechas = []
    for hand_no, corr in pending():
        if dry_run:
            print(f"{hand_no}  enviaría la corrección: {corr[:80]}")
            hechas.append((hand_no, "dry-run"))
            continue
        try:
            res = library_uploader.send_correction(hand_no, corr)
        except Exception as e:
            if _last_error.get(hand_no) != str(e):      # no repetir el mismo error cada minuto
                _say(f"[ERROR] mano {hand_no}: {e}", logging.ERROR)
                _last_error[hand_no] = str(e)
            hechas.append((hand_no, "error"))
            continue
        _last_error.pop(hand_no, None)
        state.correccion_mark(hand_no, corr)
        if res.status == "not_found":
            _say(f"Mano {hand_no}: no está en la biblioteca (¿borrada?); no se envía la corrección.",
                 logging.WARNING)
            hechas.append((hand_no, "not_found"))
        else:
            _say(f"Mano {hand_no} (id {res.id}): corrección actualizada desde PT4, marcada Revisada.")
            hechas.append((hand_no, "ok"))
    return hechas
