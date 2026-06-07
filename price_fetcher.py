"""
price_fetcher.py — Fetch gold/coin prices from dedicated sources.

gold_18k:
  1. @abshdhbot     — sends command, parses reply
  2. @NaghdP        — scans recent messages, reads "گرم: 18,283,392" lines

coin_quarter, coin_half, coin_today:
  1. @navasanchannel — scans recent messages for price list

All sources are independent — gold and coins are fetched separately.
"""
import asyncio
import logging
import re
from typing import Optional

from telethon import TelegramClient

from core.config import (
    TELEGRAM_API_ID, TELEGRAM_API_HASH, SESSION_FILE, SOURCE_BOT, PROXY_URL,
)

logger = logging.getLogger(__name__)

NAVASAN_CHANNEL = "navasanchannel"
NAGHDP_CHANNEL  = "NaghdP"
SCAN_LIMIT      = 20

NEEDED = {"gold_18k", "coin_quarter", "coin_half", "coin_today"}


def _norm(t: str) -> str:
    return re.sub(
        r"[^\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF\d]", "", t
    )


# ═════════════════════════════════════════════════════════════════════════════
# Public
# ═════════════════════════════════════════════════════════════════════════════

async def fetch_prices() -> dict[str, str]:
    """
    Fetch all 4 prices using dedicated sources per price type.
    Returns {"gold_18k": "18304000", "coin_quarter": "53000000", ...}
    """
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        logger.error("❌ Telegram credentials not set in .env")
        return {}

    # Parse proxy for Telethon: socks5://127.0.0.1:10808 → (socks.SOCKS5, '127.0.0.1', 10808)
    proxy = None
    if PROXY_URL:
        import socks, re as _re
        m = _re.match(r'socks5://([^:]+):(\d+)', PROXY_URL)
        if m:
            proxy = (socks.SOCKS5, m.group(1), int(m.group(2)))

    client = TelegramClient(str(SESSION_FILE), TELEGRAM_API_ID, TELEGRAM_API_HASH,
                            proxy=proxy)

    try:
        await client.connect()
        if not await client.is_user_authorized():
            logger.error("❌ Session not authorised. Run: python authenticate.py")
            await client.disconnect()
            return {}

        prices: dict[str, str] = {}

        # ── GOLD 18K ──────────────────────────────────────────────────────────
        # Source 1: @abshdhbot
        logger.info(f"📡 gold_18k: trying @{SOURCE_BOT}...")
        gold = await _gold_from_abshdhbot(client)
        if gold:
            prices["gold_18k"] = gold
            logger.info(f"  ✅ gold_18k from @{SOURCE_BOT}: {_fmt(gold)}")
        else:
            # Source 2: @NaghdP
            logger.info(f"  ⚠️  @{SOURCE_BOT} failed — trying @{NAGHDP_CHANNEL}...")
            gold = await _gold_from_naghdp(client)
            if gold:
                prices["gold_18k"] = gold
                logger.info(f"  ✅ gold_18k from @{NAGHDP_CHANNEL}: {_fmt(gold)}")
            else:
                logger.error("  ❌ gold_18k: all sources failed")

        # ── COINS ─────────────────────────────────────────────────────────────
        # Source 1: @navasanchannel
        logger.info(f"📡 coins: trying @{NAVASAN_CHANNEL}...")
        coins = await _coins_from_navasan(client)
        prices.update(coins)
        if coins:
            for k, v in coins.items():
                logger.info(f"  ✅ {k} from @{NAVASAN_CHANNEL}: {_fmt(v)}")
        else:
            logger.error(f"  ❌ coins: @{NAVASAN_CHANNEL} failed — no fallback configured")

        await client.disconnect()
        return prices

    except Exception as exc:
        logger.error(f"❌ fetch_prices failed: {exc}")
        try:
            await client.disconnect()
        except Exception:
            pass
        return {}


# ═════════════════════════════════════════════════════════════════════════════
# Gold sources
# ═════════════════════════════════════════════════════════════════════════════

async def _gold_from_abshdhbot(client: TelegramClient) -> Optional[str]:
    """
    Send command to @abshdhbot, parse گرم‌طلا‌ی‌۱۸عیارنقدی from reply.
    Returns raw digit string or None.
    """
    try:
        await client.send_message(SOURCE_BOT, "مشاهده تمامی نرخ ها")
        await asyncio.sleep(7)

        messages = await client.get_messages(SOURCE_BOT, limit=1)
        if not messages or not messages[0].message:
            return None

        for line in messages[0].message.splitlines():
            if ":" not in line:
                continue
            raw_key, _, raw_val = line.partition(":")
            norm_key = _norm(raw_key)
            # Match 18k gold label
            if _norm("گرمطلای۱۸عیارنقدی") in norm_key or _norm("گرمطلای18عیارنقدی") in norm_key:
                num = re.search(r"[\d,]+", raw_val)
                if num:
                    return num.group().replace(",", "")
        return None

    except Exception as exc:
        logger.warning(f"@{SOURCE_BOT} error: {exc}")
        return None


async def _gold_from_naghdp(client: TelegramClient) -> Optional[str]:
    """
    Scan @NaghdP for lines like:
        گرم: 18,283,392
    Takes the most recent one that has a valid gold price.
    """
    try:
        messages = await client.get_messages(NAGHDP_CHANNEL, limit=SCAN_LIMIT)
    except Exception as exc:
        logger.warning(f"@{NAGHDP_CHANNEL} error: {exc}")
        return None

    for msg in messages:
        if not msg.message:
            continue
        for line in msg.message.splitlines():
            line = line.strip()
            # Format: "گرم: 18,283,392"
            if line.startswith("گرم:") or line.startswith("گرم :"):
                num = re.search(r"[\d,]+", line.split(":", 1)[1])
                if num:
                    val = num.group().replace(",", "")
                    # Sanity check — 18k gold per gram should be 10M–30M range
                    if 10_000_000 <= int(val) <= 30_000_000:
                        return val

    return None


# ═════════════════════════════════════════════════════════════════════════════
# Coin source
# ═════════════════════════════════════════════════════════════════════════════

NAVASAN_KEY_MAP = {
    _norm("سکه امامی"):            "coin_today",
    _norm("سکه تمامی"):            "coin_today",
    _norm("نیم سکه"):              "coin_half",
    _norm("ربع سکه"):              "coin_quarter",
}

NAVASAN_EXCLUDE = {
    _norm("آبشده"),
    _norm("مثقال"),
    _norm("گرمی"),
    _norm("بهار"),    # سکه بهار آزادی — different coin, skip
}


async def _coins_from_navasan(client: TelegramClient) -> dict[str, str]:
    """
    Scan @navasanchannel for a message with coin prices.
    Returns {"coin_today": "183000000", "coin_half": "93500000", ...}
    """
    try:
        messages = await client.get_messages(NAVASAN_CHANNEL, limit=SCAN_LIMIT)
    except Exception as exc:
        logger.warning(f"@{NAVASAN_CHANNEL} error: {exc}")
        return {}

    for msg in messages:
        if not msg.message:
            continue
        text = msg.message
        if "سکه" not in text:
            continue

        coins = _parse_navasan_coins(text)
        if len(coins) >= 2:   # got at least some coins
            return coins

    return {}


def _parse_navasan_coins(text: str) -> dict[str, str]:
    coins: dict[str, str] = {}

    for line in text.splitlines():
        line = line.strip()
        if ":" not in line:
            continue

        raw_key, _, raw_val = line.partition(":")
        norm_key = _norm(raw_key)

        # Skip excluded labels
        if any(excl in norm_key for excl in NAVASAN_EXCLUDE):
            continue

        internal_key = None
        for nav_norm, ikey in NAVASAN_KEY_MAP.items():
            if nav_norm in norm_key:
                internal_key = ikey
                break

        if not internal_key:
            continue

        num = re.search(r"[\d,]+", raw_val)
        if num:
            coins[internal_key] = num.group().replace(",", "")

    return coins


# ═════════════════════════════════════════════════════════════════════════════
# Helper
# ═════════════════════════════════════════════════════════════════════════════

def _fmt(val: str) -> str:
    try:
        return f"{int(val.replace(',','')):,}"
    except Exception:
        return val


# ═════════════════════════════════════════════════════════════════════════════
# Currency fetcher — انس, دلار, یورو, درهم
# ═════════════════════════════════════════════════════════════════════════════

async def fetch_currency_prices() -> dict[str, str]:
    """
    Fetch currency prices for the currency template.

    ounce  → @abshdhbot  (انس‌طلای‌جهانی)
    dirham → @abshdhbot  (درهم‌دبی)
    dollar → @navasanchannel (دلار آمریکا فروش)
    euro   → @navasanchannel (یورو فروش)

    Returns {"ounce": "4327.76", "dollar": "175300",
             "euro": "202000",   "dirham": "47470"}
    """
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        logger.error("❌ Telegram credentials not set in .env")
        return {}

    proxy = None
    if PROXY_URL:
        import socks, re as _re
        m = _re.match(r'socks5://([^:]+):(\d+)', PROXY_URL)
        if m:
            proxy = (socks.SOCKS5, m.group(1), int(m.group(2)))

    client = TelegramClient(str(SESSION_FILE), TELEGRAM_API_ID, TELEGRAM_API_HASH,
                            proxy=proxy)

    try:
        await client.connect()
        if not await client.is_user_authorized():
            logger.error("❌ Session not authorised. Run: python authenticate.py")
            await client.disconnect()
            return {}

        prices: dict[str, str] = {}

        # ── ounce + dirham from @abshdhbot ────────────────────────────────────
        logger.info(f"📡 currency: ounce+dirham from @{SOURCE_BOT}...")
        await client.send_message(SOURCE_BOT, "مشاهده تمامی نرخ ها")
        await asyncio.sleep(7)

        messages = await client.get_messages(SOURCE_BOT, limit=1)
        if messages and messages[0].message:
            for line in messages[0].message.splitlines():
                if ":" not in line:
                    continue
                raw_key, _, raw_val = line.partition(":")
                norm_key = _norm(raw_key)

                if _norm("انسطلایجهانی") in norm_key or _norm("انس") in norm_key:
                    num = re.search(r"[\d,]+\.?\d*", raw_val)
                    if num:
                        prices["ounce"] = num.group().replace(",", "")
                        logger.info(f"  ✅ ounce: {prices['ounce']}")

                elif _norm("درهمدبی") in norm_key or _norm("درهم") in norm_key:
                    num = re.search(r"[\d,]+", raw_val)
                    if num:
                        prices["dirham"] = num.group().replace(",", "")
                        logger.info(f"  ✅ dirham: {prices['dirham']}")

        # ── dollar + euro from @navasanchannel ────────────────────────────────
        logger.info(f"📡 currency: dollar+euro from @{NAVASAN_CHANNEL}...")
        nav_messages = await client.get_messages(NAVASAN_CHANNEL, limit=SCAN_LIMIT)

        for msg in nav_messages:
            if not msg.message:
                continue
            text = msg.message
            if "دلار" not in text and "یورو" not in text:
                continue

            for line in text.splitlines():
                line = line.strip()
                if ":" not in line:
                    continue
                raw_key, _, raw_val = line.partition(":")
                norm_key = _norm(raw_key)

                # Dollar sell rate
                if (_norm("دلارآمریکافروش") in norm_key or
                        (_norm("دلارآمریکا") in norm_key and _norm("فروش") in norm_key)):
                    num = re.search(r"[\d,]+", raw_val)
                    if num and "dollar" not in prices:
                        prices["dollar"] = num.group().replace(",", "")
                        logger.info(f"  ✅ dollar: {prices['dollar']}")

                # Euro sell rate
                elif (_norm("یوروفروش") in norm_key or
                      (_norm("یورو") in norm_key and _norm("فروش") in norm_key)):
                    num = re.search(r"[\d,]+", raw_val)
                    if num and "euro" not in prices:
                        prices["euro"] = num.group().replace(",", "")
                        logger.info(f"  ✅ euro: {prices['euro']}")

            if "dollar" in prices and "euro" in prices:
                break

        await client.disconnect()
        return prices

    except Exception as exc:
        logger.error(f"❌ fetch_currency_prices failed: {exc}")
        try:
            await client.disconnect()
        except Exception:
            pass
        return {}