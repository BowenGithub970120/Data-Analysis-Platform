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

from backend.models.backtest import BacktestRequest, OptimizeBacktestRequest
from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import (
    _augment_mock_columns,
    _convert_to_bt_datafeed,
    _generate_mock_data,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
    load_bond_premium_dataframe,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec
from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies import STRATEGY_REGISTRY
from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.param_validator import (
    ParamSchema,
    ParamValidationError,
    validate_and_coerce,
    validate_param_dependencies,
)
from backend.utils.backtest_helpers import parse_summary_metric

logger = logging.getLogger(__name__)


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


def _resolve_strategy_data_contract(request: BacktestRequest) -> dict[str, Any]:
    """解析策略所需的数据契约（数据画像、必需列）"""
    strategy_id = request.strategy or ""
    registry_meta = STRATEGY_REGISTRY.get(strategy_id) or {}
    profile_id = request.data_profile or registry_meta.get("data_profile") or "ohlcv"
    profile_spec = get_data_profile_spec(profile_id)
    requested_columns = (
        request.required_columns or registry_meta.get("required_columns") or profile_spec.required_columns
    )
    required_columns = [str(column) for column in requested_columns if str(column).strip()]
    if not required_columns:
        required_columns = list(profile_spec.required_columns)

    requires_special_data = bool(
        registry_meta.get("requires_special_data")
        or profile_id != "ohlcv"
        or any(column not in {"open", "high", "low", "close", "volume"} for column in required_columns)
    )
    return {
        "profile_id": profile_spec.profile_id,
        "required_columns": required_columns,
        "requires_special_data": requires_special_data,
        "supports_real_data": profile_spec.supports_real_data,
        "description": profile_spec.description,
    }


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

    # 参数验证
    strategy_meta = STRATEGY_REGISTRY.get(strategy_id)
    if strategy_meta:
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


def build_strategy_class(request: BacktestRequest):
    """
    构建策略类

    优先使用用户自定义策略代码（strategy_code），
    否则使用预置策略（strategy 字段）。

    Returns:
        (strategy_class, resolved_strategy_id, using_custom_strategy)
    """
    from backend.src.apps.backtest.infrastructure.backtrader_engine import (
        UserStrategyValidationError,
        compile_user_strategy,
        get_strategy_class,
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
    strategy_class = get_strategy_class(strategy_id)
    if strategy_class is None:
        raise ValueError(f"未知的策略: {strategy_id}")

    return strategy_class, strategy_id, False


# ── 数据加载辅助函数 ──────────────────────────────────────────────────────────


def _create_csv_data_feed(csv_path: str, required_columns: list[str] | None = None):
    """从 CSV 文件创建 Backtrader 数据源"""
    from pathlib import Path

    import backtrader as bt
    import pandas as pd

    path = Path(csv_path)
    if not path.exists():
        raise ValueError(f"CSV 文件不存在: {csv_path}")

    df = pd.read_csv(path)
    if df.empty:
        raise ValueError("CSV 数据为空")

    rename_map = {}
    lowered = {col.lower(): col for col in df.columns}
    alias_groups = {
        "datetime": ["datetime", "date", "time", "日期", "时间"],
        "open": ["open", "o", "开盘"],
        "high": ["high", "h", "最高"],
        "low": ["low", "l", "最低"],
        "close": ["close", "c", "收盘"],
        "volume": ["volume", "vol", "v", "成交量"],
        "pure_bond_value": ["pure_bond_value", "纯债价值"],
        "convert_value": ["convert_value", "转股价值"],
        "pure_bond_premium_rate": ["pure_bond_premium_rate", "纯债溢价率"],
        "convert_premium_rate": ["convert_premium_rate", "转股溢价率"],
        "fear_greed": ["fear_greed", "feargreed"],
        "put_call": ["put_call", "putcall"],
        "vix": ["vix"],
        "sentiment": ["sentiment", "情绪"],
    }
    for canonical, aliases in alias_groups.items():
        for alias in aliases:
            if alias in lowered:
                rename_map[lowered[alias]] = canonical
                break

    df = df.rename(columns=rename_map)
    required_cols = set(required_columns or ["datetime", "open", "high", "low", "close"])
    required_cols.add("datetime")
    if not required_cols.issubset(df.columns):
        missing = ", ".join(sorted(required_cols - set(df.columns)))
        raise ValueError(f"CSV 缺少必要列: {missing}")

    if "volume" not in df.columns:
        df["volume"] = 0

    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.sort_values("datetime").set_index("datetime")

    return bt.feeds.PandasData(dataname=df)


def build_strategy_feeds(request: BacktestRequest):
    """
    根据请求构建回测所需的数据源列表

    Returns:
        List[Tuple[str, bt.DataFeed]] - [(feed_name, feed), ...]
    """
    from backend.src.apps.backtest.infrastructure.backtrader_engine import (
        create_data_feed,
        create_multi_symbol_mock_feeds,
    )
    from backend.utils.quant_source import normalize_backtest_source

    request.data_source = normalize_backtest_source(request.data_source)
    strategy_id = request.strategy or ""
    lowered = strategy_id.lower()
    data_contract = _resolve_strategy_data_contract(request)
    requires_special_data = data_contract["requires_special_data"]
    required_columns = data_contract["required_columns"]

    multi_strategy_map = {
        "017_etf_rotation": ["510050.SH", "159915.SZ"],
        "018_index_future_momentum": ["T_NEAR", "T_DOM"],
        "019_arbitrage": ["T_MAIN", "T_NEAR", "T_FAR"],
        "032_btc_sentiment": ["BTCUSD", "BTC_SENTIMENT"],
        "058_multidata_strategy": ["PRIMARY", "REFERENCE"],
        "082_pair_trade_bollinger": ["ORCL", "NVDA"],
    }

    # 特殊数据 + CSV 文件路径 → 使用 CSV 数据源
    if requires_special_data and request.csv_path:
        primary_feed = _create_csv_data_feed(request.csv_path, required_columns=required_columns)
        request.data_profile = data_contract["profile_id"]
        request.required_columns = required_columns
        return [("primary", primary_feed)]

    # 特殊数据但不支持实时数据 → 加载模拟数据
    if requires_special_data and not data_contract["supports_real_data"]:
        if data_contract["profile_id"] == "bond_premium":
            provider_result = load_bond_premium_dataframe(
                request.symbol or strategy_id,
                request.start_date,
                request.end_date,
                allow_mock=True,
            )
            augmented_df = provider_result.dataframe
        else:
            base_df = _generate_mock_data(request.symbol or strategy_id, request.start_date, request.end_date)
            augmented_df = _augment_mock_columns(base_df, request.symbol or strategy_id)
            provider_result = None
        missing = [col for col in required_columns if col not in augmented_df.columns]
        if missing:
            raise ValueError(f"数据画像 {data_contract['profile_id']} 缺少字段: {', '.join(missing)}")
        request.data_profile = data_contract["profile_id"]
        request.required_columns = required_columns
        if provider_result is not None:
            request.data_source = "akshare" if provider_result.is_mock else request.data_source
        return [("primary", _convert_to_bt_datafeed(augmented_df))]

    # 多标的策略检测
    symbols = None
    if request.batch_symbols:
        symbols = [item for item in request.batch_symbols if item]
    elif strategy_id in multi_strategy_map:
        symbols = multi_strategy_map[strategy_id]
    elif any(kw in lowered for kw in ("pair", "arbitrage", "rotation", "sentiment", "multidata", "future_momentum")):
        symbols = [request.symbol or "PRIMARY", f"{request.symbol or 'PRIMARY'}_ALT"]

    if symbols and len(symbols) > 1:
        try:
            feeds = []
            for sym in symbols:
                feed = create_data_feed(
                    symbol=sym,
                    period=request.period,
                    start_date=request.start_date,
                    end_date=request.end_date,
                    data_source=request.data_source,
                    asset_type=request.asset_type,
                )
                if feed is not None:
                    feeds.append((sym, feed))
            if len(feeds) >= len(symbols):
                return feeds
        except Exception as _exc:
            logger.warning("[Backtrader] 多标的数据源加载失败，回退到模拟多数据", exc_info=True)
        return create_multi_symbol_mock_feeds(symbols, request.start_date, request.end_date)

    # 单标的普通数据源
    primary_feed = None
    reference_feed = None

    if request.data_source == "csv" and request.csv_path:
        primary_feed = _create_csv_data_feed(request.csv_path)
    else:
        primary_feed = create_data_feed(
            symbol=request.symbol,
            period=request.period,
            start_date=request.start_date,
            end_date=request.end_date,
            data_source=request.data_source,
            asset_type=request.asset_type,
        )
        if request.use_multi_timeframe and request.reference_period:
            reference_feed = create_data_feed(
                symbol=request.symbol,
                period=request.reference_period,
                start_date=request.start_date,
                end_date=request.end_date,
                data_source=request.data_source,
                asset_type=request.asset_type,
            )

    # xtquant 数据源 fallback 已由 DataAPI 内部处理（xtquant → akshare 自动降级）
    # 此处只需检查数据是否获取成功
    if primary_feed is None:
        raise ValueError(f"无法获取数据: {request.symbol}")
    if (
        request.use_multi_timeframe
        and request.reference_period
        and reference_feed is None
        and request.data_source != "csv"
    ):
        raise ValueError(f"无法获取参考周期数据: {request.reference_period}")

    feeds = [("primary", primary_feed)]
    if reference_feed is not None:
        feeds.append(("reference", reference_feed))
    return feeds


def resolve_primary_and_reference_feed(request: BacktestRequest):
    """从 build_strategy_feeds 提取主/参考数据源"""
    runtime_feeds = build_strategy_feeds(request)
    primary_feed = None
    reference_feed = None
    for idx, (_, feed) in enumerate(runtime_feeds):
        if idx == 0:
            primary_feed = feed
        elif idx == 1:
            reference_feed = feed
            break
    return primary_feed, reference_feed


# ── 结果处理辅助函数 ──────────────────────────────────────────────────────────


def build_engine_result_payload(result) -> dict[str, Any]:
    """
    将引擎返回的结果转换为 API 响应格式

    支持 BacktestResult dataclass 和字典两种格式
    """
    from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktestResult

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
    from backend.src.apps.backtest.infrastructure.backtrader_engine import BacktraderEngine
    from backend.utils.quant_source import normalize_backtest_source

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
    from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_runner import run_optimization

    return run_optimization(body, execute_backtest_sync, progress_callback=progress_callback)
