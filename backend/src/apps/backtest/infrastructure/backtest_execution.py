"""
Backtrader 回测执行逻辑
=======================
封装数据加载、策略构建、引擎执行、结果处理等核心逻辑。
纯函数，不涉及 FastAPI 依赖。

从 backend/routers/quant/backtrader_execution.py 迁移而来，
消除 Service → Router 的反向依赖。

Author: AI Assistant
"""

import logging
import math
from collections.abc import Callable
from typing import Any

from backend.src.apps.backtrader_engine.strategies.db_strategy_meta import get_strategy_meta_from_db
from backend.src.apps.backtrader_engine.strategies.param_validator import (
    ParamSchema,
    ParamValidationError,
    validate_and_coerce,
    validate_param_dependencies,
)
from backend.src.shared.common.backtest_helpers import parse_summary_metric
from backend.src.shared.schemas.backtest import BacktestRequest, OptimizeBacktestRequest

logger = logging.getLogger(__name__)

# 数据加载与数据契约已拆到 backtest_data_feeds（拆分原因：GiantFile 门禁）。
# 此处再导出以保持既有调用方的 import 路径不变。
from backend.src.apps.backtest.infrastructure.backtest_data_feeds import (  # noqa: E402
    _resolve_strategy_data_contract,
    build_strategy_feeds,
)

# ── 数据准备辅助函数 ─────────────────────────────────────────────────────────


def _extract_sub_params(strategy_params: dict[str, Any], sp: Any) -> None:
    """从 strategy_params 子模型中提取策略参数到扁平字典。

    遍历 StrategyParams 的每个子模型字段，将非 None 属性合并到 strategy_params。
    用于新版 BacktestRequest 拆分后的参数提取。
    """
    sub_model_attrs = [
        "macross",
        "sma",
        "rumi",
        "intraday",
        "bollinger",
        "rsi",
        "momentum",
        "donchian",
        "risk",
        "signal",
        "grid",
    ]
    for attr_name in sub_model_attrs:
        sub = getattr(sp, attr_name, None)
        if sub is None:
            continue
        if hasattr(sub, "model_dump"):
            dumped = sub.model_dump(exclude_none=True)
        elif hasattr(sub, "__dict__"):
            dumped = {k: v for k, v in sub.__dict__.items() if v is not None and not k.startswith("_")}
        else:
            continue
        strategy_params.update(dumped)


def _collect_strategy_params(request: BacktestRequest) -> dict[str, Any]:
    """从请求中收集策略参数，并进行验证。

    兼容新版 strategy_params 子模型和旧版扁平字段（向后兼容）。
    """
    strategy_params: dict[str, Any] = {}

    # 通用 params dict（兼容模式）— 兼容旧版顶层 params 和新版 strategy_params.params
    legacy_params = getattr(request, "params", None)
    if isinstance(legacy_params, dict) and legacy_params:
        for key, value in legacy_params.items():
            if isinstance(value, dict):
                normalized_param = dict(value)
                if "defaultValue" in normalized_param and "default" not in normalized_param:
                    normalized_param["default"] = normalized_param["defaultValue"]
                strategy_params[key] = normalized_param.get("value", normalized_param.get("default"))
            else:
                strategy_params[key] = value

    # 新版 strategy_params 子模型提取（2026-06-06 重构）
    sp = getattr(request, "strategy_params", None)
    if sp is not None:
        _extract_sub_params(strategy_params, sp)
        # 新版 strategy_params.params（通用 dict）也参与合并
        sp_params = getattr(sp, "params", None)
        if isinstance(sp_params, dict) and sp_params:
            for key, value in sp_params.items():
                if isinstance(value, dict):
                    normalized_param = dict(value)
                    if "defaultValue" in normalized_param and "default" not in normalized_param:
                        normalized_param["default"] = normalized_param["defaultValue"]
                    strategy_params[key] = normalized_param.get("value", normalized_param.get("default"))
                else:
                    strategy_params[key] = value

    # 批量参数映射（兼容 EasyXT 前端的扁平化参数）
    param_mappings = [
        ("fast_period", "fast_period"),
        ("slow_period", "slow_period"),
        ("maperiod", "maperiod"),
        ("exitbars", "exitbars"),
        ("fast_window", "fast_period"),
        ("slow_window", "slow_period"),
        ("atr_window", "atr_period"),
        ("risk_appetite", "risk_pct"),
        ("contract_size", "contract_size"),
        ("max_holding_window", "max_holding_window"),
        ("sma1", "fast_period"),
        ("sma2", "slow_period"),
        ("period_atr", "atr_period"),
        ("printlog", "printlog"),
        ("open_twice", "open_twice"),
        ("obs_window", "obs_window"),
        ("noon_obs_window", "noon_obs_window"),
        ("morning_begin", "morning_begin"),
        ("morning_end", "morning_end"),
        ("afternoon_begin", "afternoon_begin"),
        ("afternoon_end", "afternoon_end"),
        ("period_value", "period"),
        ("devfactor", "devfactor"),
        ("oversold", "oversold"),
        ("overbought", "overbought"),
        ("threshold", "threshold"),
        ("hold_bars", "hold_bars"),
        ("entry_period", "entry_period"),
        ("exit_period", "exit_period"),
        ("atr_period", "atr_period"),
        ("risk_pct", "risk_pct"),
        ("max_pyramids", "max_pyramids"),
        ("atr_mult", "atr_mult"),
        ("trailing_percent", "trailing_percent"),
        ("rumi_window", "rumi_window"),
        ("capital", "capital"),
        ("rev", "rev"),
        ("use_stop", "use_stop"),
        ("atr_mult_stoploss", "atr_mult_stoploss"),
        ("atr_mult_takeprofit", "atr_mult_takeprofit"),
        ("trade_start_time", "trade_start_time"),
        ("force_close_time", "force_close_time"),
        ("grid_size", "grid_size"),
        ("grid_count", "grid_count"),
        ("upper_price", "upper_price"),
        ("lower_price", "lower_price"),
        ("base_price", "base_price"),
        ("base_volume", "base_volume"),
        ("max_position", "max_position"),
    ]

    for attr_name, param_name in param_mappings:
        value = getattr(request, attr_name, None)
        if value is not None:
            strategy_params[param_name] = value

    # 策略名称标准化（GridTradingStrategy → Grid）
    strategy_id = request.strategy
    if strategy_id == "GridTradingStrategy":
        strategy_id = "Grid"
    if request.strategy_type == "grid":
        strategy_id = "Grid"

    # 参数验证（统一从 quant_strategies DB 读取）
    strategy_meta = get_strategy_meta_from_db(strategy_id)
    if strategy_meta and strategy_meta.get("params"):
        schema = [
            ParamSchema(
                name=param.get("name", ""),
                type=param.get("type", "text"),
                default=param.get("default"),
                min=param.get("min"),
                max=param.get("max"),
            )
            for param in strategy_meta.get("params", [])
            if param.get("name")
        ]
        try:
            strategy_params = validate_and_coerce(strategy_params, schema)
            validate_param_dependencies(strategy_id, strategy_params)
        except ParamValidationError as exc:
            raise ValueError(str(exc))  # noqa: B904

    return strategy_params


def _normalize_strategy_id(request: BacktestRequest) -> str:
    """标准化策略 ID（兼容 EasyXT）"""
    strategy_id = request.strategy or ""
    if strategy_id == "GridTradingStrategy" or request.strategy_type == "grid":
        return "Grid"
    return strategy_id


# ── 策略构建辅助函数 ─────────────────────────────────────────────────────────


def _load_strategy_class_from_db(strategy_id: str, compile_fn):
    """按 id 从 ``quant_strategies`` 读取源码并编译。

    策略体系统一（2026-10-29）：DB 是策略的唯一真源，预置 121 条（``owner_scope='system'``）
    与用户策略都存在这张表里，回测统一按 id 取 ``code`` 编译。

    任何"取不到"的情况都返回 ``None``（不存在 / 已软删除 / 源码为空 / 编译失败），
    由调用方回退到内置注册表与磁盘 library 目录 —— 保证不做静默降级到错误策略。
    """
    if not strategy_id:
        return None

    try:
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.strategy import Strategy

        with SessionLocal() as db:
            row = db.get(Strategy, strategy_id)
            if row is None or getattr(row, "deleted_at", None):
                return None
            code = (row.code or "").strip()
            # 第一方策略（owner_scope='system'，由 library/ 目录导入）是仓库内代码，
            # 豁免 AST 沙箱与受限 builtins；用户策略永远走受限路径。
            trusted = getattr(row, "owner_scope", "user") == "system"
    except Exception as exc:
        logger.debug("[Backtrader] DB 策略查询失败 %s: %s", strategy_id, exc)
        return None

    if not code:
        return None

    try:
        strategy_class, _class_name = compile_fn(code, trusted=trusted)
        return strategy_class
    except Exception as exc:
        # 库里的历史策略可能用到 AST 安全校验不允许的调用，此时按旧路径（磁盘目录）运行
        logger.debug("[Backtrader] DB 策略 %s 编译失败，回退磁盘加载: %s", strategy_id, exc)
        return None


def build_strategy_class(request: BacktestRequest):
    """
    构建策略类

    优先级：
    1. request.strategy_code（调用方直接带源码）
    2. DB 中的策略源码（quant_strategies —— 策略体系统一后的唯一真源）
    3. 内置注册表 / 磁盘 library 目录（兼容期回退）

    Returns:
        (strategy_class, resolved_strategy_id, using_custom_strategy)
    """
    from backend.src.apps.backtrader_engine import (
        UserStrategyValidationError,
        compile_user_strategy,
    )

    if request.strategy_code:
        try:
            strategy_class, class_name = compile_user_strategy(request.strategy_code)
            return strategy_class, class_name, True
        except UserStrategyValidationError as e:
            logger.error(f"[Backtrader] 用户策略编译失败: {e}")
            raise ValueError(f"策略代码错误: {e}") from e
        except Exception as e:
            logger.error(f"[Backtrader] 用户策略加载失败: {e}")
            raise ValueError(f"策略加载失败: {e}") from e

    strategy_id = _normalize_strategy_id(request)

    # 策略统一真源：按 id 从 DB quant_strategies 表取源码编译
    db_strategy_class = _load_strategy_class_from_db(strategy_id, compile_user_strategy)
    if db_strategy_class is not None:
        return db_strategy_class, strategy_id, True

    # DB 里没找到 — 不再回退磁盘 library，真源必须是 DB
    raise ValueError(
        f"策略 '{strategy_id}' 不存在于 quant_strategies 表。"
        f"请确认策略 id 正确，或重新运行 import_library_strategies.py 更新预置策略。"
    )


# ── 结果处理辅助函数 ──────────────────────────────────────────────────────────


def build_engine_result_payload(result) -> dict[str, Any]:
    """
    将引擎返回的结果转换为 API 响应格式

    支持 BacktestResult dataclass 和字典两种格式
    """
    from backend.src.apps.backtrader_engine.engine import BacktestResult

    if isinstance(result, BacktestResult):
        payload = {
            "symbol": getattr(result, "symbol", None),
            "summary": {
                "total_return": result.total_return,
                "annual_return": result.annual_return,
                "sharpe_ratio": result.sharpe_ratio,
                "max_drawdown": result.max_drawdown,
                "max_drawdown_duration": result.max_drawdown_duration,
                "win_rate": result.win_rate,
                "profit_loss_ratio": result.profit_loss_ratio,
                "total_trades": result.total_trades,
                "profit_trades": result.profit_trades,
                "loss_trades": result.loss_trades,
                "avg_holding_days": result.avg_holding_days,
                "final_value": result.final_value,
                "initial_capital": result.initial_capital,
            },
            "equity_curve": result.equity_curve,
            "drawdown_curve": result.drawdown_curve,
            "trades": result.trades,
            "kline": result.kline,
            "indicators": result.indicators,
            "meta": result.meta,
        }
    elif isinstance(result, dict):
        payload = {
            "symbol": result.get("symbol"),
            "summary": result.get("summary"),
            "equity_curve": result.get("equity_curve"),
            "drawdown_curve": result.get("drawdown_curve"),
            "trades": result.get("trades"),
            "kline": result.get("kline"),
            "indicators": result.get("indicators"),
            "meta": result.get("meta"),
        }
    else:
        payload = {
            "symbol": getattr(result, "symbol", None),
            "summary": getattr(result, "summary", None),
            "equity_curve": getattr(result, "equity_curve", []),
            "drawdown_curve": getattr(result, "drawdown_curve", []),
            "trades": getattr(result, "trades", []),
            "kline": getattr(result, "kline", []),
            "indicators": getattr(result, "indicators", {}),
            "meta": getattr(result, "meta", {}),
        }

    return payload


def apply_benchmark_metrics(request: BacktestRequest, payload: dict[str, Any]) -> dict[str, Any]:
    """计算基准指标（Alpha/Beta/信息比率等）并合并到 payload"""
    summary = payload.get("summary") or {}
    benchmark_symbol = (request.benchmark_symbol or "").strip()

    if not benchmark_symbol:
        payload["summary"] = {
            **summary,
            "benchmark_symbol": "",
            "benchmark_returns": [],
            "benchmark_equity_curve": [],
            "alpha": 0.0,
            "beta": 0.0,
            "information_ratio": 0.0,
            "relative_return": 0.0,
            "correlation": 0.0,
            "stability": 0.0,
            "volatility": 0.0,
        }
        payload["meta"] = {
            **(payload.get("meta") or {}),
            "benchmark_symbol": "",
            "benchmark_returns": [],
            "benchmark_equity_curve": [],
            "alpha": 0.0,
            "beta": 0.0,
            "information_ratio": 0.0,
            "relative_return": 0.0,
            "correlation": 0.0,
            "stability": 0.0,
            "volatility": 0.0,
        }
        return payload

    benchmark_returns: list[float] = []
    benchmark_equity_curve: list[dict[str, Any]] = []
    alpha = beta = information_ratio = relative_return = correlation = stability = volatility = 0.0

    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI(prefer_source=request.data_source)
        bars = api.get_kline(
            benchmark_symbol, period=request.period, start_date=request.start_date, end_date=request.end_date
        )
        closes = [float(item.get("close") or 0) for item in bars if float(item.get("close") or 0) > 0]
        timestamps = [
            str(item.get("date") or item.get("time") or "") for item in bars if float(item.get("close") or 0) > 0
        ]

        if len(closes) >= 2:
            nav = 1.0
            benchmark_returns = [0.0]
            benchmark_equity_curve = [{"date": timestamps[0], "value": round(nav, 6)}]
            for idx in range(1, len(closes)):
                prev = closes[idx - 1]
                ret = ((closes[idx] - prev) / prev) if prev else 0.0
                benchmark_returns.append(ret)
                nav *= 1 + ret
                benchmark_equity_curve.append({"date": timestamps[idx], "value": round(nav, 6)})

            valid = benchmark_returns[1:]
            if valid:
                bench_mean = sum(valid) / len(valid)
                bench_var = sum((v - bench_mean) ** 2 for v in valid) / len(valid)
                volatility = math.sqrt(bench_var) * math.sqrt(252) if bench_var > 0 else 0.0

            strategy_curve = payload.get("equity_curve") or []
            strat_values = [float(item.get("value") or 0) for item in strategy_curve if isinstance(item, dict)]
            strat_returns = [0.0]
            for idx in range(1, len(strat_values)):
                prev = strat_values[idx - 1]
                strat_returns.append(((strat_values[idx] - prev) / prev) if prev else 0.0)

            pair_count = min(len(strat_returns), len(benchmark_returns))
            if pair_count > 1:
                strat = strat_returns[1:pair_count]
                bench = benchmark_returns[1:pair_count]
                strat_mean = sum(strat) / len(strat) if strat else 0.0
                bench_mean = sum(bench) / len(bench) if bench else 0.0
                cov = (
                    sum((s - strat_mean) * (b - bench_mean) for s, b in zip(strat, bench, strict=False)) / len(strat)
                    if strat
                    else 0.0
                )
                strat_var = sum((s - strat_mean) ** 2 for s in strat) / len(strat) if strat else 0.0
                bench_var = sum((b - bench_mean) ** 2 for b in bench) / len(bench) if bench else 0.0
                diff = [s - b for s, b in zip(strat, bench, strict=False)]
                diff_mean = sum(diff) / len(diff) if diff else 0.0
                diff_var = sum((d - diff_mean) ** 2 for d in diff) / len(diff) if diff else 0.0
                beta = cov / bench_var if bench_var > 0 else 0.0
                alpha = (strat_mean - beta * bench_mean) * 252
                information_ratio = (diff_mean / math.sqrt(diff_var) * math.sqrt(252)) if diff_var > 0 else 0.0
                correlation = cov / math.sqrt(strat_var * bench_var) if strat_var > 0 and bench_var > 0 else 0.0
                stability = correlation

            strat_total = parse_summary_metric(summary, "total_return")
            strat_total = (strat_total / 100) if strat_total is not None else 0.0
            benchmark_total = benchmark_equity_curve[-1]["value"] - 1 if benchmark_equity_curve else 0.0
            relative_return = strat_total - benchmark_total
    except Exception as exc:
        logger.warning("[Backtrader] 基准指标计算失败 [%s]: %s", benchmark_symbol, exc)

    payload["summary"] = {
        **summary,
        "benchmark_symbol": benchmark_symbol,
        "benchmark_returns": benchmark_returns,
        "benchmark_equity_curve": benchmark_equity_curve,
        "alpha": alpha,
        "beta": beta,
        "information_ratio": information_ratio,
        "relative_return": relative_return,
        "correlation": correlation,
        "stability": stability,
        "volatility": volatility,
    }
    payload["meta"] = {
        **(payload.get("meta") or {}),
        "benchmark_symbol": benchmark_symbol,
        "benchmark_returns": benchmark_returns,
        "benchmark_equity_curve": benchmark_equity_curve,
        "alpha": alpha,
        "beta": beta,
        "information_ratio": information_ratio,
        "relative_return": relative_return,
        "correlation": correlation,
        "stability": stability,
        "volatility": volatility,
    }
    return payload


# ── 核心执行函数（供 router / service 调用）──────────────────────────────────


def execute_backtest_sync(request: BacktestRequest) -> dict[str, Any]:
    """
    同步执行回测的核心逻辑

    Args:
        request: 回测请求参数

    Returns:
        回测结果字典
    """
    from backend.src.apps.backtrader_engine import BacktraderEngine
    from backend.src.shared.common.quant_source import normalize_backtest_source

    request.data_source = normalize_backtest_source(request.data_source)
    data_contract = _resolve_strategy_data_contract(request)
    strategy_class, resolved_strategy_id, using_custom_strategy = build_strategy_class(request)
    strategy_params = _collect_strategy_params(request)
    strategy_params.pop("strategy", None)
    runtime_feeds = build_strategy_feeds(request)

    engine = BacktraderEngine(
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


def build_batch_results(symbol_list: list[str], base_request: BacktestRequest) -> dict[str, Any]:
    """批量回测多个标的，返回按夏普排序的结果列表"""
    results: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []

    for symbol in symbol_list:
        request_payload = base_request.model_copy(deep=True)
        request_payload.symbol = symbol
        request_payload.batch_symbols = None
        try:
            item_result = execute_backtest_sync(request_payload)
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
            logger.warning(f"[Backtrader] 批量回测单标失败 {symbol}: {exc}", exc_info=True)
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


def build_optimization_results(
    body: OptimizeBacktestRequest,
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """运行参数优化并返回结果"""
    from backend.src.apps.backtrader_engine.optimization_runner import run_optimization

    return run_optimization(body, execute_backtest_sync, progress_callback=progress_callback)
