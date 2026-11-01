"""
Backtest 业务域 - Service 层
=============================
从 backend.routers.quant.backtrader_execution 提取的核心业务逻辑。

职责：
  - execute_backtest              — 同步执行回测
  - execute_batch_backtest        — 批量回测
  - execute_optimization          — 参数优化
  - execute_optimization_stream   — 参数优化（带进度回调）
  - get_strategies                — 获取预置策略列表
  - get_library_strategies        — 获取策略库列表
  - get_library_strategy_code     — 获取策略源码
  - get_indicators                — 获取指标列表
  - get_backtest_history          — 获取回测历史
  - save_backtest_history         — 保存回测历史
  - delete_backtest_history       — 删除回测历史
  - upload_csv                    — 上传 CSV 文件

Router 仅做 HTTP 协议转换 + 调用 Service + 返回结果。
"""

from __future__ import annotations

import logging
import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class BacktestService:
    """Backtest 业务逻辑层 — 封装回测执行、数据准备、结果处理等核心逻辑。"""

    # ── 策略管理 ──────────────────────────────────────────────────────────────

    def get_strategies(self) -> dict[str, Any]:
        """获取预置策略列表（统一真源：quant_strategies DB 表）"""
        try:
            from backend.src.db.engine import SessionLocal
            from backend.src.db.models.strategy import Strategy

            with SessionLocal() as db:
                rows = (
                    db.query(Strategy)
                    .filter(Strategy.owner_scope == "system", Strategy.deleted_at.is_(None))
                    .order_by(Strategy.id)
                    .all()
                )
            strategies = []
            for r in rows:
                strategies.append(
                    {
                        "id": r.id,
                        "name": r.name,
                        "description": r.description or "",
                        "category": r.category or "趋势",
                        "asset_scope": r.asset_scope,
                    }
                )
            return {"data": strategies, "error": None, "message": "success"}
        except Exception as e:
            logger.error("[BacktestService] 获取策略列表失败: %s", e)
            return {"data": [], "error": str(e), "message": "failed"}

    def get_library_strategies(
        self,
        category: str | None = None,
        keyword: str | None = None,
    ) -> dict[str, Any]:
        """获取策略库列表（统一真源：quant_strategies 表 owner_scope='system' 行）"""
        try:
            from backend.src.db.engine import SessionLocal
            from backend.src.db.models.strategy import Strategy

            with SessionLocal() as db:
                from sqlalchemy import or_

                q = db.query(Strategy).filter(Strategy.owner_scope == "system", Strategy.deleted_at.is_(None))
                if category:
                    q = q.filter(Strategy.category == category)
                if keyword:
                    kw = f"%{keyword.lower()}%"
                    q = q.filter(
                        or_(
                            Strategy.name.ilike(kw),
                            Strategy.description.ilike(kw),
                            Strategy.id.ilike(kw),
                        )
                    )
                rows = q.order_by(Strategy.id).all()
                import json as _json

                items = []
                for r in rows:
                    params: list[dict] = []
                    if r.params:
                        try:
                            parsed = _json.loads(r.params) if isinstance(r.params, str) else r.params
                            if isinstance(parsed, dict):
                                for key, val in parsed.items():
                                    if isinstance(val, dict) and "default" in val:
                                        params.append(
                                            {
                                                "name": key,
                                                "label": val.get("label", key),
                                                "type": val.get("type", "text"),
                                                "default": val.get("default"),
                                                "min": val.get("min"),
                                                "max": val.get("max"),
                                            }
                                        )
                                    else:
                                        params.append({"name": key, "default": val})
                        except Exception:
                            pass
                    items.append(
                        {
                            "id": r.id,
                            "name": r.name,
                            "description": r.description or "",
                            "category": r.category or "趋势",
                            "asset_scope": r.asset_scope,
                            "requires_special_data": bool(r.requires_special_data),
                            "data_profile": r.data_profile,
                            "source": "library",
                            "params": params,
                            "indicators": [],
                            "readme": "",
                        }
                    )
                return {"data": items, "total": len(items), "error": None, "message": "success"}
        except Exception as e:
            logger.error("[BacktestService] 获取策略库列表失败: %s", e)
            return {"data": [], "total": 0, "error": str(e), "message": "failed"}

    def get_library_strategy_code(self, strategy_id: str) -> dict[str, Any]:
        """
        获取策略库中单个策略的完整源码（统一真源：quant_strategies 表）。
        Returns (data, http_status):
            data: dict with result or None
            http_status: None for success, int for HTTP error
        """
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.strategy import Strategy

        try:
            with SessionLocal() as db:
                row = db.query(Strategy).filter(Strategy.id == strategy_id).first()
                if row is None or (row.code or "").strip() == "":
                    return {
                        "data": None,
                        "error": f"策略 '{strategy_id}' 不存在或无源码",
                        "message": "not_found",
                        "status": 404,
                    }
                return {
                    "data": {
                        "id": row.id,
                        "name": row.name,
                        "code": row.code,
                        "readme": row.description or "",
                    },
                    "error": None,
                    "message": "success",
                    "status": None,
                }
        except Exception as e:
            logger.error("[BacktestService] 获取策略源码失败 %s: %s", strategy_id, e)
            return {
                "data": None,
                "error": str(e),
                "message": "failed",
                "status": 500,
            }

    # ── 指标列表 ──────────────────────────────────────────────────────────────

    def get_indicators(self) -> dict[str, Any]:
        """获取支持的指标列表"""
        try:
            from backend.src.apps.backtrader_engine.data_feeds import get_available_indicators

            indicators = get_available_indicators()
            return {"data": indicators, "error": None, "message": "success"}
        except Exception as e:
            logger.error("[BacktestService] 获取指标列表失败: %s", e)
            return {"data": [], "error": str(e), "message": "failed"}

    # ── 回测历史 ──────────────────────────────────────────────────────────────

    def get_backtest_history(
        self,
        strategy_id: str | None = None,
        stock_code: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> dict[str, Any]:
        """获取回测历史"""
        from backend.src.db.backtest_history import get_history

        try:
            data = get_history(strategy_id=strategy_id, stock_code=stock_code, limit=limit, offset=offset)
            return {"data": data, "error": None, "message": "success"}
        except Exception as e:
            logger.error("[BacktestService] 获取回测历史失败: %s", e, exc_info=True)
            return {
                "data": {"list": [], "total": 0, "limit": limit, "offset": offset},
                "error": str(e),
                "message": "获取回测历史失败",
            }

    def save_backtest_history(self, record: BaseModel) -> dict[str, Any]:
        """保存回测历史"""
        from backend.src.db.backtest_history import save_history

        try:
            result = save_history(record.model_dump())
            return {"data": result, "error": None, "message": "success"}
        except Exception as e:
            logger.error("[BacktestService] 保存回测历史失败: %s", e, exc_info=True)
            return {"data": None, "error": str(e), "message": "保存回测历史失败"}

    def delete_backtest_history(self, record_id: str) -> dict[str, Any]:
        """删除回测历史"""
        from backend.src.db.backtest_history import delete_history

        try:
            success = delete_history(record_id)
            return {"data": {"success": success}, "error": None, "message": "success"}
        except Exception as e:
            logger.error("[BacktestService] 删除回测历史失败: %s", e, exc_info=True)
            return {"data": {"success": False}, "error": str(e), "message": "删除回测历史失败"}

    # ── CSV 上传 ──────────────────────────────────────────────────────────────

    def upload_csv(self, filename: str, content: bytes) -> dict[str, Any]:
        """
        处理 CSV 文件上传。
        Returns (data_dict, error_msg, http_status):
            data_dict: 上传结果
            error_msg: 错误信息或 None
            http_status: None for success, int for HTTP error
        """
        MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10MB
        ALLOWED_SUFFIXES = {".csv", ".txt"}
        FILE_ID = uuid.uuid4().hex

        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            return None, f"仅支持 CSV 文件，当前文件后缀: {suffix}", 400

        if len(content) > MAX_UPLOAD_SIZE:
            return None, f"文件过大，最大允许 {MAX_UPLOAD_SIZE // 1024 // 1024}MB", 413

        tmp_dir = Path(tempfile.gettempdir()) / "art_backtest_uploads"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = tmp_dir / f"{FILE_ID}{suffix}"
        tmp_path.write_bytes(content)

        import pandas as pd

        df = pd.read_csv(tmp_path)
        if df.empty:
            tmp_path.unlink(missing_ok=True)
            return None, "CSV 文件为空", 400

        preview_columns = list(df.columns)
        preview_rows = df.head(5).fillna("").to_dict(orient="records")

        data = {
            "file_id": FILE_ID,
            "filename": Path(filename).stem,
            "columns": preview_columns,
            "preview": preview_rows,
            "row_count": int(len(df)),
            "path": str(tmp_path),
        }
        return data, None, None

    # ── 回测执行核心 ──────────────────────────────────────────────────────────

    def execute_backtest(self, request: Any) -> dict[str, Any]:
        """
        同步执行回测的核心逻辑。
        接收 BacktestRequest schema 对象，返回回测结果字典。
        """
        from backend.src.apps.backtest.infrastructure.backtest_execution import (
            apply_benchmark_metrics,
            build_engine_result_payload,
            build_strategy_class,
            build_strategy_feeds,
        )
        from backend.src.shared.common.quant_source import normalize_backtest_source

        request.data_source = normalize_backtest_source(request.data_source)
        data_contract = self._resolve_strategy_data_contract(request)
        strategy_class, resolved_strategy_id, using_custom_strategy = build_strategy_class(request)
        strategy_params = self._collect_strategy_params(request)
        strategy_params.pop("strategy", None)
        runtime_feeds = build_strategy_feeds(request)

        engine = self._create_engine(request)

        for feed_name, feed in runtime_feeds:
            engine.add_data(feed, name=feed_name)
        engine.add_strategy(strategy_class, **strategy_params)

        result = engine.run(start_date=request.start_date, end_date=request.end_date)
        payload = build_engine_result_payload(result)

        # 特殊策略标记
        if request.strategy in {"000_premium_rate", "021_fear_greed", "022_put_call", "023_vix"}:
            payload["meta"] = {**(payload.get("meta") or {}), "required_extra_columns": True}

        payload["meta"] = {
            **(payload.get("meta") or {}),
            "strategy_id": request.strategy,
            "resolved_strategy_id": resolved_strategy_id,
            "is_custom_strategy": using_custom_strategy,
            "use_multi_timeframe": request.use_multi_timeframe,
            "reference_period": request.reference_period,
            "data_source": request.data_source,
            "data_profile": data_contract["profile_id"],
            "required_columns": data_contract["required_columns"],
            "requires_special_data": data_contract["requires_special_data"],
            "supports_real_data": data_contract["supports_real_data"],
            "real_data_provider_ready": data_contract["profile_id"] == "bond_premium",
        }

        payload = apply_benchmark_metrics(request, payload)
        return payload

    def execute_batch_backtest(self, symbol_list: list[str], base_request: Any) -> dict[str, Any]:
        """批量回测多个标的，返回按夏普排序的结果列表"""
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        results: list[dict[str, Any]] = []
        failures: list[dict[str, str]] = []

        for symbol in symbol_list:
            request_payload = base_request.model_copy(deep=True)
            request_payload.symbol = symbol
            request_payload.batch_symbols = None
            try:
                item_result = self.execute_backtest(request_payload)
                summary = item_result.get("summary") or {}
                results.append(
                    {
                        "symbol": symbol,
                        "summary": summary,
                        "score": parse_summary_metric(summary, "sharpe_ratio"),
                        "result": item_result,
                        "error": None,
                    }
                )
            except Exception as exc:
                logger.warning("[BacktestService] 批量回测单标失败 %s: %s", symbol, exc, exc_info=True)
                failures.append({"symbol": symbol, "error": str(exc)})

        sorted_results = sorted(
            results,
            key=lambda item: item.get("score") if item.get("score") is not None else float("-inf"),
            reverse=True,
        )
        return {
            "items": sorted_results,
            "count": len(sorted_results),
            "best_symbol": sorted_results[0]["symbol"] if sorted_results else None,
            "objective": "sharpe_ratio",
            "failed": len(failures),
            "failures": failures,
        }

    def execute_optimization(
        self,
        body: Any,
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """运行参数优化并返回结果"""
        from backend.src.apps.backtrader_engine.optimization_runner import run_optimization

        return run_optimization(body, self.execute_backtest, progress_callback=progress_callback)

    def collect_strategy_params(self, request: Any) -> dict[str, Any]:
        """收集策略参数（用于流式回测的预验证阶段）"""
        return self._collect_strategy_params(request)

    def resolve_feeds(self, request: Any) -> tuple:
        """获取主/参考数据源（用于流式回测的数据验证阶段）"""
        from backend.src.apps.backtest.infrastructure.backtest_execution import resolve_primary_and_reference_feed

        return resolve_primary_and_reference_feed(request)

    # ── 内部方法 ──────────────────────────────────────────────────────────────

    def _resolve_strategy_data_contract(self, request: Any) -> dict[str, Any]:
        """解析策略所需的数据契约（统一从 quant_strategies DB 读取）"""
        from backend.src.apps.backtrader_engine.data_profiles import get_data_profile_spec
        from backend.src.apps.backtrader_engine.strategies.db_strategy_meta import get_strategy_meta_from_db

        strategy_id = request.strategy or ""
        meta = get_strategy_meta_from_db(strategy_id)
        profile_id = request.data_profile or meta.get("data_profile") or "ohlcv"
        profile_spec = get_data_profile_spec(profile_id)
        requested_columns = request.required_columns or meta.get("required_columns") or profile_spec.required_columns
        required_columns = [str(col) for col in requested_columns if str(col).strip()]
        if not required_columns:
            required_columns = list(profile_spec.required_columns)

        requires_special_data = bool(
            meta.get("requires_special_data")
            or profile_id != "ohlcv"
            or any(col not in {"open", "high", "low", "close", "volume"} for col in required_columns)
        )
        return {
            "profile_id": profile_spec.profile_id,
            "required_columns": required_columns,
            "requires_special_data": requires_special_data,
            "supports_real_data": profile_spec.supports_real_data,
            "description": profile_spec.description,
        }

    def _collect_strategy_params(self, request: Any) -> dict[str, Any]:
        """从请求中收集策略参数并验证。

        委托给 backtest_execution._collect_strategy_params 统一处理。
        （2026-06-06 重构：消除两处重复实现，收敛到唯一源）
        """
        from backend.src.apps.backtest.infrastructure.backtest_execution import (
            _collect_strategy_params as _exec_collect,
        )

        return _exec_collect(request)

    def _create_engine(self, request: Any) -> Any:
        """创建 BacktraderEngine 实例"""
        from backend.src.apps.backtrader_engine import BacktraderEngine

        return BacktraderEngine(
            symbol=request.symbol,
            initial_capital=request.initial_capital,
            commission=request.commission,
            execution_mode=request.execution_mode or "default",
            broker_options={
                "slippage_mode": request.slippage_mode or "none",
                "slippage_value": request.slippage_value or 0.0,
                "slip_open": request.slip_open if request.slip_open is not None else True,
                "slip_match": request.slip_match if request.slip_match is not None else True,
                "slip_out": request.slip_out if request.slip_out is not None else False,
                "slip_limit": request.slip_limit if request.slip_limit is not None else True,
                "liquidity_limit_mode": request.liquidity_limit_mode or "none",
                "liquidity_limit_value": request.liquidity_limit_value or 0.0,
                "liquidity_minmov": request.liquidity_minmov or 0.01,
            },
            commission_options={
                "template": request.commission_template or "stock_a_share",
                "stamp_duty": request.stamp_duty if request.stamp_duty is not None else 0.001,
                "min_commission": request.min_commission if request.min_commission is not None else 5.0,
                "futures_fee_mode": request.futures_fee_mode or "value",
                "futures_fee_per_lot": request.futures_fee_per_lot if request.futures_fee_per_lot is not None else 10.0,
                "asset_type": request.asset_type or request.strategy_type or "stock",
                "mult": 1.0,
            },
        )


# ── 单例获取 ──────────────────────────────────────────────────────────────────


_backtest_service_instance: BacktestService | None = None


def get_backtest_service() -> BacktestService:
    """获取 BacktestService 单例"""
    global _backtest_service_instance
    if _backtest_service_instance is None:
        _backtest_service_instance = BacktestService()
    return _backtest_service_instance
