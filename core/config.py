"""
core/config.py — All settings loaded from .env
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SESSION_DIR = DATA_DIR / "session"

TEMPLATE_EMPTY_PATH = DATA_DIR / "templates" / \
    "backgrounds" / "template_empty_2.png"
FONTS_DIR = DATA_DIR / "templates" / "fonts"
OUTPUT_DIR = DATA_DIR / "templates" / "output"
SESSION_FILE = SESSION_DIR / "telegram_session"

for _d in [DATA_DIR, SESSION_DIR, FONTS_DIR, OUTPUT_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

# ── Telegram Bot (BotFather token) ────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# ── Telegram Userbot (to fetch prices from @abshdhbot) ───────────────────────
TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")
TELEGRAM_PHONE = os.getenv("TELEGRAM_PHONE", "")

# ── Price source bot ──────────────────────────────────────────────────────────
SOURCE_BOT = os.getenv("SOURCE_BOT", "abshdhbot").lstrip("@")

# ── Proxy (for Telegram access from Iran) ────────────────────────────────────
PROXY_URL = os.getenv("PROXY_URL", "")

# ── Template geometry (941×1672 px) ───────────────────────────────────────────
PRICE_BOXES = [
    (754,  404, 919),   # طلای ۱۸ عیار
    (947,  408, 922),   # ربع سکه
    (1139, 408, 903),   # نیم سکه
    (1330, 405, 922),   # سکه تمام امامی
]

ROW_KEYS = [
    "gold_18k",
    "coin_quarter",
    "coin_half",
    "coin_today",
]

FONT_URLS = {
    "Roboto-Bold.ttf": (
        "https://github.com/googlefonts/roboto/raw/main/"
        "src/hinted/Roboto-Bold.ttf"
    ),
    "Roboto-Regular.ttf": (
        "https://github.com/googlefonts/roboto/raw/main/"
        "src/hinted/Roboto-Regular.ttf"
    ),
}

PRICE_TEXT_COLOR = (25, 15, 5)
