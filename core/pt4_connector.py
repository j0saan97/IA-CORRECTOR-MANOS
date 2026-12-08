"""Busca la mano en PT4 (PostgreSQL) por hand_no: historial, nota y tags. Solo lectura."""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone

import psycopg2

from config import settings
from core.note_parser import note_to_text


class HandNotInPT4(Exception):
    pass


@dataclass
class PT4Hand:
    id_hand: int
    hand_no: str
    sala: str
    fecha: datetime
    history: str
    nota: str
    tags: list[str] = field(default_factory=list)


def connect():
    conn = psycopg2.connect(**settings.PT4_DB, connect_timeout=5)
    conn.set_session(readonly=True, autocommit=True)
    return conn


def get_hand(hand_no: str) -> PT4Hand:
    enum = settings.PT4_HAND_ENUM_TYPE
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT s.id_hand, s.date_played, ls.site_name
                 FROM cash_hand_summary s
                 JOIN lookup_sites ls ON ls.id_site = s.id_site
                WHERE s.hand_no = %s""",
            (hand_no,),
        )
        row = cur.fetchone()
        if not row:
            raise HandNotInPT4(
                f"La mano {hand_no} no está en la base de PT4 '{settings.PT4_DB['dbname']}'."
            )
        id_hand, fecha, sala = row
        # PT4 guarda date_played en UTC: pasarlo a la hora local del PC
        fecha = fecha.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)

        cur.execute("SELECT history FROM cash_hand_histories WHERE id_hand = %s", (id_hand,))
        hh = cur.fetchone()
        history = hh[0] if hh else ""

        cur.execute(
            """SELECT note FROM notes
                WHERE id_x = %s AND enum_type = %s AND NOT flg_tournament
                ORDER BY date_note""",
            (id_hand, enum),
        )
        nota = "\n".join(t for t in (note_to_text(r[0]) for r in cur.fetchall()) if t)

        cur.execute(
            """SELECT lt.tag FROM tags t
                 JOIN lookup_tags lt ON lt.id_tag = t.id_tag
                WHERE t.id_x = %s AND t.enum_type = %s AND NOT t.flg_tournament
                ORDER BY lt.tag""",
            (id_hand, enum),
        )
        tags = [r[0] for r in cur.fetchall()]

    return PT4Hand(id_hand, hand_no, sala, fecha, history, nota, tags)


def tagged_hands(tags: list[str], desde: date) -> list[tuple[str, str]]:
    """Parejas (hand_no, etiqueta) de manos de cash con alguna de esas etiquetas, jugadas
    desde `desde` (fecha local), de la más antigua a la más reciente."""
    if not tags:
        return []
    # date_played está en UTC: la medianoche local de `desde`, pasada a UTC
    desde_utc = datetime.combine(desde, time()).astimezone(timezone.utc).replace(tzinfo=None)
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT s.hand_no, lt.tag
                 FROM tags t
                 JOIN lookup_tags lt ON lt.id_tag = t.id_tag
                 JOIN cash_hand_summary s ON s.id_hand = t.id_x
                WHERE t.enum_type = %s AND NOT t.flg_tournament
                  AND lt.tag = ANY(%s) AND s.date_played >= %s
                ORDER BY s.date_played, lt.tag""",
            (settings.PT4_HAND_ENUM_TYPE, list(tags), desde_utc),
        )
        return [(str(h), t) for h, t in cur.fetchall()]


def notes_for(hand_nos: list[str]) -> dict[str, str]:
    """Nota de PT4 (texto) de cada mano, en una sola consulta. Manos sin nota: ''."""
    out = {str(h): "" for h in hand_nos}
    if not out:
        return out
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT s.hand_no, n.note
                 FROM cash_hand_summary s
                 JOIN notes n ON n.id_x = s.id_hand AND n.enum_type = %s AND NOT n.flg_tournament
                WHERE s.hand_no = ANY(%s)
                ORDER BY s.hand_no, n.date_note""",
            (settings.PT4_HAND_ENUM_TYPE, list(out)),
        )
        parts: dict[str, list[str]] = {}
        for h, note in cur.fetchall():
            t = note_to_text(note)
            if t:
                parts.setdefault(str(h), []).append(t)
    out.update({h: "\n".join(p) for h, p in parts.items()})
    return out


def check() -> str:
    """Comprueba conexión y tablas. Devuelve un resumen o lanza excepción."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*), max(date_played) FROM cash_hand_summary")
        n, last = cur.fetchone()
        cur.execute("SELECT 1 FROM cash_hand_histories LIMIT 1")
        cur.execute("SELECT count(*) FROM notes WHERE enum_type = %s", (settings.PT4_HAND_ENUM_TYPE,))
        notas = cur.fetchone()[0]
    return f"{settings.PT4_DB['dbname']}: {n} manos, última {last:%d/%m/%Y}, {notas} notas de mano"
