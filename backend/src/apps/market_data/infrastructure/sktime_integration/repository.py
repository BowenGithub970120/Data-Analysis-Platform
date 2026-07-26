from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

try:
    from supabase import create_client
except ImportError:  # pragma: no cover - runtime compatibility fallback
    create_client = None


class SktimeRepository:
    def __init__(self) -> None:
        self.supabase = self._get_client()

    def _get_client(self):
        if create_client is None:
            return None
        url = os.getenv("SUPABASE_URL") or os.getenv("VITE_SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or os.getenv("VITE_SUPABASE_KEY")
        if not url or not key:
            return None
        return create_client(url, key)

    def upsert(self, table: str, payload: dict[str, Any]) -> None:
        if self.supabase is None:
            return
        try:
            self.supabase.table(table).upsert(payload).execute()
        except Exception as _exc:
            logger.exception("Suppressed error in repository")
            return
