"""
实验管道服务层
==============

薄服务层，桥接 experiment_router 和 ExperimentRunner 模块。

Q-P1.1 阻塞收敛（2026-10-26）：原 6 个 async 方法在事件循环内直接调
`get_sync_session()` 做同步 DB I/O，会阻塞整个 worker。本批把 DB I/O 抽成
`_xxx_sync` 同步辅助，经 `run_in_threadpool` 移出事件循环。

注意：`run_experiment` / `run_ai_pipeline` / `run_ai_pipeline_streaming` 的 persist
段会在共享的 `result` dict 上写 `experimentId`（runner 返回后在调用方读取），
因此只把 DB 落库段 offload 到 worker 线程，网络/重计算仍由调用方完成；
`run_structured_tune` 属 CPU 密集（网格/随机/DE/TPE 参数搜索），原在事件循环内
同步阻塞，已随 E1 经 `run_in_threadpool` 移出事件循环（CPU 并行的最优解是进程池，
但先把「同步阻塞 async 端点」这一审计红线解除，进程池化留作后续优化）。
"""

import contextlib
import json
import logging

from starlette.concurrency import run_in_threadpool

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


def _persist_experiment_sync(
    user_id: str,
    payload: dict,
    result: dict,
    strategy_name: str = "Experiment",
) -> None:
    """把实验结果落库（在 worker 线程执行，避免阻塞事件循环）。

    result 为可变 dict，落库后写入 experimentId；网络/重计算已在调用方完成。
    result_json 在构造 ORM 时即序列化（此时 result 尚未含 experimentId），与原实现
    顺序一致。

    L5 修复（SSE stream DB 连接泄露）：
    ``get_sync_session()`` 返回的 session 用 ``with`` 语句可以保证正常路径下关闭，
    但当 SSE generator 中途被 client 断开（GeneratorExit / CancelledError）时，
    ``run_in_threadpool`` 仍在 worker 线程内执行 persist，若 ORM 构造阶段抛异常，
    旧代码只 catch Exception，session 依赖 with 退出才 close；显式在 finally 里
    ``db.close()`` 是双保险，防止长连接 / 多轮实验后 SQLite 文件句柄堆积。
    """
    db = None
    try:
        db = get_sync_session()
        exp = ExperimentORM(
            user_id=user_id,
            strategy_id=str(payload.get("base", {}).get("strategyId") or ""),
            strategy_name=str(payload.get("base", {}).get("strategyName") or strategy_name),
            config_json=json.dumps(payload, ensure_ascii=False, default=str),
            status="completed",
            result_json=json.dumps(result, ensure_ascii=False, default=str),
        )
        db.add(exp)
        db.commit()
        result["experimentId"] = exp.id
    except Exception as exc:
        logger.warning("Failed to persist experiment record: %s", exc)
        if db is not None:
            with contextlib.suppress(Exception):
                db.rollback()
    finally:
        if db is not None:
            with contextlib.suppress(Exception):
                db.close()


def _get_experiment_sync(user_id: str, experiment_id: str) -> dict:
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


def _list_experiments_sync(user_id: str, limit: int, offset: int) -> dict:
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


def _delete_experiment_sync(user_id: str, experiment_id: str) -> dict:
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
                # E1：run_structured_tune 是 CPU 密集的参数搜索，原在事件循环内同步阻塞，
                # 经 run_in_threadpool 移出事件循环（解除「async 端点内同步阻塞」审计红线）。
                result = await run_in_threadpool(runner.run_structured_tune, user_id=user_id, payload=payload)

            # Persist experiment record（DB I/O 移出事件循环）
            await run_in_threadpool(_persist_experiment_sync, user_id, payload, result)

            return {"code": 0, "data": result, "message": "ok"}
        except NotImplementedError:
            return {"code": 2, "data": None, "message": "AI pipeline not yet implemented"}
        except Exception as e:
            logger.error("ExperimentService.run_experiment failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def get_experiment(self, user_id: str, experiment_id: str) -> dict:
        """获取实验详情"""
        logger.info("ExperimentService.get_experiment: user_id=%s, experiment_id=%s", user_id, experiment_id)
        return await run_in_threadpool(_get_experiment_sync, user_id, experiment_id)

    async def list_experiments(self, user_id: str, limit: int = 50, offset: int = 0) -> dict:
        """列出用户的实验"""
        logger.info("ExperimentService.list_experiments: user_id=%s", user_id)
        return await run_in_threadpool(_list_experiments_sync, user_id, limit, offset)

    async def delete_experiment(self, user_id: str, experiment_id: str) -> dict:
        """删除实验"""
        logger.info("ExperimentService.delete_experiment: user_id=%s, experiment_id=%s", user_id, experiment_id)
        return await run_in_threadpool(_delete_experiment_sync, user_id, experiment_id)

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

            # Persist experiment record（DB I/O 移出事件循环）
            await run_in_threadpool(
                _persist_experiment_sync,
                user_id,
                payload,
                result,
                "AI Pipeline Experiment",
            )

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

        # Persist experiment record（DB I/O 移出事件循环）
        await run_in_threadpool(
            _persist_experiment_sync,
            user_id,
            payload,
            result,
            "AI Pipeline Experiment",
        )

        return result
