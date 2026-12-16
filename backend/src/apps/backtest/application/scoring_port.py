"""
策略评分服务层（应用层 Port）
=============================

薄服务层，桥接 scoring_router 和 StrategyScoringService 模块。
从 infrastructure.scoring_service 迁入，作为 backtest 跨 app 公共 Port 供 strategies 调用。
"""

import logging

from backend.src.apps.backtest.infrastructure.experiment.scoring import StrategyScoringService

logger = logging.getLogger(__name__)

_scoring_service = StrategyScoringService()


class ScoringService:
    """策略评分服务"""

    async def score_result(self, user_id: str, payload: dict) -> dict:
        """对回测结果进行评分"""
        logger.info("ScoringService.score_result: user_id=%s", user_id)
        try:
            regime = payload.get("regime") or None
            custom_weights = payload.get("customWeights") or None
            scorer = StrategyScoringService(custom_weights=custom_weights) if custom_weights else _scoring_service
            result = scorer.score_result(payload.get("backtestResult") or payload, regime=regime)
            return {"code": 0, "data": result, "message": "ok"}
        except Exception as e:
            logger.error("ScoringService.score_result failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def rank_results(self, user_id: str, payload: dict) -> dict:
        """对多个回测结果进行排名"""
        logger.info("ScoringService.rank_results: user_id=%s", user_id)
        try:
            items = payload.get("items") or []
            ranked = _scoring_service.rank_results(items)
            return {"code": 0, "data": ranked, "message": "ok"}
        except Exception as e:
            logger.error("ScoringService.rank_results failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}
