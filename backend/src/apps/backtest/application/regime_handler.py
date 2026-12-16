"""Regime application handler —— 对 RegimeService 的薄包装。

API 层只依赖此 handler，不需要知道 infrastructure.regime_service。
"""

from ..infrastructure.regime_service import RegimeService


class RegimeHandler:
    """市场环境识别 application handler。"""

    def __init__(self, service: RegimeService):
        self._service = service

    async def detect_regime(self, user_id: str, payload: dict) -> dict:
        return await self._service.detect_regime(user_id, payload)

    async def get_regime_history(
        self,
        user_id: str,
        symbol: str,
        timeframe: str = "1d",
    ) -> dict:
        return await self._service.get_regime_history(user_id, symbol, timeframe)
