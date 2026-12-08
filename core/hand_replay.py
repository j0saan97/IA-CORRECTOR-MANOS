"""Historial de PT4 -> mano estructurada por calles (cantidades en BB) para dibujarla.

Formatos: PokerStars, Winamax y Yatahay (los mismos que hh_parser).
"""
import re
from dataclasses import dataclass, field

from core import hh_parser

_AMT = r"[€$£]?\s?([\d,]+(?:\.\d+)?)[€$£]?"     # €0.25 (Stars) o 0.25€ (Winamax)
_SEAT = re.compile(r"^Seat (\d+): (.+?) \(([^)]*)\)")
_DEALT = re.compile(r"^Dealt to (.+?) \[(.+?)\]")
_STREET = re.compile(r"^\*\*\* (FLOP|TURN|RIVER) \*\*\*\s*(.*)")
_POST = re.compile(r"^(.+?):? posts (?:the )?(?:small blind|big blind|small & big blinds|ante)\s+" + _AMT)
_ACTION = re.compile(
    r"^(.+?):? (folds|checks|calls|bets|raises)(?:\s+" + _AMT + r")?(?:\s+to\s+" + _AMT + r")?")
_UNCALLED = re.compile(r"^Uncalled bet \(" + _AMT + r"\) returned to (.+)")
_SHOWS = re.compile(r"^(.+?):? shows \[(.+?)\](?:\s*\((.+)\))?")
_COLLECTED = re.compile(r"^(.+?):? collected " + _AMT)
_CARDS = re.compile(r"\[(.+?)\]")
_MUCKED = re.compile(r"^Seat (\d+): .*\bmucked \[(.+?)\]")


def _num(s: str | None) -> float:
    return float(s.replace(",", "")) if s else 0.0


def fmt_bb(x: float) -> str:
    """12.0 -> '12', 2.5 -> '2.5', 0.333 -> '0.3'."""
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


@dataclass
class Player:
    name: str
    seat: int
    pos: str
    stack_bb: float
    hero: bool = False
    cards: list[str] = field(default_factory=list)
    folded: bool = False
    invested_bb: float = 0.0        # total puesto en el bote (ciegas incluidas, sin lo devuelto)


@dataclass
class Action:
    pos: str
    verb: str               # fold, check, call, bet, raise
    amount_bb: float = 0.0  # call: lo que paga; bet: la apuesta; raise: el total al que sube
    pct_pot: int | None = None
    allin: bool = False
    hero: bool = False

    def text(self) -> str:
        if self.verb in ("fold", "check"):
            t = self.verb.capitalize()
        elif self.verb == "raise":
            t = f"Raise a {fmt_bb(self.amount_bb)} BB"
        else:
            t = f"{self.verb.capitalize()} {fmt_bb(self.amount_bb)} BB"
            if self.pct_pot is not None:
                t += f" ({self.pct_pot}%)"
        return t + (" ALL-IN" if self.allin else "")


@dataclass
class Street:
    name: str                       # PREFLOP, FLOP, TURN, RIVER
    board: list[str]                # board completo en esa calle
    pot_bb: float                   # bote al empezar la calle
    actions: list[Action] = field(default_factory=list)


@dataclass
class Showdown:
    pos: str
    hero: bool
    cards: list[str]
    description: str = ""


@dataclass
class Replay:
    sala: str
    stake: str
    mesa: str                       # "Zoom 6-max", "6-max", "9-max"
    bb: float
    players: list[Player]           # ordenados por asiento
    streets: list[Street]
    shows: list[Showdown]
    winners: list[tuple[str, bool, float]]   # (posición, es hero, BB ganadas)
    pot_bb: float                   # bote final

    @property
    def hero(self) -> Player | None:
        return next((p for p in self.players if p.hero), None)

    @property
    def board(self) -> list[str]:
        return self.streets[-1].board if self.streets else []


def parse(history: str) -> Replay:
    lines = [l.strip() for l in history.splitlines() if l.strip()]
    m = hh_parser._BLINDS.search(lines[0]) if lines else None
    if not m:
        raise ValueError("No se reconocen las ciegas en el historial")
    info = hh_parser.parse(history)
    bb = _num(m.group(2))
    pos = hh_parser.positions(history)

    players: dict[str, Player] = {}
    for l in lines:
        if l.startswith(("*** HOLE", "*** PRE-FLOP", "Dealt to")):
            break
        sm = _SEAT.match(l)
        if sm and sm.group(2) in pos:
            stack = re.search(r"[\d,]+(?:\.\d+)?", sm.group(3))
            players[sm.group(2)] = Player(sm.group(2), int(sm.group(1)), pos[sm.group(2)],
                                          _num(stack.group()) / bb if stack else 0.0,
                                          sm.group(2) == info.hero)

    def who(name: str) -> tuple[str, bool]:
        p = players.get(name)
        return (p.pos, p.hero) if p else ("?", False)

    streets = [Street("PREFLOP", [], 0.0)]
    put: dict[str, float] = {}       # puesto por cada jugador en la calle actual (en fichas)
    remaining = {n: p.stack_bb * bb for n, p in players.items()}
    pot_prev = 0.0                   # bote de calles anteriores (en fichas)
    shows: list[Showdown] = []
    winners: list[tuple[str, bool, float]] = []

    def add(name: str, total: float) -> bool:
        """Deja lo puesto en la calle en `total`; True si el jugador queda all-in."""
        delta = total - put.get(name, 0.0)
        remaining[name] -= delta
        players[name].invested_bb += delta / bb
        put[name] = total
        return remaining[name] <= 1e-9

    by_seat = {p.seat: p for p in players.values()}
    in_summary = False
    for l in lines:
        if l.startswith("*** SUMMARY"):
            in_summary = True
            continue
        if in_summary:
            # Cartas que se tiran en el showdown: solo aparecen en el resumen
            if (mk := _MUCKED.match(l)) and (p := by_seat.get(int(mk.group(1)))) and not p.cards:
                p.cards = mk.group(2).split()
                shows.append(Showdown(p.pos, p.hero, p.cards, "muck"))
            continue
        if d := _DEALT.match(l):
            if d.group(1) in players:
                players[d.group(1)].cards = d.group(2).split()
        elif s := _STREET.match(l):
            pot_prev += sum(put.values())
            put = {}
            board = [c for grp in _CARDS.findall(s.group(2)) for c in grp.split()]
            streets.append(Street(s.group(1), board, pot_prev / bb))
        elif p := _POST.match(l):
            if p.group(1) in players:
                add(p.group(1), put.get(p.group(1), 0.0) + _num(p.group(2)))
        elif u := _UNCALLED.match(l):
            n = u.group(2).strip()
            put[n] = put.get(n, 0.0) - _num(u.group(1))
            if n in players:
                players[n].invested_bb -= _num(u.group(1)) / bb
                remaining[n] += _num(u.group(1))
        elif sh := _SHOWS.match(l):
            ps, ph = who(sh.group(1))
            shows.append(Showdown(ps, ph, sh.group(2).split(), sh.group(3) or ""))
            if sh.group(1) in players:
                players[sh.group(1)].cards = sh.group(2).split()
        elif c := _COLLECTED.match(l):
            ps, ph = who(c.group(1))
            winners.append((ps, ph, _num(c.group(2)) / bb))
        elif a := _ACTION.match(l):
            name, verb = a.group(1), a.group(2)
            if name not in players:
                continue
            ps, ph = who(name)
            allin_txt = "all-in" in l.lower()
            if verb == "folds":
                act = Action(ps, "fold", hero=ph)
                players[name].folded = True
            elif verb == "checks":
                act = Action(ps, "check", hero=ph)
            elif verb == "calls":
                amt = _num(a.group(3))
                act = Action(ps, "call", amt / bb, hero=ph)
                act.allin = add(name, put.get(name, 0.0) + amt) or allin_txt
            elif verb == "bets":
                pot_now = pot_prev + sum(put.values())
                amt = _num(a.group(3))
                act = Action(ps, "bet", amt / bb, hero=ph,
                             pct_pot=round(100 * amt / pot_now) if pot_now else None)
                act.allin = add(name, amt) or allin_txt
            else:
                to = _num(a.group(4)) or _num(a.group(3))
                act = Action(ps, "raise", to / bb, hero=ph)
                act.allin = add(name, to) or allin_txt
            streets[-1].actions.append(act)

    return Replay(
        sala=info.sala,
        stake=info.nivel_stake,
        mesa=("Zoom " if info.modalidad == "Zoom" else "") + f"{info.max_jugadores}-max",
        bb=bb,
        players=sorted(players.values(), key=lambda p: p.seat),
        streets=streets,
        shows=shows,
        winners=winners,
        pot_bb=(pot_prev + sum(put.values())) / bb,
    )
