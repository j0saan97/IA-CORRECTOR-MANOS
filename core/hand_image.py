"""Dibuja la mano en un PNG (sustituye a la captura del replayer en la subida desde PT4).

Arriba: sala, stake, mesa, nº de mano y fecha. Mesa ovalada con posiciones, stacks en BB y
cartas conocidas (hero y showdown); en el centro el board y el bote. Debajo, una columna
por calle con las acciones en BB (las del hero resaltadas) y el showdown.
Cartas de 4 colores: picas negro, corazones rojo, diamantes azul, tréboles verde.

Todo lo que se dibuja queda apuntado en una lista de `Item` (qué es, texto, color y caja que
ocupa, dentro de qué contenedor) para que los tests comprueben que la imagen muestra
exactamente los datos de la mano y que nada se sale ni se pisa. El nº de mano va dentro del
PNG (metadato `hand_no`) y se comprueba antes de subir.
"""
import math
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

from core.hand_replay import Replay, fmt_bb

W = 1280
MARGIN = 30
BG = "#14181d"
TEXT = "#e8eaed"
MUTED = "#8a939c"
GOLD = "#f2c14e"
FELT = "#1d6b45"
FELT_EDGE = "#4a3220"
SEAT_BG = "#22272e"
SUIT_COLOR = {"s": "#2b2b2b", "h": "#c62828", "d": "#1e5fd0", "c": "#2e7d32"}
SUIT_SYMBOL = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}

_FONTS = "C:/Windows/Fonts/"
_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


class ImageMismatch(Exception):
    """La imagen no es de la mano que se va a subir."""


def font(size: int, bold: bool = False, symbol: bool = False):
    name = "seguisym.ttf" if symbol else ("segoeuib.ttf" if bold else "segoeui.ttf")
    key = (name, size)
    if key not in _cache:
        for candidate in (_FONTS + name, name, "DejaVuSans.ttf"):
            try:
                _cache[key] = ImageFont.truetype(candidate, size)
                break
            except OSError:
                continue
        else:
            _cache[key] = ImageFont.load_default(size)
    return _cache[key]


@dataclass
class Item:
    kind: str                   # box, text, card
    role: str                   # header, table, seat, seat_pos, seat_stack, board, slot, pot,
                                # street, street_title, action_pos, action, result, show_pos,
                                # show_card, show_desc, winner, card_face
    bbox: tuple[float, float, float, float]
    text: str = ""
    fill: str = ""
    group: str = ""             # posición del asiento o nombre de la calle
    parent: int | None = None   # índice del contenedor en la lista (None = la imagen)


class Canvas:
    """ImageDraw que apunta cada cosa que dibuja."""

    def __init__(self, img: Image.Image):
        self.d = ImageDraw.Draw(img)
        self.items: list[Item] = []
        self._stack: list[int | None] = [None]

    def _add(self, item: Item) -> int:
        item.parent = self._stack[-1]
        self.items.append(item)
        return len(self.items) - 1

    @contextmanager
    def box(self, bbox, role: str, group: str = "", kind: str = "box", **rect):
        if rect:
            self.d.rounded_rectangle(bbox, **rect)
        i = self._add(Item(kind, role, tuple(bbox), group=group))
        self._stack.append(i)
        try:
            yield self.items[i]
        finally:
            self._stack.pop()

    def text(self, xy, s: str, size: int, fill: str, role: str, group: str = "",
             bold: bool = False, symbol: bool = False, anchor: str | None = None) -> Item:
        f = font(size, bold, symbol)
        self.d.text(xy, s, font=f, fill=fill, anchor=anchor)
        bb = self.d.textbbox(xy, s, font=f, anchor=anchor)
        i = self._add(Item("text", role, bb, s, fill, group))
        return self.items[i]

    def card(self, x: float, y: float, card: str, w: int, h: int, role: str, group: str = "") -> None:
        rank, suit = card[:-1].upper(), card[-1].lower()
        rank = "10" if rank == "T" else rank
        color = SUIT_COLOR.get(suit, "#555")
        with self.box((x, y, x + w, y + h), role, group, kind="card", radius=max(4, w // 8),
                      fill=color, outline="#ffffff", width=2) as it:
            it.text, it.fill = card, color
            self.text((x + w / 2, y + h * 0.31), rank, int(h * 0.40), "white", "card_face", bold=True,
                      anchor="mm")
            self.text((x + w / 2, y + h * 0.73), SUIT_SYMBOL.get(suit, "?"), int(h * 0.32), "white",
                      "card_face", symbol=True, anchor="mm")

    def cards(self, x: float, y: float, cards: list[str], w: int, h: int, gap: int, role: str,
              group: str = "") -> float:
        for c in cards:
            self.card(x, y, c, w, h, role, group)
            x += w + gap
        return x


def _seat_xy(i: int, n: int, cx: int, cy: int, rx: int, ry: int) -> tuple[int, int]:
    """Asiento i (0 = hero, abajo en el centro), en el sentido de las agujas del reloj."""
    ang = math.radians(90 + i * 360 / n)
    return int(cx + rx * math.cos(ang)), int(cy + ry * math.sin(ang))


def _draw_table(cv: Canvas, rp: Replay, top: int) -> int:
    n = len(rp.players)
    big = n > 6                                   # 7-9 jugadores: asientos más pequeños
    rx, ry = (440, 175) if big else (400, 150)
    sw, sh = (210, 64) if big else (230, 70)
    cx, cy = W // 2, top + ry + 80
    bottom = cy + ry + 90
    with cv.box((0, top, W, bottom), "table"):
        cv.d.ellipse((cx - rx - 14, cy - ry - 14, cx + rx + 14, cy + ry + 14), fill=FELT_EDGE)
        cv.d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=FELT)

        bw, gap = 56, 8
        x0 = cx - (5 * bw + 4 * gap) // 2
        for k in range(5):
            x = x0 + k * (bw + gap)
            if k < len(rp.board):
                cv.card(x, cy - 62, rp.board[k], bw, 78, "board")
            else:
                with cv.box((x, cy - 62, x + bw, cy + 16), "slot", radius=7, outline="#2f8a5c", width=2):
                    pass
        cv.text((cx, cy + 42), f"Bote: {fmt_bb(rp.pot_bb)} BB", 22, "white", "pot", bold=True,
                anchor="mm")

        players = rp.players
        hero_i = next((k for k, p in enumerate(players) if p.hero), 0)
        order = players[hero_i:] + players[:hero_i]
        for i, p in enumerate(order):
            x, y = _seat_xy(i, n, cx, cy, rx + 20, ry + 25)
            box = (x - sw // 2, y - sh // 2, x + sw // 2, y + sh // 2)
            with cv.box(box, "seat", p.pos, radius=12, fill=SEAT_BG,
                        outline=GOLD if p.hero else ("#3a414a" if p.folded else "#5b6672"),
                        width=3 if p.hero else 2):
                color = GOLD if p.hero else (MUTED if p.folded else TEXT)
                pos = cv.text((box[0] + 12, box[1] + 6), p.pos, 21, color, "seat_pos", p.pos, bold=True)
                if p.hero:
                    cv.text((pos.bbox[2] + 8, box[1] + 13), "HERO", 13, GOLD, "seat_hero", p.pos,
                            bold=True)
                cv.text((box[0] + 12, box[1] + sh - 30), f"{fmt_bb(p.stack_bb)} BB", 18, color,
                        "seat_stack", p.pos)
                if p.cards:
                    cw, ch = (30, 44) if big else (36, 52)
                    cv.cards(box[2] - 2 * cw - 14, box[1] + (sh - ch) / 2, p.cards, cw, ch, 4,
                             "seat_card", p.pos)
    return bottom


def _draw_streets(cv: Canvas, rp: Replay, top: int) -> int:
    col_w = (W - 2 * MARGIN) // 4
    bottom = top
    cols = []
    for k, st in enumerate(rp.streets):
        x = MARGIN + k * col_w
        with cv.box((x + 4, top, x + col_w - 8, top), "street", st.name) as col:
            cols.append(col)
            y = top
            title = st.name if st.name == "PREFLOP" else f"{st.name}  ·  {fmt_bb(st.pot_bb)} BB"
            with cv.box((x + 4, y, x + col_w - 8, y + 40), "street_title", st.name,
                        radius=8, fill="#2a313a"):
                cv.text((x + 16, y + 20), title, 20, TEXT, "street_title_text", st.name, bold=True,
                        anchor="lm")
            y += 50
            if st.board:
                cv.cards(x + 12, y, st.board, 34, 48, 4, "street_board", st.name)
                y += 58
            for a in st.actions:
                color = GOLD if a.hero else (MUTED if a.verb == "fold" else TEXT)
                cv.text((x + 14, y), a.pos, 18, color, "action_pos", st.name, bold=True)
                # Las acciones largas (all-in con muchas BB) se encogen para caber en la columna
                size = 18
                while size > 13 and cv.d.textlength(a.text(), font=font(size, bold=a.hero)) > col_w - 104:
                    size -= 1
                cv.text((x + 88, y + (18 - size) / 2), a.text(), size, color, "action", st.name,
                        bold=a.hero)
                y += 27
            bottom = max(bottom, y)
    for col in cols:
        col.bbox = (col.bbox[0], col.bbox[1], col.bbox[2], bottom)
    return bottom + 10


def _draw_result(cv: Canvas, rp: Replay, top: int) -> int:
    if not rp.shows and not rp.winners:
        return top
    with cv.box((MARGIN, top, W - MARGIN, top), "result") as res:
        y = top
        cv.d.line((MARGIN, y, W - MARGIN, y), fill="#2f363e", width=2)
        y += 14
        cv.text((MARGIN, y), "SHOWDOWN / RESULTADO", 18, MUTED, "result_title", bold=True)
        y += 34
        for s in rp.shows:
            color = GOLD if s.hero else TEXT
            cv.text((MARGIN, y + 10), s.pos + ("  HERO" if s.hero else ""), 19, color, "show_pos",
                    s.pos, bold=True)
            x = cv.cards(MARGIN + 130, y, s.cards, 30, 42, 4, "show_card", s.pos)
            cv.text((x + 10, y + 10), s.description, 19, color, "show_desc", s.pos)
            y += 50
        for pos, hero, amount in rp.winners:
            cv.text((MARGIN, y), f"{pos}{'  HERO' if hero else ''} gana {fmt_bb(amount)} BB", 19,
                    GOLD if hero else TEXT, "winner", pos, bold=True)
            y += 30
        res.bbox = (MARGIN, top, W - MARGIN, y)
    return y + 10


def draw(rp: Replay, hand_no: str, fecha: datetime | None) -> tuple[Image.Image, list[Item]]:
    """Dibuja la mano; devuelve la imagen y la lista de todo lo dibujado."""
    img = Image.new("RGB", (W, 2400), BG)
    cv = Canvas(img)
    with cv.box((0, 0, W, 64), "header"):
        cv.d.rectangle((0, 0, W, 64), fill="#1e242b")
        cv.text((MARGIN, 32), f"{rp.sala}  ·  {rp.stake}  ·  {rp.mesa}", 26, TEXT, "header_left",
                bold=True, anchor="lm")
        right = f"Mano #{hand_no}" + (f"  ·  {fecha:%d/%m/%Y %H:%M}" if fecha else "")
        cv.text((W - MARGIN, 32), right, 20, MUTED, "header_right", anchor="rm")

    y = _draw_table(cv, rp, 64)
    y = _draw_streets(cv, rp, y)
    y = _draw_result(cv, rp, y)
    return img.crop((0, 0, W, y + 20)), cv.items


def render(rp: Replay, hand_no: str, fecha: datetime | None, out: Path) -> Path:
    """Dibuja la mano y la guarda como PNG en `out`, con el nº de mano dentro del archivo."""
    img, _ = draw(rp, hand_no, fecha)
    meta = PngInfo()
    meta.add_text("hand_no", str(hand_no))
    meta.add_text("generado_por", "IA-CORRECTOR-MANOS")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True, pnginfo=meta)
    return out


def hand_no_of(path: Path) -> str | None:
    """Nº de mano guardado dentro del PNG (None si no es una imagen generada)."""
    with Image.open(path) as im:
        return getattr(im, "text", {}).get("hand_no")


def check_matches(path: Path, hand_no: str) -> None:
    """Lanza ImageMismatch si la imagen no es de esa mano."""
    got = hand_no_of(path)
    if got != str(hand_no):
        raise ImageMismatch(f"La imagen {Path(path).name} es de la mano {got or '(ninguna)'}, "
                            f"no de la {hand_no}: no se sube.")
