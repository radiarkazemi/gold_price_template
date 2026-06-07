"""
bot.py — Gold Price Template Bot
"""
import asyncio
import logging
import os
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
for _lib in ("httpx", "telegram", "telethon"):
    logging.getLogger(_lib).setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

from dotenv import load_dotenv
load_dotenv()

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    ContextTypes, AIORateLimiter
)
from telegram.request import HTTPXRequest

from core.config import BOT_TOKEN, PROXY_URL
from price_fetcher import fetch_prices, fetch_currency_prices
from currency_filler import fill_currency_template
from template_filler import fill_template


# ═════════════════════════════════════════════════════════════════════════════
# /start
# ═════════════════════════════════════════════════════════════════════════════

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📸 ساخت تصویر قیمت طلا",    callback_data="generate")],
        [InlineKeyboardButton("💱 ساخت تصویر نرخ ارز",     callback_data="currency")],
    ])
    await update.message.reply_text(
        "🥇 *Gold Price Story Generator*\n\n"
        "دکمه زیر را بزنید تا قیمت‌های لحظه‌ای دریافت و تصویر ساخته شود:",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


# ═════════════════════════════════════════════════════════════════════════════
# Button: generate
# ═════════════════════════════════════════════════════════════════════════════

async def btn_generate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id

    # Send progress message
    msg = await context.bot.send_message(chat_id, "⏳ در حال دریافت قیمت‌های لحظه‌ای...")

    # ── Fetch live prices ─────────────────────────────────────────────────────
    prices = await fetch_prices()

    if not prices:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg.message_id,
            text="❌ دریافت قیمت ناموفق بود.\nلطفاً چند ثانیه صبر کنید و دوباره امتحان کنید.",
        )
        return

    # ── Show prices ───────────────────────────────────────────────────────────
    KEY_LABELS = {
        "gold_18k":     "طلای ۱۸ عیار",
        "coin_quarter": "ربع سکه",
        "coin_half":    "نیم سکه",
        "coin_today":   "سکه تمام امامی",
    }

    def _fmt(v):
        try:
            return f"{int(str(v).replace(',', '')):,}"
        except Exception:
            return str(v)

    price_lines = "\n".join(
        f"  {KEY_LABELS.get(k, k)}: {_fmt(v)}"
        for k, v in prices.items()
        if k in KEY_LABELS
    )
    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=msg.message_id,
        text=f"✅ قیمت‌ها دریافت شد:\n{price_lines}\n\n🎨 در حال ساخت تصویر...",
    )

    # ── Generate image ────────────────────────────────────────────────────────
    loop = asyncio.get_event_loop()
    path = await loop.run_in_executor(None, lambda: fill_template(prices))

    if not path:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=msg.message_id,
            text="❌ خطا در ساخت تصویر. لاگ را بررسی کنید.",
        )
        return

    # ── Send image ────────────────────────────────────────────────────────────
    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=msg.message_id,
        text="📤 در حال ارسال تصویر...",
    )

    with open(str(path), "rb") as photo_file:
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo_file,
            caption="💰 قیمت‌های لحظه‌ای طلا و سکه\n📲 آماده آپلود در اینستاگرام",
            read_timeout=120,
            write_timeout=120,
            connect_timeout=60,
        )

    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=msg.message_id,
        text="✅ تصویر ارسال شد — آن را ذخیره کنید و در اینستاگرام آپلود کنید.",
    )

    logger.info(f"✅ Template sent to chat {chat_id}")


# ═════════════════════════════════════════════════════════════════════════════
# Button: currency template
# ═════════════════════════════════════════════════════════════════════════════

async def btn_currency(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id
    msg = await context.bot.send_message(chat_id, "⏳ در حال دریافت نرخ ارز...")

    prices = await fetch_currency_prices()

    if not prices:
        await context.bot.edit_message_text(
            chat_id=chat_id, message_id=msg.message_id,
            text="❌ دریافت نرخ ارز ناموفق بود. دوباره امتحان کنید."
        )
        return

    KEY_LABELS = {
        "ounce":  "انس جهانی ($)",
        "dollar": "دلار (تومان)",
        "euro":   "یورو (تومان)",
        "dirham": "درهم (تومان)",
    }
    def _fmt(v):
        try: return f"{float(str(v).replace(',','')):,.2f}" if '.' in str(v) else f"{int(str(v).replace(',','')):,}"
        except: return str(v)

    price_lines = "\n".join(
        f"  {KEY_LABELS.get(k,k)}: {_fmt(v)}"
        for k, v in prices.items() if k in KEY_LABELS
    )
    await context.bot.edit_message_text(
        chat_id=chat_id, message_id=msg.message_id,
        text=f"✅ نرخ‌ها دریافت شد:\n{price_lines}\n\n🎨 در حال ساخت تصویر..."
    )

    loop = asyncio.get_event_loop()
    path = await loop.run_in_executor(None, lambda: fill_currency_template(prices))

    if not path:
        await context.bot.edit_message_text(
            chat_id=chat_id, message_id=msg.message_id,
            text="❌ خطا در ساخت تصویر."
        )
        return

    await context.bot.edit_message_text(
        chat_id=chat_id, message_id=msg.message_id,
        text="📤 در حال ارسال تصویر..."
    )
    with open(str(path), "rb") as f:
        await context.bot.send_photo(
            chat_id=chat_id, photo=f,
            caption="💱 نرخ لحظه‌ای ارز\n📲 آماده آپلود در اینستاگرام",
            read_timeout=120, write_timeout=120, connect_timeout=60,
        )
    await context.bot.edit_message_text(
        chat_id=chat_id, message_id=msg.message_id,
        text="✅ تصویر ارسال شد."
    )
    logger.info(f"✅ Currency template sent to {chat_id}")


# ═════════════════════════════════════════════════════════════════════════════
# Error handler
# ═════════════════════════════════════════════════════════════════════════════

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error(f"Error: {context.error}")
    if isinstance(update, Update) and update.effective_chat:
        try:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="⚠️ خطایی رخ داد. لطفاً دوباره امتحان کنید.",
            )
        except Exception:
            pass


# ═════════════════════════════════════════════════════════════════════════════
# Main
# ═════════════════════════════════════════════════════════════════════════════

def main() -> None:
    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN not set in .env")
        sys.exit(1)

    logger.info("=" * 50)
    logger.info("  GOLD PRICE TEMPLATE BOT — STARTING")
    logger.info("=" * 50)

    # Build request with long timeouts for slow proxy connections
    request_kwargs = dict(
        connect_timeout=30,
        read_timeout=120,
        write_timeout=120,
        connection_pool_size=8,
    )

    if PROXY_URL:
        request_kwargs["proxy"] = PROXY_URL
        logger.info(f"🔀 Using proxy: {PROXY_URL}")

    request         = HTTPXRequest(**request_kwargs)
    request_updates = HTTPXRequest(**request_kwargs)

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .request(request)
        .get_updates_request(request_updates)
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CallbackQueryHandler(btn_generate, pattern="^generate$"))
    app.add_handler(CallbackQueryHandler(btn_currency, pattern="^currency$"))
    app.add_error_handler(error_handler)

    logger.info("✅ Bot is running. Send /start to begin.")
    app.run_polling(drop_pending_updates=True)

    logger.info("👋 Bot stopped.")


if __name__ == "__main__":
    main()