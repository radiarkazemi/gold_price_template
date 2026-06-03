"""
core/mongo.py — Read gold prices from the shared MongoDB database.
This bot only READS — it never writes. The main price bot writes the data.
"""
import logging
from typing import Optional

import pymongo
from pymongo import MongoClient

from core.config import MONGODB_URI, MONGODB_DATABASE

logger = logging.getLogger(__name__)


class MongoDB:

    def __init__(self):
        self._client: Optional[MongoClient] = None
        self._db = None

    def connect(self) -> bool:
        try:
            self._client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
            self._client.server_info()
            self._db = self._client[MONGODB_DATABASE]
            logger.info(f"✅ MongoDB connected → {MONGODB_DATABASE}")
            return True
        except Exception as exc:
            logger.error(f"❌ MongoDB connect failed: {exc}")
            return False

    def disconnect(self):
        if self._client:
            self._client.close()
            self._client = None
            self._db = None

    @property
    def connected(self) -> bool:
        return self._client is not None

    def get_latest_precious_metals(self) -> dict:
        """Return the most recent gold/coin prices."""
        if not self.connected:
            return {}
        try:
            doc = self._db["precious_metals"].find_one(
                sort=[("timestamp", pymongo.DESCENDING)]
            )
            return doc.get("prices", {}) if doc else {}
        except Exception as exc:
            logger.error(f"❌ MongoDB read failed: {exc}")
            return {}
