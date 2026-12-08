"""Orquesta los pasos para UNA captura."""
import logging
from dataclasses import dataclass
from pathlib import Path

from config import settings
from core import hh_parser, ocr, pt4_connector, state

log = logging.getLogger("pipeline")


class WaitingForNote(Exception):
    """La mano está en PT4 pero aún no tiene nota: no se sube hasta que se escriba."""


@dataclass
class Result:
    path: Path
    spot: str
    hand_no: str
    origen_hand_no: str
    hand: pt4_connector.PT4Hand
    info: hh_parser.HandInfo


def spot_from_path(path: Path) -> str:
    spot = path.parent.name
    if spot not in settings.SPOTS:
        raise ValueError(
            f"La carpeta '{spot}' no es un spot válido. Spots: {', '.join(settings.SPOTS)}"
        )
    return spot


def collect(path: Path, hand_no: str | None = None) -> Result:
    """Nº de mano (si no se conoce ya), datos de PT4 y parseo del historial."""
    spot = spot_from_path(path)
    if hand_no:
        origen = "estado guardado"
    else:
        hand_no, origen = ocr.get_hand_number(path)
    hand = pt4_connector.get_hand(hand_no)
    info = hh_parser.parse(hand.history)
    return Result(path, spot, hand_no, origen, hand, info)


def print_result(r: Result) -> None:
    i, h = r.info, r.hand
    warn = ""
    if r.spot not in h.tags:
        warn = f"   (!) la mano no tiene el tag '{r.spot}' en PT4"
    print(f"""
==================== {r.path.name} ====================
 Spot / categoría : {r.spot}{warn}
 Tags PT4         : {', '.join(h.tags) or '-'}
 hand_id          : {r.hand_no}   (sacado por {r.origen_hand_no})
 Sala             : {h.sala}
 Fecha            : {h.fecha:%d/%m/%Y %H:%M}
 Modalidad        : {i.modalidad}
 Stake            : {i.nivel_stake}
 Hero             : {i.hero}
 Posición         : {i.posicion}   ({i.jugadores} jugadores)
 Duda (nota PT4)  : {h.nota or '(sin nota: no se subiría)'}
 -> Web           : {settings.VARIEDAD} / {i.subtipo} / {i.nivel_stake} / categoría {settings.SPOT_CATEGORIAS.get(r.spot)} / alias {settings.HERO_ALIAS or '-'}
------------------------------ historial ------------------------------
{h.history.strip()}
=======================================================================""")


def process(path: Path, dry_run: bool = False, hand_no: str | None = None) -> Result:
    """Sube la mano solo si tiene nota en PT4. Sin nota lanza WaitingForNote y la deja
    en estado 'sin_nota' para que el watcher la vuelva a mirar."""
    path = Path(path)
    try:
        r = collect(path, hand_no)
    except Exception as e:
        log.error("%s -> %s", path, e)
        if not dry_run:
            state.mark(path, None, "error", str(e))
        raise

    log.info("%s -> mano %s (%s, %s, %s)", path.name, r.hand_no, r.info.nivel_stake,
             r.info.posicion, r.spot)
    if dry_run:
        print_result(r)
        return r

    if not r.hand.nota.strip():
        msg = f"Mano {r.hand_no} sin nota en PT4: no se sube hasta que la escribas."
        state.mark(path, r.hand_no, "sin_nota", msg)
        raise WaitingForNote(msg)

    from core import library_uploader
    try:
        up = library_uploader.upload(r)
    except Exception as e:
        log.error("%s -> subida fallida: %s", path, e)
        state.mark(path, r.hand_no, "error", str(e))
        raise

    if up.status == "success":
        msg = f"Mano {r.hand_no} subida a la biblioteca (id {up.id}, {r.spot})."
    else:
        msg = f"Mano {r.hand_no}: ya estaba en la biblioteca (id {up.id})."
    print(msg)
    log.info("%s -> %s", path.name, msg)
    state.mark(path, r.hand_no, "ok", msg)
    return r
