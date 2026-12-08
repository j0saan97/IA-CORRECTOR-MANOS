"""SQLite (state.db) con las capturas ya procesadas, para no repetir.

status: 'ok' (subida), 'sin_nota' (esperando a que se escriba la nota en PT4) o 'error'.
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
    return conn


def status(path: Path) -> str | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT status FROM processed WHERE path = ?", (str(path),)
        ).fetchone()
    return row[0] if row else None


def is_processed(path: Path) -> bool:
    return status(path) == "ok"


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
