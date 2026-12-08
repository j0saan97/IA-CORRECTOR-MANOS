"""La imagen generada es la de su mano, muestra exactamente sus datos y nada se sale ni se pisa.

1) Identidad: el PNG lleva dentro su nº de mano y no se sube si no coincide con el hand_id.
2) Contenido: todo lo dibujado (posiciones, stacks, cartas y su color, board, bote, acciones
   por calle, showdown) es igual a los datos de la mano, que test_replay_cuadra ya comprueba
   contra el historial. Cadena: historial -> datos -> imagen.
3) Maquetación: cada texto/carta cabe en su contenedor y en la imagen, y no se pisa con nada.
Se ejecuta con los ejemplos, con una mesa de 9 y con todas las manos reales desde el 22/11.
"""
from collections import defaultdict
from datetime import datetime
from itertools import combinations

import pytest
from PIL import Image

from core import hand_image, hand_replay, pipeline, state
from core.hand_image import GOLD, SUIT_COLOR, SUIT_SYMBOL
from core.hand_replay import fmt_bb
from tests.test_fase6 import HH, WINAMAX, pt4  # noqa: F401  (pt4 = fixture)
from tests.test_replay_cuadra import REAL, check_hand

NUEVE = """PokerStars Hand #262000000001:  Hold'em No Limit (€0.25/€0.50) - 2026/12/01 20:00:00 CET
Table 'Larga' 9-max Seat #9 is the button
Seat 1: s1 (€50 in chips)
Seat 2: s2 (€61.20 in chips)
Seat 3: heroe_largo (€112.75 in chips)
Seat 4: s4 (€48.10 in chips)
Seat 5: s5 (€50 in chips)
Seat 6: s6 (€33.33 in chips)
Seat 7: s7 (€75 in chips)
Seat 8: s8 (€50 in chips)
Seat 9: s9 (€20 in chips)
s1: posts small blind €0.25
s2: posts big blind €0.50
*** HOLE CARDS ***
Dealt to heroe_largo [Ts Th]
heroe_largo: raises €1 to €1.50
s4: folds
s5: folds
s6: folds
s7: raises €3.50 to €5
s8: folds
s9: folds
s1: folds
s2: folds
heroe_largo: raises €107.75 to €112.75 and is all-in
s7: calls €70 and is all-in
Uncalled bet (€37.75) returned to heroe_largo
*** FLOP *** [2c 7h Kd]
*** TURN *** [2c 7h Kd] [9s]
*** RIVER *** [2c 7h Kd 9s] [Jc]
*** SHOW DOWN ***
heroe_largo: shows [Ts Th] (a pair of Tens)
s7: shows [Ac Qd] (high card Ace)
heroe_largo collected €148.50 from pot
*** SUMMARY ***
Total pot €150.75 | Rake €2.25
Board [2c 7h Kd 9s Jc]
"""

CASOS = [("stars", "262935585815", HH), ("winamax", "23193082000973", WINAMAX),
         ("9max", "262000000001", NUEVE)] + [(n, n, h) for n, h in REAL]


# --- 2) contenido ---
def check_content(rp, hand_no: str, items) -> None:
    def role(r, group=None):
        return [it for it in items if it.role == r and (group is None or it.group == group)]

    assert role("header_right")[0].text.startswith(f"Mano #{hand_no}")
    assert role("header_left")[0].text.startswith(f"{rp.sala}  ·  {rp.stake}  ·  ")

    # Asientos: uno por jugador, con su posición, stack, cartas y HERO solo en el hero
    assert sorted(s.group for s in role("seat")) == sorted(p.pos for p in rp.players)
    for p in rp.players:
        assert [t.text for t in role("seat_pos", p.pos)] == [p.pos]
        assert [t.text for t in role("seat_stack", p.pos)] == [f"{fmt_bb(p.stack_bb)} BB"]
        assert [c.text for c in role("seat_card", p.pos)] == p.cards
        assert len(role("seat_hero", p.pos)) == (1 if p.hero else 0)
        assert (role("seat_pos", p.pos)[0].fill == GOLD) == p.hero

    # Cada carta: color de su palo y en la cara su rango y su símbolo
    for i, c in enumerate(items):
        if c.kind == "card":
            rank, suit = c.text[:-1].upper(), c.text[-1]
            assert c.fill == SUIT_COLOR[suit], c.text
            faces = [f.text for f in items if f.parent == i]
            assert faces == ["10" if rank == "T" else rank, SUIT_SYMBOL[suit]], c.text

    # Board y bote
    assert [c.text for c in role("board")] == rp.board
    assert len(role("slot")) == 5 - len(rp.board)
    assert [t.text for t in role("pot")] == [f"Bote: {fmt_bb(rp.pot_bb)} BB"]

    # Calles: mismas calles, board, bote y acciones en el mismo orden y en la misma línea
    assert [s.group for s in role("street")] == [s.name for s in rp.streets]
    for st in rp.streets:
        title = role("street_title_text", st.name)[0].text
        assert title == (st.name if st.name == "PREFLOP" else f"{st.name}  ·  {fmt_bb(st.pot_bb)} BB")
        assert [c.text for c in role("street_board", st.name)] == st.board
        poss, acts = role("action_pos", st.name), role("action", st.name)
        assert len(poss) == len(acts) == len(st.actions)
        assert [(p.text, a.text) for p, a in zip(poss, acts)] == [(a.pos, a.text()) for a in st.actions]
        for p, a, act in zip(poss, acts, st.actions):
            assert abs((p.bbox[1] + p.bbox[3]) / 2 - (a.bbox[1] + a.bbox[3]) / 2) < 6   # misma línea
            assert (a.fill == GOLD) == act.hero

    # Showdown y ganadores
    shows = [(t.group, [c.text for c in role("show_card", t.group)]) for t in role("show_pos")]
    assert shows == [(s.pos, s.cards) for s in rp.shows]
    assert [t.text for t in role("winner")] == [
        f"{pos}{'  HERO' if hero else ''} gana {fmt_bb(w)} BB" for pos, hero, w in rp.winners]


# --- 3) maquetación ---
def _inside(a, b, tol=1.0) -> bool:
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def _overlap(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def check_layout(img: Image.Image, items) -> None:
    canvas = (0, 0, img.width, img.height)
    kids = defaultdict(list)
    for it in items:
        assert _inside(it.bbox, canvas, 0), f"{it.role} '{it.text}' se sale de la imagen: {it.bbox}"
        if it.parent is not None:
            par = items[it.parent]
            assert _inside(it.bbox, par.bbox), \
                f"{it.role} '{it.text}' se sale de {par.role} {par.group}: {it.bbox} vs {par.bbox}"
        kids[it.parent].append(it)
    for siblings in kids.values():
        for a, b in combinations(siblings, 2):
            assert not _overlap(a.bbox, b.bbox), \
                f"se pisan {a.role} '{a.text or a.group}' y {b.role} '{b.text or b.group}'"
            # Dos textos en la misma línea: al menos MIN_GAP px entre ellos (que no se lean juntos)
            if a.kind == b.kind == "text" and a.bbox[1] < b.bbox[3] and b.bbox[1] < a.bbox[3]:
                gap = max(b.bbox[0] - a.bbox[2], a.bbox[0] - b.bbox[2])
                assert gap >= MIN_GAP, f"'{a.text}' y '{b.text}' pegados ({gap:.0f} px)"


MIN_GAP = 6


@pytest.mark.parametrize("nombre,hand_no,history", CASOS, ids=[c[0] for c in CASOS])
def test_imagen_muestra_la_mano_y_nada_se_pisa(nombre, hand_no, history):
    rp = hand_replay.parse(history)
    img, items = hand_image.draw(rp, hand_no, datetime(2026, 12, 1, 20, 0))
    check_content(rp, hand_no, items)
    check_layout(img, items)


def test_mesa_de_9_cuadra_con_el_historial():
    check_hand(NUEVE)


def test_la_comprobacion_detecta_errores():
    """Si la imagen mostrara un stack distinto o dos asientos se pisaran, el test lo pillaría."""
    rp = hand_replay.parse(HH)
    img, items = hand_image.draw(rp, "262935585815", None)
    stack = next(it for it in items if it.role == "seat_stack")
    bueno = stack.text
    stack.text = "99 BB"
    with pytest.raises(AssertionError):
        check_content(rp, "262935585815", items)
    stack.text = bueno
    check_content(rp, "262935585815", items)
    a, b = [it for it in items if it.role == "seat"][:2]
    b.bbox = a.bbox                                   # dos asientos uno encima del otro
    with pytest.raises(AssertionError):
        check_layout(img, items)


# --- 1) identidad ---
def test_png_lleva_su_numero_de_mano(tmp_path):
    out = hand_image.render(hand_replay.parse(HH), "262935585815", None, tmp_path / "a.png")
    assert hand_image.hand_no_of(out) == "262935585815"
    hand_image.check_matches(out, "262935585815")
    with pytest.raises(hand_image.ImageMismatch):
        hand_image.check_matches(out, "262935585816")


def test_captura_sin_numero_no_pasa_como_generada(tmp_path):
    Image.new("RGB", (10, 10)).save(tmp_path / "captura.png")
    assert hand_image.hand_no_of(tmp_path / "captura.png") is None
    with pytest.raises(hand_image.ImageMismatch):
        hand_image.check_matches(tmp_path / "captura.png", "1")


def test_no_se_sube_la_imagen_de_otra_mano(pt4, monkeypatch, tmp_path):  # noqa: F811
    hands, uploads = pt4
    hands["1"]["nota"] = "duda"
    otra = hand_image.render(hand_replay.parse(HH), "999", None, tmp_path / "otra.png")
    monkeypatch.setattr(pipeline, "generate_image", lambda hand: otra)
    with pytest.raises(hand_image.ImageMismatch):
        pipeline.process_pt4("1", "OOP")
    assert uploads == []
    assert state.pt4_get("1", "OOP")[0] == "error"


def test_la_imagen_subida_es_la_de_su_mano(pt4):  # noqa: F811
    hands, uploads = pt4
    hands["1"]["nota"] = "duda"
    pipeline.process_pt4("1", "OOP")
    fields, img = uploads[0]
    assert hand_image.hand_no_of(img) == fields["hand_id"] == "1"
