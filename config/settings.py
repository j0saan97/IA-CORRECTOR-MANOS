"""Lee .env, define rutas y la lista de SPOTS (= carpetas = categorías = tags de PT4)."""
import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


SPOTS = [
    "3BetPots", "BlindWar", "DudaSize", "ErrorGrave",
    "ManosTopValue", "OOP", "Review", "vsRECRE",
    "4BetPots", "MultiwayPots",
]

# --- Rutas ---
HAND_REVIEW_DIR = Path(_env("HAND_REVIEW_DIR", "G:/Mi unidad/Hand_Review"))
TESSERACT_CMD = _env("TESSERACT_CMD", "C:/Program Files/Tesseract-OCR/tesseract.exe")
LOG_DIR = BASE_DIR / "logs"
STATE_DB = BASE_DIR / "state.db"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}

# --- PostgreSQL de PT4 ---
PT4_DB = {
    "host": _env("PT4_DB_HOST", "localhost"),
    "port": int(_env("PT4_DB_PORT", "5432")),
    "dbname": _env("PT4_DB_NAME"),
    "user": _env("PT4_DB_USER", "postgres"),
    "password": _env("PT4_DB_PASSWORD"),
}
PT4_HAND_ENUM_TYPE = _env("PT4_HAND_ENUM_TYPE", "H")

# --- Reglas de subida ---
# Manos jugadas antes de esta fecha no se suben nunca (inicio con el coach).
FECHA_MINIMA = date.fromisoformat(_env("FECHA_MINIMA", "2026-11-22"))

# --- Subida desde las etiquetas de PT4, sin captura (Fase 6) ---
PT4_AUTO = _env("PT4_AUTO", "0") == "1"             # 1 = el modo vigilancia también mira PT4
PT4_POLL_SECONDS = int(_env("PT4_POLL_SECONDS", "60"))
# Etiquetas de PT4 que se suben (por defecto todos los spots). Ej.: PT4_ETIQUETAS=OOP,3BetPots
PT4_ETIQUETAS = [t.strip() for t in _env("PT4_ETIQUETAS").split(",") if t.strip()] or list(SPOTS)
GENERATED_DIR = BASE_DIR / "imagenes_generadas"     # PNG dibujados desde el historial

# --- Subida ---
API_UPLOAD_URL = _env("API_UPLOAD_URL")
API_TOKEN = _env("API_TOKEN")

# --- Valores de la mano en la web ---
HERO_ALIAS = _env("HERO_ALIAS")                      # nick en la web (users_hand_review)
DEFAULT_TIPO_RIVAL = _env("DEFAULT_TIPO_RIVAL", "Desconocido (Default)")
MODALIDAD = "NoLimitHoldem"
VARIEDAD = "CASH_GAME"

# Spot (carpeta) -> id de la tabla categorias de la web
SPOT_CATEGORIAS = {
    "ErrorGrave": 1,
    "ManosTopValue": 2,
    "3BetPots": 5,
    "vsRECRE": 6,
    "DudaSize": 8,
    "BlindWar": 10,
    "OOP": 11,
    "Review": 12,
    "4BetPots": 13,
    "MultiwayPots": 14,
}
