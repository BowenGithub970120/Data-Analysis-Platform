"""
回测数据加载与数据契约
======================

从 ``backtest_execution.py`` 拆出的数据侧职责：

- 策略数据契约解析（数据画像 / 必需列 / 是否需要特殊数据）
- CSV 数据源构造
- 多标的 / 特殊画像数据源装配（含 **mock 数据源显式标注**）
- 主/参考数据源提取

拆分原因：``backtest_execution.py`` 一度超过 800 行（backend_gate GiantFile）。
数据加载与执行编排本就是两件事，分开后各自可读、可测。

原模块仍以 import 再导出这些函数，既有调用方无需改动。
"""

import logging
from typing import Any

from backend.src.apps.backtrader_engine.data_feeds import (
    _augment_mock_columns,
    _convert_to_bt_datafeed,
    _generate_mock_data,
    is_mock_data_feed,
)
from backend.src.apps.backtrader_engine.data_profile_providers import (
    load_bond_premium_dataframe,
)
from backend.src.apps.backtrader_engine.data_profiles import get_data_profile_spec
from backend.src.apps.backtrader_engine.strategies.db_strategy_meta import get_strategy_meta_from_db
from backend.src.shared.schemas.backtest import BacktestRequest

logger = logging.getLogger(__name__)


def _resolve_strategy_data_contract(request: BacktestRequest) -> dict[str, Any]:
    """解析策略所需的数据契约（数据画像、必需列）—— 统一从 quant_strategies DB 读取"""
    strategy_id = request.strategy or ""
    meta = get_strategy_meta_from_db(strategy_id)
    profile_id = request.data_profile or meta.get("data_profile") or "ohlcv"
    profile_spec = get_data_profile_spec(profile_id)
    requested_columns = request.required_columns or meta.get("required_columns") or profile_spec.required_columns
    required_columns = [str(column) for column in requested_columns if str(column).strip()]
    if not required_columns:
        required_columns = list(profile_spec.required_columns)

    requires_special_data = bool(
        meta.get("requires_special_data")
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
    from backend.src.apps.backtrader_engine import create_data_feed, create_multi_symbol_mock_feeds
    from backend.src.shared.common.quant_source import normalize_backtest_source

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
            # Q-P0.7：mock 数据必须显式标注。原实现写的是
            # `"akshare" if provider_result.is_mock else ...` —— 恰好反了：
            # 用的是模拟数据，却对外声称数据来自 akshare。
            request.data_source = "mock" if provider_result.is_mock else request.data_source
        else:
            # 纯模拟数据（无可用真实数据源）同样必须标注
            request.data_source = "mock"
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
                if any(is_mock_data_feed(feed) for _, feed in feeds):
                    request.data_source = "mock"
                return feeds
        except Exception as _exc:
            logger.warning("[Backtrader] 多标的数据源加载失败，回退到模拟多数据", exc_info=True)
        # Q-P0.7：回退到模拟行情时必须显式标注 data_source=mock，
        # 否则响应里宣称的是真实数据源，用户会把模拟结果当真实回测看。
        request.data_source = "mock"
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
    # D-A4-02: the plain single-symbol path used to keep claiming "akshare" even
    # when create_data_feed silently fell back to random mock data.
    if any(is_mock_data_feed(feed) for _, feed in feeds):
        request.data_source = "mock"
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
