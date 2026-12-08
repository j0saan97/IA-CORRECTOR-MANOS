"""Dibuja la mano en un PNG (sustituye a la captura del replayer en la subida desde PT4).

Arriba: sala, stake, mesa, nº de mano y fecha. Mesa ovalada con posiciones, stacks en BB y
cartas conocidas (hero y showdown); en el centro el board y el bote. Debajo, una columna
por calle con las acciones en BB (las del hero resaltadas) y el showdown.
Cartas de 4 colores: picas negro, corazones rojo, diamantes azul, tréboles verde.
"""
import math
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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


def draw_card(d: ImageDraw.ImageDraw, x: int, y: int, card: str, w: int = 52, h: int = 72) -> None:
    rank, suit = card[:-1].upper(), card[-1].lower()
    rank = "10" if rank == "T" else rank
    d.rounded_rectangle((x, y, x + w, y + h), radius=max(4, w // 8),
                        fill=SUIT_COLOR.get(suit, "#555"), outline="#ffffff", width=2)
    fr = font(int(h * 0.42), bold=True)
    fs = font(int(h * 0.34), symbol=True)
    d.text((x + w / 2, y + h * 0.33), rank, font=fr, fill="white", anchor="mm")
    d.text((x + w / 2, y + h * 0.74), SUIT_SYMBOL.get(suit, "?"), font=fs, fill="white", anchor="mm")


def draw_cards(d, x: int, y: int, cards: list[str], w: int = 52, h: int = 72, gap: int = 6) -> int:
    """Dibuja varias cartas en fila; devuelve la x final."""
    for c in cards:
        draw_card(d, x, y, c, w, h)
        x += w + gap
    return x


def _seat_xy(i: int, n: int, cx: int, cy: int, rx: int, ry: int) -> tuple[int, int]:
    """Asiento i (0 = hero, abajo en el centro), en el sentido de las agujas del reloj."""
    ang = math.radians(90 + i * 360 / n)
    return int(cx + rx * math.cos(ang)), int(cy + ry * math.sin(ang))


def _draw_table(d, rp: Replay, top: int) -> int:
    cx, cy, rx, ry = W // 2, top + 230, 400, 150
    d.ellipse((cx - rx - 14, cy - ry - 14, cx + rx + 14, cy + ry + 14), fill=FELT_EDGE)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=FELT)

    board = rp.board
    bw, gap = 56, 8
    x0 = cx - (5 * bw + 4 * gap) // 2
    for k in range(5):
        x = x0 + k * (bw + gap)
        if k < len(board):
            draw_card(d, x, cy - 62, board[k], bw, 78)
        else:
            d.rounded_rectangle((x, cy - 62, x + bw, cy + 16), radius=7, outline="#2f8a5c", width=2)
    d.text((cx, cy + 42), f"Bote: {fmt_bb(rp.pot_bb)} BB", font=font(22, bold=True),
           fill="white", anchor="mm")

    players = rp.players
    hero_i = next((k for k, p in enumerate(players) if p.hero), 0)
    order = players[hero_i:] + players[:hero_i]
    sw, sh = 230, 70
    for i, p in enumerate(order):
        x, y = _seat_xy(i, len(order), cx, cy, rx + 20, ry + 25)
        box = (x - sw // 2, y - sh // 2, x + sw // 2, y + sh // 2)
        d.rounded_rectangle(box, radius=12, fill=SEAT_BG,
                            outline=GOLD if p.hero else ("#3a414a" if p.folded else "#5b6672"),
                            width=3 if p.hero else 2)
        color = GOLD if p.hero else (MUTED if p.folded else TEXT)
        label = f"{p.pos}  HERO" if p.hero else p.pos
        d.text((box[0] + 14, box[1] + 8), label, font=font(22, bold=True), fill=color)
        d.text((box[0] + 14, box[1] + 38), f"{fmt_bb(p.stack_bb)} BB", font=font(19),
               fill=MUTED if p.folded and not p.hero else TEXT)
        if p.cards:
            draw_cards(d, box[2] - 2 * 40 - 10, box[1] + 9, p.cards, 36, 52, 4)
    return cy + ry + 90


def _draw_streets(d, rp: Replay, top: int) -> int:
    col_w = (W - 2 * MARGIN) // 4
    bottom = top
    for k, st in enumerate(rp.streets):
        x = MARGIN + k * col_w
        y = top
        d.rounded_rectangle((x + 4, y, x + col_w - 8, y + 40), radius=8, fill="#2a313a")
        title = st.name if st.name == "PREFLOP" else f"{st.name}  ·  {fmt_bb(st.pot_bb)} BB"
        d.text((x + 16, y + 20), title, font=font(20, bold=True), fill=TEXT, anchor="lm")
        y += 50
        if st.board:
            draw_cards(d, x + 12, y, st.board, 34, 48, 4)
            y += 58
        for a in st.actions:
            color = GOLD if a.hero else (MUTED if a.verb == "fold" else TEXT)
            d.text((x + 14, y), a.pos, font=font(19, bold=True), fill=color)
            d.text((x + 86, y), a.text(), font=font(19, bold=a.hero), fill=color)
            y += 28
        bottom = max(bottom, y)
    return bottom + 10


def _draw_result(d, rp: Replay, top: int) -> int:
    if not rp.shows and not rp.winners:
        return top
    y = top
    d.line((MARGIN, y, W - MARGIN, y), fill="#2f363e", width=2)
    y += 14
    d.text((MARGIN, y), "SHOWDOWN / RESULTADO", font=font(18, bold=True), fill=MUTED)
    y += 34
    for s in rp.shows:
        color = GOLD if s.hero else TEXT
        d.text((MARGIN, y + 10), s.pos + ("  HERO" if s.hero else ""), font=font(19, bold=True), fill=color)
        x = draw_cards(d, MARGIN + 130, y, s.cards, 30, 42, 4)
        d.text((x + 10, y + 10), s.description, font=font(19), fill=color)
        y += 50
    for pos, hero, amount in rp.winners:
        d.text((MARGIN, y), f"{pos}{'  HERO' if hero else ''} gana {fmt_bb(amount)} BB",
               font=font(19, bold=True), fill=GOLD if hero else TEXT)
        y += 30
    return y + 10


def render(rp: Replay, hand_no: str, fecha: datetime | None, out: Path) -> Path:
    """Dibuja la mano y la guarda como PNG en `out`."""
    img = Image.new("RGB", (W, 2400), BG)
    d = ImageDraw.Draw(img)

    d.rectangle((0, 0, W, 64), fill="#1e242b")
    d.text((MARGIN, 32), f"{rp.sala}  ·  {rp.stake}  ·  {rp.mesa}", font=font(26, bold=True),
           fill=TEXT, anchor="lm")
    right = f"Mano #{hand_no}" + (f"  ·  {fecha:%d/%m/%Y %H:%M}" if fecha else "")
    d.text((W - MARGIN, 32), right, font=font(20), fill=MUTED, anchor="rm")

    y = _draw_table(d, rp, 64)
    y = _draw_streets(d, rp, y)
    y = _draw_result(d, rp, y)

    img = img.crop((0, 0, W, y + 20))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    return out
