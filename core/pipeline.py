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


class TooOld(Exception):
    """La mano se jugó antes de FECHA_MINIMA (inicio con el coach): no se sube nunca."""


def too_old_message(hand: pt4_connector.PT4Hand) -> str | None:
    if hand.fecha.date() < settings.FECHA_MINIMA:
        return (f"Mano {hand.hand_no} jugada el {hand.fecha:%d/%m/%Y}, antes del "
                f"{settings.FECHA_MINIMA:%d/%m/%Y}: no se sube.")
    return None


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


def _upload(r: Result) -> str:
    """Sube la mano y devuelve el mensaje para el log."""
    from core import library_uploader
    up = library_uploader.upload(r)
    estado = "Revisada" if r.correccion else "Pendiente"
    if up.status == "success":
        # La corrección con la que entró: correcciones.sync() solo envía cambios posteriores
        state.correccion_mark(r.hand_no, r.correccion)
        return f"Mano {r.hand_no} subida a la biblioteca (id {up.id}, {r.spot}, {estado})."
    # Ya estaba (otra carpeta u otra etiqueta): el servidor le añade esta categoría
    return f"Mano {r.hand_no}: ya estaba en la biblioteca (id {up.id}); añadida la categoría {r.spot}."


def generate_image(hand: pt4_connector.PT4Hand) -> Path:
    """Dibuja la mano desde el historial en imagenes_generadas/<hand_no>.png."""
    from core import hand_image, hand_replay
    rp = hand_replay.parse(hand.history)
    return hand_image.render(rp, hand.hand_no, hand.fecha,
                             settings.GENERATED_DIR / f"{hand.hand_no}.png")


def process_pt4(hand_no: str, tag: str, dry_run: bool = False) -> Result:
    """Modo PT4 (sin captura): mano con la etiqueta `tag` en PT4. Mismas reglas que con
    captura (fecha mínima, sin nota no se sube, LISH) y la imagen se genera del historial.
    La categoría es la etiqueta. Lanza TooOld / WaitingForNote igual que process()."""
    hand = pt4_connector.get_hand(hand_no)
    old = too_old_message(hand)
    if old:
        if not dry_run:
            state.pt4_mark(hand_no, tag, "descartada", old)
        raise TooOld(old)
    info = hh_parser.parse(hand.history)
    image = generate_image(hand)
    r = Result(image, tag, hand_no, "etiqueta de PT4", hand, info)
    if dry_run:
        que = ("NO (sin nota)" if not hand.nota.strip()
               else "SÍ, Revisada" if r.correccion else "SÍ, Pendiente")
        print(f"{hand_no}  {tag:<13} {hand.fecha:%d/%m/%Y}  {info.nivel_stake:<5} "
              f"{info.posicion or '-':<4} subiría: {que:<14} imagen: {image.name}")
        return r

    if not hand.nota.strip():
        msg = f"Mano {hand_no} ({tag}) sin nota en PT4: no se sube hasta que la escribas."
        state.pt4_mark(hand_no, tag, "sin_nota", msg)
        raise WaitingForNote(msg)

    try:
        from core import hand_image
        hand_image.check_matches(image, hand_no)     # nunca subir la imagen de otra mano
        msg = _upload(r)
    except Exception as e:
        log.error("PT4 %s/%s -> subida fallida: %s", hand_no, tag, e)
        state.pt4_mark(hand_no, tag, "error", str(e))
        raise
    state.pt4_mark(hand_no, tag, "ok", msg)
    print(msg)
    log.info("PT4 %s/%s -> %s", hand_no, tag, msg)
    return r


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
    old = too_old_message(r.hand)
    if dry_run:
        print_result(r)
        if old:
            print(f"(!) {old}")
        return r

    if old:
        state.mark(path, r.hand_no, "descartada", old)
        raise TooOld(old)

    if not r.hand.nota.strip():
        msg = f"Mano {r.hand_no} sin nota en PT4: no se sube hasta que la escribas."
        state.mark(path, r.hand_no, "sin_nota", msg)
        raise WaitingForNote(msg)

    try:
        msg = _upload(r)
    except Exception as e:
        log.error("%s -> subida fallida: %s", path, e)
        state.mark(path, r.hand_no, "error", str(e))
        raise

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
