"""Los números de la imagen generada cuadran con los que trae el propio historial.

Cada comprobación compara lo que calcula hand_replay con un dato independiente del texto
(el resumen de PokerStars: Total pot, Rake, Board, collected; las líneas Seat y Dealt to).
Se ejecuta con los historiales de ejemplo y, si PT4 está disponible, con TODAS las manos
etiquetadas jugadas desde FECHA_MINIMA.
"""
import re

import pytest

from config import settings
from core import hand_replay
from tests.test_fase6 import HH, WINAMAX

CENT = 0.005          # medio céntimo: margen para el redondeo de float
_MONEY = r"[€$£]?([\d,]+(?:\.\d+)?)[€$£]?"
_ACTION_LINE = re.compile(r"^(.+?):? (folds|checks|calls|bets|raises)\b")
_STREET_MARK = re.compile(r"^\*\*\* (FLOP|TURN|RIVER|SHOW DOWN|SUMMARY) \*\*\*")


def money(s: str) -> float:
    return float(s.replace(",", ""))


def check_hand(history: str) -> None:
    rp = hand_replay.parse(history)
    lines = [l.strip() for l in history.splitlines() if l.strip()]
    bb = rp.bb
    names = {p.name for p in rp.players}

    # 1) Stacks: stack en BB x BB == fichas de la línea "Seat N: nombre (X in chips)"
    for p in rp.players:
        seat = next(l for l in lines if l.startswith(f"Seat {p.seat}: {p.name} ("))
        chips = money(re.search(r"\(" + _MONEY, seat).group(1))
        assert abs(p.stack_bb * bb - chips) < CENT, f"stack de {p.pos}: {p.stack_bb * bb} != {chips}"

    # 2) Bote: lo puesto por todos == bote calculado == "Total pot" del resumen
    invested = sum(p.invested_bb for p in rp.players) * bb
    assert abs(invested - rp.pot_bb * bb) < CENT
    total = next((money(m.group(1)) for l in lines if (m := re.match(r"Total pot\s+" + _MONEY, l))), None)
    if total is not None:
        assert abs(rp.pot_bb * bb - total) < CENT, f"bote {rp.pot_bb * bb} != Total pot {total}"
        # 3) Ganado + rake == Total pot
        rake = next((money(m.group(1)) for l in lines if (m := re.search(r"Rake\s+" + _MONEY, l))), 0.0)
        won = sum(w for _, _, w in rp.winners) * bb
        assert abs(won + rake - total) < CENT, f"ganado {won} + rake {rake} != {total}"

    # 4) Nadie pone más de lo que tiene; el all-in pone su stack (menos lo que se le devuelve)
    returned = {}
    for l in lines:
        if m := re.match(r"Uncalled bet \(" + _MONEY + r"\) returned to (.+)", l):
            returned[m.group(2).strip()] = returned.get(m.group(2).strip(), 0.0) + money(m.group(1))
    allin = {a.pos for s in rp.streets for a in s.actions if a.allin}
    for p in rp.players:
        assert p.invested_bb <= p.stack_bb + CENT / bb, f"{p.pos} pone más que su stack"
        if p.pos in allin:
            assert abs(p.stack_bb * bb - p.invested_bb * bb - returned.get(p.name, 0.0)) < CENT, \
                f"{p.pos} all-in: puso {p.invested_bb * bb} de {p.stack_bb * bb}"

    # 5) Board == "Board [...]" del resumen
    board = next((l for l in lines if l.startswith("Board [")), None)
    if board:
        assert rp.board == board[7:-1].split()

    # 6) Cartas del hero == "Dealt to"
    dealt = next(l for l in lines if l.startswith("Dealt to"))
    assert rp.hero.cards == re.search(r"\[(.+?)\]", dealt).group(1).split()

    # 7) Ninguna acción perdida: por calle, tantas como líneas de acción hay en el texto
    counts, street = {"PREFLOP": 0}, "PREFLOP"
    for l in lines:
        if m := _STREET_MARK.match(l):
            if m.group(1) in ("SHOW DOWN", "SUMMARY"):
                break
            street = m.group(1)
            counts[street] = 0
        elif (m := _ACTION_LINE.match(l)) and m.group(1) in names:
            counts[street] += 1
    assert {s.name: len(s.actions) for s in rp.streets} == counts


@pytest.mark.parametrize("history", [HH, WINAMAX], ids=["stars", "winamax"])
def test_ejemplos_cuadran(history):
    check_hand(history)


def test_stacks_ejemplo_exactos():
    rp = hand_replay.parse(HH)
    assert {p.pos: round(p.stack_bb, 1) for p in rp.players} == {
        "BTN": 100, "SB": 12.5, "BB": 101.5, "UTG": 131.7, "HJ": 117.9, "CO": 14.2}
    assert {p.pos: round(p.invested_bb, 1) for p in rp.players} == {
        "BTN": 4.8, "SB": 12.5, "BB": 12.5, "UTG": 0, "HJ": 0, "CO": 0}


def _real_hands():
    try:
        from core import pt4_connector
        pairs = pt4_connector.tagged_hands(list(settings.SPOTS), settings.FECHA_MINIMA)
        nums = sorted({h for h, _ in pairs})
        return [(n, pt4_connector.get_hand(n).history) for n in nums]
    except Exception:
        return []


REAL = _real_hands()


@pytest.mark.skipif(not REAL, reason="PT4 no disponible")
@pytest.mark.parametrize("hand_no,history", REAL or [("-", "")], ids=[n for n, _ in REAL] or ["-"])
def test_manos_reales_cuadran(hand_no, history):
    check_hand(history)
