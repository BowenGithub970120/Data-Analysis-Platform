"""
实验管道服务层
==============

薄服务层，桥接 experiment_router 和 ExperimentRunner 模块。
"""

import json
import logging

from backend.src.apps.backtest.infrastructure.experiment.runner import ExperimentRunnerService
from backend.src.apps.backtest.infrastructure.experiment.scoring import StrategyScoringService
from backend.src.db.engine import get_sync_session
from backend.src.db.models.experiment import ExperimentORM

logger = logging.getLogger(__name__)


def _get_runner() -> ExperimentRunnerService:
    # Service 层合法持有 MarketDataAdapter，通过依赖注入传给 Module 层
    def _kline_fetcher(symbol, market, timeframe, start_date, end_date):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import MarketDataAdapter

        adapter = MarketDataAdapter()
        return adapter.fetch_ohlcv(
            symbol=symbol,
            market=market,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
        )

    return ExperimentRunnerService(kline_fetcher=_kline_fetcher)


class ExperimentService:
    """实验管道服务"""

    async def run_experiment(self, user_id: str, payload: dict) -> dict:
        """运行实验"""
        logger.info("ExperimentService.run_experiment: user_id=%s", user_id)
        try:
            runner = _get_runner()
            mode = str(payload.get("mode") or "structured").lower()
            if mode == "ai":
                result = await runner.run_ai_pipeline(user_id=user_id, payload=payload)
            else:
                result = runner.run_structured_tune(user_id=user_id, payload=payload)

            # Persist experiment record
            try:
                with get_sync_session() as db:
                    exp = ExperimentORM(
                        user_id=user_id,
                        strategy_id=str(payload.get("base", {}).get("strategyId") or ""),
                        strategy_name=str(payload.get("base", {}).get("strategyName") or "Experiment"),
                        config_json=json.dumps(payload, ensure_ascii=False, default=str),
                        status="completed",
                        result_json=json.dumps(result, ensure_ascii=False, default=str),
                    )
                    db.add(exp)
                    result["experimentId"] = exp.id
            except Exception as exc:
                logger.warning("Failed to persist experiment record: %s", exc)

            return {"code": 0, "data": result, "message": "ok"}
        except NotImplementedError:
            return {"code": 2, "data": None, "message": "AI pipeline not yet implemented"}
        except Exception as e:
            logger.error("ExperimentService.run_experiment failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def get_experiment(self, user_id: str, experiment_id: str) -> dict:
        """获取实验详情"""
        logger.info("ExperimentService.get_experiment: user_id=%s, experiment_id=%s", user_id, experiment_id)
        try:
            with get_sync_session() as db:
                exp = (
                    db.query(ExperimentORM)
                    .filter(
                        ExperimentORM.id == experiment_id,
                        ExperimentORM.user_id == user_id,
                    )
                    .first()
                )
                if not exp:
                    return {"code": 404, "data": None, "message": "not found"}
                return {"code": 0, "data": exp.to_dict(), "message": "ok"}
        except Exception as e:
            logger.error("ExperimentService.get_experiment failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def list_experiments(self, user_id: str, limit: int = 50, offset: int = 0) -> dict:
        """列出用户的实验"""
        logger.info("ExperimentService.list_experiments: user_id=%s", user_id)
        try:
            with get_sync_session() as db:
                query = (
                    db.query(ExperimentORM)
                    .filter(ExperimentORM.user_id == user_id)
                    .order_by(ExperimentORM.created_at.desc())
                )
                total = query.count()
                rows = query.offset(offset).limit(limit).all()
                return {"code": 0, "data": {"total": total, "items": [r.to_dict() for r in rows]}, "message": "ok"}
        except Exception as e:
            logger.error("ExperimentService.list_experiments failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def delete_experiment(self, user_id: str, experiment_id: str) -> dict:
        """删除实验"""
        logger.info("ExperimentService.delete_experiment: user_id=%s, experiment_id=%s", user_id, experiment_id)
        try:
            with get_sync_session() as db:
                exp = (
                    db.query(ExperimentORM)
                    .filter(
                        ExperimentORM.id == experiment_id,
                        ExperimentORM.user_id == user_id,
                    )
                    .first()
                )
                if not exp:
                    return {"code": 404, "data": None, "message": "not found"}
                db.delete(exp)
                db.commit()
                return {"code": 0, "data": None, "message": "ok"}
        except Exception as e:
            logger.error("ExperimentService.delete_experiment failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def detect_regime(self, user_id: str, payload: dict) -> dict:
        """检测市场环境"""
        logger.info("ExperimentService.detect_regime: user_id=%s", user_id)
        try:
            runner = _get_runner()
            result = runner.detect_regime(payload.get("base") or payload)
            return {"code": 0, "data": result, "message": "ok"}
        except Exception as e:
            logger.error("ExperimentService.detect_regime failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def score_strategy(self, user_id: str, payload: dict) -> dict:
        """策略评分"""
        logger.info("ExperimentService.score_strategy: user_id=%s", user_id)
        try:
            scorer = StrategyScoringService()
            regime = payload.get("regime") or None
            result = scorer.score_result(payload.get("backtestResult") or payload, regime=regime)
            return {"code": 0, "data": result, "message": "ok"}
        except Exception as e:
            logger.error("ExperimentService.score_strategy failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def run_ai_pipeline(self, user_id: str, payload: dict) -> dict:
        """运行 AI 驱动的多轮策略优化 Pipeline"""
        logger.info("ExperimentService.run_ai_pipeline: user_id=%s", user_id)
        try:
            runner = _get_runner()
            result = await runner.run_ai_pipeline(user_id=user_id, payload=payload)

            # Persist experiment record
            try:
                with get_sync_session() as db:
                    exp = ExperimentORM(
                        user_id=user_id,
                        strategy_id=str(payload.get("base", {}).get("strategyId") or ""),
                        strategy_name=str(payload.get("base", {}).get("strategyName") or "AI Pipeline Experiment"),
                        config_json=json.dumps(payload, ensure_ascii=False, default=str),
                        status="completed",
                        result_json=json.dumps(result, ensure_ascii=False, default=str),
                    )
                    db.add(exp)
                    result["experimentId"] = exp.id
            except Exception as exc:
                logger.warning("Failed to persist AI pipeline experiment record: %s", exc)

            return {"code": 0, "data": result, "message": "ok"}
        except Exception as e:
            logger.error("ExperimentService.run_ai_pipeline failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def run_ai_pipeline_streaming(
        self,
        user_id: str,
        payload: dict,
        on_progress=None,
    ) -> dict:
        """运行 AI 驱动的多轮策略优化 Pipeline（带进度回调，供 SSE 流式返回）

        Args:
            user_id: 用户 ID
            payload: 请求体
            on_progress: 进度回调函数，接收进度事件字典

        Returns:
            Pipeline 最终结果
        """
        logger.info("ExperimentService.run_ai_pipeline_streaming: user_id=%s", user_id)
        runner = _get_runner()
        result = await runner.run_ai_pipeline(
            user_id=user_id,
            payload=payload,
            on_progress=on_progress,
        )

        # Persist experiment record
        try:
            with get_sync_session() as db:
                exp = ExperimentORM(
                    user_id=user_id,
                    strategy_id=str(payload.get("base", {}).get("strategyId") or ""),
                    strategy_name=str(payload.get("base", {}).get("strategyName") or "AI Pipeline Experiment"),
                    config_json=json.dumps(payload, ensure_ascii=False, default=str),
                    status="completed",
                    result_json=json.dumps(result, ensure_ascii=False, default=str),
                )
                db.add(exp)
                result["experimentId"] = exp.id
        except Exception as exc:
            logger.warning("Failed to persist AI pipeline experiment record: %s", exc)

        return result
