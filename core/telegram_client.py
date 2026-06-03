"""
core/telegram_client.py — Minimal Telethon client, send-only.
"""
import asyncio
import logging
from typing import Optional

from telethon import TelegramClient
from telethon.errors import FloodWaitError

from core.config import SESSION_FILE, TELEGRAM_API_ID, TELEGRAM_API_HASH

logger = logging.getLogger(__name__)


class TelegramSession:

    def __init__(self):
        self._client: Optional[TelegramClient] = None
        self._lock = asyncio.Lock()

    async def connect(self) -> bool:
        self._client = TelegramClient(
            str(SESSION_FILE), TELEGRAM_API_ID, TELEGRAM_API_HASH
        )
        try:
            await self._client.connect()
            if not await self._client.is_user_authorized():
                logger.error("❌ Session not authorised. Run authenticate.py first.")
                return False
            me = await self._client.get_me()
            logger.info(f"✅ Telegram connected as {me.first_name} (@{me.username})")
            return True
        except Exception as exc:
            logger.error(f"❌ Telegram connect failed: {exc}")
            return False

    async def disconnect(self):
        if self._client:
            await self._client.disconnect()
            logger.info("🔌 Telegram disconnected")

    async def send_photo(self, chat_id: int, file_path: str, caption: str = "") -> bool:
        if not self._client:
            return False
        async with self._lock:
            try:
                await self._client.send_file(chat_id, file_path, caption=caption)
                logger.info(f"🖼️  Photo sent → {chat_id}")
                return True
            except FloodWaitError as exc:
                logger.warning(f"⏳ FloodWait {exc.seconds}s")
                await asyncio.sleep(exc.seconds + 1)
                return False
            except Exception as exc:
                logger.error(f"❌ send_photo failed: {exc}")
                return False
