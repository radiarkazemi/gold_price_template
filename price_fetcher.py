"""
price_fetcher.py — Fetch the 4 gold prices needed for the template.

Source: @abshdhbot — sends command, parses reply.

Price mapping (verified from debug output):
  سکه‌نقدی تحویل امروز  → coin_today    = سکه تمام امامی (full coin)
  سکه‌نقدی حواله فردا   → coin_tomorrow  (fallback)
  نیم‌سکه               → coin_half
  ربع‌سکه               → coin_quarter
  گرم‌طلا‌ی‌۱۸عیارنقدی  → gold_18k
"""
import asyncio
import logging
import re
from typing import Optional

from telethon import TelegramClient

from core.config import (
    TELEGRAM_API_ID, TELEGRAM_API_HASH, SESSION_FILE, SOURCE_BOT,
)

logger = logging.getLogger(__name__)

# Strip everything except Persian/Arabic letters + digits for key matching


def _norm(text: str) -> str:
    return re.sub(
        r"[^\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF\d]",
        "", text
    )


# Normalised Farsi label → internal key
# Verified against actual bot output from debug session
KEY_MAP = {
    _norm("گرم‌طلا‌ی‌۱۸عیارنقدی"):    "gold_18k",
    _norm("ربع‌سکه"):                   "coin_quarter",
    _norm("نیم‌سکه"):                   "coin_half",
    _norm("سکه‌نقدی تحویل امروز"):      "coin_today",
    _norm("سکه‌نقدی حواله فردا"):       "coin_tomorrow",
}


async def fetch_prices() -> dict[str, str]:
    """
    Connect to Telegram, fetch prices from @abshdhbot.
    Returns {"gold_18k": "18260729", "coin_quarter": "52000000", ...}
    Returns empty dict on failure.
    """
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        logger.error("❌ TELEGRAM_API_ID/HASH not set in .env")
        return {}

    client = TelegramClient(
        str(SESSION_FILE), TELEGRAM_API_ID, TELEGRAM_API_HASH)

    try:
        await client.connect()

        if not await client.is_user_authorized():
            logger.error(
                "❌ Session not authorised. Run: python authenticate.py")
            await client.disconnect()
            return {}

        logger.info(f"📡 Sending price request to @{SOURCE_BOT}...")
        await client.send_message(SOURCE_BOT, "مشاهده تمامی نرخ ها")
        await asyncio.sleep(7)

        messages = await client.get_messages(SOURCE_BOT, limit=1)
        if not messages or not messages[0].message:
            logger.warning("⚠️  No reply from source bot")
            await client.disconnect()
            return {}

        prices = _parse(messages[0].message)
        logger.info(f"✅ Prices fetched: {list(prices.keys())}")

        await client.disconnect()
        return prices

    except Exception as exc:
        logger.error(f"❌ fetch_prices failed: {exc}")
        try:
            await client.disconnect()
        except Exception:
            pass
        return {}


def _parse(text: str) -> dict[str, str]:
    """Parse bot reply → {internal_key: value_string}"""
    prices: dict[str, str] = {}

    for line in text.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        if any(s in line for s in ("لیست تمامی", "Time", "@")):
            continue

        raw_key, _, raw_value = line.partition(":")
        norm_key = _norm(raw_key)
        if not norm_key:
            continue

        internal_key = KEY_MAP.get(norm_key)
        if not internal_key:
            continue

        num = re.search(r"[\d,]+\.?\d*", raw_value)
        if num:
            prices[internal_key] = num.group().replace(",", "")

    # Promote coin_tomorrow → coin_today if coin_today missing
    if "coin_today" not in prices and "coin_tomorrow" in prices:
        prices["coin_today"] = prices.pop("coin_tomorrow")
    # Remove coin_tomorrow from final dict — template only uses coin_today
    prices.pop("coin_tomorrow", None)

    return prices
