"""SQLite (state.db) con las capturas ya procesadas, para no repetir.

Tabla processed (modo carpetas), status: 'ok' (subida), 'sin_nota' (esperando a que se
escriba la nota en PT4), 'descartada' (jugada antes de FECHA_MINIMA) o 'error'.
Tabla pt4 (subida desde etiquetas de PT4), una fila por pareja mano/etiqueta, status:
'ok', 'sin_nota', 'descartada', 'carpeta' (la mano ya va por el modo carpetas) o 'error'.
"""
import sqlite3
from datetime import datetime
from pathlib import Path

from config import settings


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.STATE_DB)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS processed (
               path TEXT PRIMARY KEY,
               hand_no TEXT,
               status TEXT,
               message TEXT,
               processed_at TEXT)"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS pt4 (
               hand_no TEXT,
               tag TEXT,
               status TEXT,
               message TEXT,
               processed_at TEXT,
               PRIMARY KEY (hand_no, tag))"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS correcciones (
               hand_no TEXT PRIMARY KEY,
               enviada TEXT,
               sent_at TEXT)"""
    )
    return conn


def status(path: Path) -> str | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT status FROM processed WHERE path = ?", (str(path),)
        ).fetchone()
    return row[0] if row else None


def is_processed(path: Path) -> bool:
    """Ya no hay que hacer nada con la captura: subida o descartada por fecha."""
    return status(path) in ("ok", "descartada")


def folder_hand_nos() -> set[str]:
    """Manos que han pasado por el modo carpetas (en cualquier estado)."""
    with _conn() as conn:
        rows = conn.execute("SELECT hand_no FROM processed WHERE hand_no IS NOT NULL").fetchall()
    return {r[0] for r in rows}


def uploaded_hand_nos() -> set[str]:
    """Manos que están en la web (subidas por cualquiera de los dos modos)."""
    with _conn() as conn:
        rows = conn.execute(
            """SELECT hand_no FROM processed WHERE status = 'ok' AND hand_no IS NOT NULL
               UNION SELECT hand_no FROM pt4 WHERE status = 'ok'""").fetchall()
    return {r[0] for r in rows}


def correccion_get(hand_no: str) -> str | None:
    """Última corrección enviada a la web para esa mano (None = no consta)."""
    with _conn() as conn:
        row = conn.execute("SELECT enviada FROM correcciones WHERE hand_no = ?", (hand_no,)).fetchone()
    return row[0] if row else None


def correccion_mark(hand_no: str, enviada: str) -> None:
    with _conn() as conn:
        conn.execute("INSERT OR REPLACE INTO correcciones VALUES (?, ?, ?)",
                     (hand_no, enviada, datetime.now().isoformat(timespec="seconds")))


def pt4_get(hand_no: str, tag: str) -> tuple[str, str] | None:
    """(status, message) de una pareja mano/etiqueta, o None si nunca se ha mirado."""
    with _conn() as conn:
        row = conn.execute("SELECT status, message FROM pt4 WHERE hand_no = ? AND tag = ?",
                           (hand_no, tag)).fetchone()
    return (row[0], row[1]) if row else None


def pt4_mark(hand_no: str, tag: str, status: str, message: str = "") -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pt4 VALUES (?, ?, ?, ?, ?)",
            (hand_no, tag, status, message, datetime.now().isoformat(timespec="seconds")),
        )


def waiting_for_note() -> list[tuple[Path, str]]:
    """Capturas cuya mano aún no tenía nota en PT4: (ruta, hand_no)."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT path, hand_no FROM processed WHERE status = 'sin_nota' ORDER BY processed_at"
        ).fetchall()
    return [(Path(p), h) for p, h in rows]


def forget(path: Path) -> None:
    """Quita la fila de una ruta (p. ej. la captura ya se movió a _archivo)."""
    with _conn() as conn:
        conn.execute("DELETE FROM processed WHERE path = ?", (str(path),))


def mark(path: Path, hand_no: str | None, status: str, message: str = "") -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO processed VALUES (?, ?, ?, ?, ?)",
            (str(path), hand_no, status, message, datetime.now().isoformat(timespec="seconds")),
        )
