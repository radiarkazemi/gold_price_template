"""
authenticate.py — Run this ONCE to create the Telegram userbot session.
After this, bot.py uses the session automatically to fetch prices.

Usage:
    python authenticate.py
"""
from core.config import SESSION_FILE, TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE
from telethon import TelegramClient
import asyncio
import sys
from dotenv import load_dotenv
load_dotenv()


async def main():
    print("=" * 45)
    print("  TELEGRAM AUTHENTICATION")
    print("=" * 45)
    print(f"Session will be saved to: {SESSION_FILE}\n")

    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        print("❌ TELEGRAM_API_ID or TELEGRAM_API_HASH not set in .env")
        sys.exit(1)

    SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(
        str(SESSION_FILE), TELEGRAM_API_ID, TELEGRAM_API_HASH)

    await client.start(phone=TELEGRAM_PHONE or input("Phone number: "))

    if not await client.is_user_authorized():
        print("❌ Authentication failed")
        sys.exit(1)

    me = await client.get_me()
    print(f"\n✅ Authenticated as: {me.first_name} (@{me.username})")
    print(f"✅ Session saved to: {SESSION_FILE}")
    print("\nYou can now run: python bot.py")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
