"""Orquesta los pasos para UNA captura."""
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path

from config import settings
from core import hh_parser, ocr, pt4_connector, state
from core.note_parser import split_note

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

    @property
    def duda(self) -> str:
        """Nota de PT4 antes de LISH."""
        return split_note(self.hand.nota)[0]

    @property
    def correccion(self) -> str:
        """Nota de PT4 desde LISH (incluido). Vacía si no hay LISH."""
        return split_note(self.hand.nota)[1]


ARCHIVE_DIRNAME = "_archivo"


def archive(path: Path) -> Path:
    """Mueve la captura ya subida a Hand_Review/_archivo/<SPOT>/ (el watcher no mira ahí).
    Si ya existe un archivo con ese nombre, añade un sufijo."""
    dest_dir = settings.HAND_REVIEW_DIR / ARCHIVE_DIRNAME / path.parent.name
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name
    n = 1
    while dest.exists():
        dest = dest_dir / f"{path.stem}_{n}{path.suffix}"
        n += 1
    shutil.move(str(path), str(dest))
    return dest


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
 Duda (nota PT4)  : {r.duda or ('-' if h.nota.strip() else '(sin nota: no se subiría)')}
 Corrección (LISH): {r.correccion or '- (sube como Pendiente)'}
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

    estado = "Revisada" if r.correccion else "Pendiente"
    if up.status == "success":
        msg = f"Mano {r.hand_no} subida a la biblioteca (id {up.id}, {r.spot}, {estado})."
    else:
        # Misma mano en otra carpeta: el servidor le añade la categoría de esta carpeta
        msg = f"Mano {r.hand_no}: ya estaba en la biblioteca (id {up.id}); añadida la categoría {r.spot}."

    # La captura sale de la carpeta del spot. Si no se puede mover, se queda marcada como
    # subida en su sitio para no repetirla.
    try:
        dest = archive(path)
        msg += f" Captura movida a {dest.parent.parent.name}/{dest.parent.name}/{dest.name}."
        state.forget(path)                 # p. ej. la fila 'sin_nota' de la ruta original
        state.mark(dest, r.hand_no, "ok", msg)
    except OSError as e:
        msg += f" (!) No se pudo mover la captura: {e}"
        state.mark(path, r.hand_no, "ok", msg)
    print(msg)
    log.info("%s -> %s", path.name, msg)
    return r
