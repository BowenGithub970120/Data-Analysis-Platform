"""
Backtrader 数据源适配器
=======================
提供从 EasyXT/xtquant 数据源创建 Backtrader 数据源的功能。

数据获取统一通过 DataAPI → easy_xt_adapter，消除了回测引擎直连 xtquant/akshare 的重复链路。
仅当 DataAPI 完全不可用时，回退到模拟数据。

Author: AI Assistant
"""

import hashlib
import logging
from typing import Any

import backtrader as bt
import pandas as pd

from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

logger = logging.getLogger(__name__)

# ── xtquant 可用性检测（仅用于 get_data_source_name 状态汇报）──────────────────

_XTQUANT_AVAILABLE = False

try:
    import xtquant  # noqa: F401

    _XTQUANT_AVAILABLE = True
except ImportError:
    pass


def get_data_source_name() -> str:
    """返回当前可用的数据源名称"""
    if _XTQUANT_AVAILABLE:
        return "xtquant"
    return "akshare"


class EasyXTDataFeed(bt.feeds.PandasData):
    """
    EasyXT K线数据转 Backtrader 格式

    将 EasyXT 获取的 K线数据转换为 Backtrader 可用的数据源。
    """

    params = (
        ("datetime", 0),  # 日期列索引
        ("open", 1),  # 开盘价索引
        ("high", 2),  # 最高价索引
        ("low", 3),  # 最低价索引
        ("close", 4),  # 收盘价索引
        ("volume", 5),  # 成交量索引
        ("openinterest", -1),  # 未平仓量（不使用）
    )


class CSVDataFeed(bt.feeds.GenericCSVData):
    """
    CSV 文件数据源

    从 CSV 文件加载数据。
    """

    params = (
        ("dtformat", "%Y-%m-%d"),
        ("datetime", 0),
        ("open", 1),
        ("high", 2),
        ("low", 3),
        ("close", 4),
        ("volume", 5),
        ("openinterest", -1),
    )


def create_data_feed(
    symbol: str,
    period: str = "1d",
    count: int | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    data_source: str | None = None,
    asset_type: str | None = None,
) -> bt.feeds.PandasData | None:
    """
    创建 Backtrader 数据源

    数据获取统一走 DataAPI → easy_xt_adapter，无需关心底层源切换。

    Args:
        symbol: 股票代码（如 "000001.SZ"）
        period: K线周期（"1d", "1w", "1m" 等）
        count: 获取数量
        start_date: 开始日期 "YYYY-MM-DD"
        end_date: 结束日期 "YYYY-MM-DD"
        data_source: 数据源偏好（"xtquant", "akshare" 等），传给 DataAPI
        asset_type: 资产类型（"stock", "futures", "options"）

    Returns:
        bt.feeds.PandasData 或 None（失败时）
    """
    try:
        df = _fetch_kline_data(symbol, period, count, start_date, end_date, data_source, asset_type)

        if df is None or df.empty:
            logger.warning(f"[Backtrader DataFeed] 获取数据为空: {symbol}")
            return None

        feed = _convert_to_bt_datafeed(df)
        # D-A4-02: propagate the mock marker so upstream can label the real source.
        feed.art_is_mock_data = bool(df.attrs.get("art_is_mock_data", False))
        return feed

    except Exception as e:
        logger.error(f"[Backtrader DataFeed] 创建数据源失败 [{symbol}]: {e}")
        return None


def is_mock_data_feed(feed: Any) -> bool:
    """D-A4-02: tell whether a feed came from the silent random-mock fallback."""
    return bool(getattr(feed, "art_is_mock_data", False))


def _fetch_kline_data(
    symbol: str,
    period: str = "1d",
    count: int | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    data_source: str | None = None,
    asset_type: str | None = None,
) -> pd.DataFrame | None:
    """
    获取 K 线数据（统一通过 DataAPI.fetch_ohlcv()）

    fetch_ohlcv() 内部根据 asset_type 自动路由到 get_kline / get_futures_kline / get_option_kline，
    内置 xtquant → akshare → tushare 自动降级，无需外部 fallback 逻辑。
    兜底 → 模拟数据。
    """
    requested_source = (data_source or "").strip().lower()
    normalized_asset_type = (asset_type or "").strip().lower() or "stock"

    try:
        prefer = requested_source if requested_source in {"xtquant", "xqshare", "akshare", "tushare"} else None
        api = DataAPI(prefer_source=prefer)

        df = api.fetch_ohlcv(
            symbol=symbol,
            period=period,
            count=count or 1000,
            start_date=start_date,
            end_date=end_date,
            asset_type=normalized_asset_type,
        )
        if df is not None and not df.empty:
            df = _normalize_price_df(df)
            if df is not None and not df.empty:
                logger.info(f"[Backtrader DataFeed] K线获取成功: {symbol}, {len(df)} 条, source={prefer or 'auto'}")
                return df

    except Exception as e:
        logger.warning(f"[Backtrader DataFeed] DataAPI.fetch_ohlcv 失败 [{symbol}]: {e}")

    # ── 兜底：模拟数据 ───────────────────────────────────────────────────
    logger.warning(f"[Backtrader DataFeed] 所有数据源不可用，使用模拟数据: {symbol}")
    return _generate_mock_data(symbol, start_date, end_date)


def _normalize_price_df(df: pd.DataFrame) -> pd.DataFrame | None:
    """标准化行情列结构为 backtrader 所需格式。"""
    if df is None or df.empty:
        return None

    normalized = df.copy()
    rename_map = {
        "日期": "datetime",
        "时间": "datetime",
        "date": "datetime",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
    }
    normalized = normalized.rename(columns=rename_map)

    required_columns = ["datetime", "open", "close", "high", "low", "volume"]
    if not all(column in normalized.columns for column in required_columns):
        return None

    normalized = normalized[required_columns].copy()
    normalized["datetime"] = pd.to_datetime(normalized["datetime"], errors="coerce")
    for col in ["open", "close", "high", "low", "volume"]:
        normalized[col] = pd.to_numeric(normalized[col], errors="coerce")

    normalized = normalized.dropna(subset=["datetime", "open", "close", "high", "low"])
    normalized["volume"] = normalized["volume"].fillna(0)
    normalized = normalized.sort_values("datetime").reset_index(drop=True)
    return normalized if not normalized.empty else None


def _generate_symbol_seed(symbol: str) -> int:
    digest = hashlib.md5(symbol.encode("utf-8")).hexdigest()[:8]
    return int(digest, 16)


def _generate_mock_data(
    symbol: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """
    生成模拟 K 线数据（用于测试，当真实数据源不可用时）
    """
    import numpy as np

    _start = start_date or "2024-01-01"
    _end = end_date or "2024-12-31"

    date_range = pd.date_range(start=_start, end=_end, freq="B")

    np.random.seed(_generate_symbol_seed(symbol))
    n_days = len(date_range)

    initial_price = 10.0 + (_generate_symbol_seed(symbol) % 500) / 50
    returns = np.random.normal(0.0005, 0.02, n_days)
    prices = initial_price * np.exp(np.cumsum(returns))

    data = []
    for i, date in enumerate(date_range):
        close = prices[i]
        high = close * (1 + abs(np.random.normal(0, 0.01)))
        low = close * (1 - abs(np.random.normal(0, 0.01)))
        open_price = low + np.random.random() * (high - low)
        volume = int(np.random.uniform(1000000, 10000000))

        data.append(
            {
                "datetime": date,
                "open": round(open_price, 2),
                "high": round(high, 2),
                "low": round(low, 2),
                "close": round(close, 2),
                "volume": volume,
            }
        )

    df = pd.DataFrame(data)
    # D-A4-02: degraded data must carry an explicit marker instead of masquerading
    # as a real akshare feed in payload.meta.data_source.
    df.attrs["art_is_mock_data"] = True
    logger.warning(f"[Backtrader DataFeed] 使用模拟数据: {symbol}, {len(df)} 条数据")
    return df


def _augment_mock_columns(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    import numpy as np

    if df is None or df.empty:
        return df

    augmented = df.copy()
    seed = _generate_symbol_seed(symbol)
    np.random.default_rng(seed)
    idx = np.arange(len(augmented), dtype=float)

    close = pd.to_numeric(augmented["close"], errors="coerce").ffill().bfill().fillna(10.0)
    close_mean = float(close.mean()) if len(close) else 10.0

    augmented["openinterest"] = (1000 + (idx * 7 + seed % 97)).astype(float)
    augmented["pure_bond_value"] = (close * 0.85).round(4)
    augmented["convert_value"] = (close * 1.05).round(4)
    augmented["pure_bond_premium_rate"] = (
        ((close - augmented["pure_bond_value"]) / augmented["pure_bond_value"]) * 100
    ).round(4)
    augmented["convert_premium_rate"] = (
        ((close - augmented["convert_value"]) / augmented["convert_value"]) * 100
    ).round(4)
    augmented["put_call"] = np.clip(0.9 + 0.45 * np.sin(idx / 17 + (seed % 13)), 0.2, 1.8)
    augmented["fear_greed"] = np.clip(50 + 42 * np.sin(idx / 23 + (seed % 11)), 0, 100)
    augmented["vix"] = np.clip(20 + 15 * np.cos(idx / 19 + (seed % 7)), 8, 45)
    augmented["sentiment"] = np.clip(50 + 10 * np.sin(idx / 11 + (seed % 5)), 1, 100)

    if "volume" in augmented.columns:
        augmented["volume"] = (
            pd.to_numeric(augmented["volume"], errors="coerce").fillna(close_mean * 100000).astype(float)
        )

    return augmented


def _create_multi_symbol_mock_feeds(
    symbols: list[str],
    start_date: str | None,
    end_date: str | None,
) -> list[tuple[str, bt.feeds.PandasData]]:
    feeds: list[tuple[str, bt.feeds.PandasData]] = []
    for item in symbols:
        base_df = _generate_mock_data(item, start_date, end_date)
        augmented_df = _augment_mock_columns(base_df, item)
        feeds.append((item, _convert_to_bt_datafeed(augmented_df)))
    return feeds


def _convert_to_bt_datafeed(df: pd.DataFrame) -> bt.feeds.PandasData:
    """
    将 DataFrame 转换为 Backtrader 数据源

    Args:
        df: 包含 K线数据的 DataFrame

    Returns:
        bt.feeds.PandasData
    """
    data = df.copy()

    if "datetime" in data.columns:
        data["datetime"] = pd.to_datetime(data["datetime"], errors="coerce")
    elif "date" in data.columns:
        data["datetime"] = pd.to_datetime(data["date"], errors="coerce")
        data = data.drop("date", axis=1, errors="ignore")
    else:
        data["datetime"] = pd.to_datetime(data.index, errors="coerce")

    data = data.dropna(subset=["datetime", "close"])
    data = data[pd.to_numeric(data["close"], errors="coerce") > 0]
    data = data.sort_values("datetime").reset_index(drop=True)

    base_numeric_cols = ["open", "high", "low", "close", "volume", "openinterest"]
    extra_numeric_cols = [
        "pure_bond_value",
        "convert_value",
        "pure_bond_premium_rate",
        "convert_premium_rate",
        "put_call",
        "fear_greed",
        "vix",
        "sentiment",
    ]
    for col in base_numeric_cols + extra_numeric_cols:
        if col in data.columns:
            data[col] = pd.to_numeric(data[col], errors="coerce").fillna(0).astype(float)

    if "openinterest" not in data.columns:
        data["openinterest"] = 0.0

    ordered_cols = ["datetime", "open", "high", "low", "close", "volume", "openinterest"]
    existing_extra_cols = [col for col in extra_numeric_cols if col in data.columns]
    data = data[[col for col in ordered_cols + existing_extra_cols if col in data.columns]]

    if existing_extra_cols:
        extra_params = [
            ("datetime", 0),
            ("open", 1),
            ("high", 2),
            ("low", 3),
            ("close", 4),
            ("volume", 5),
            ("openinterest", 6),
        ] + [(col, 7 + idx) for idx, col in enumerate(existing_extra_cols)]
        extra_lines = tuple(existing_extra_cols)

        class ExtendedPandasData(bt.feeds.PandasData):
            lines = extra_lines
            params = tuple(extra_params)

        return ExtendedPandasData(dataname=data)

    return bt.feeds.PandasData(
        dataname=data,
        datetime=0,
        open=1,
        high=2,
        low=3,
        close=4,
        volume=5,
        openinterest=6,
    )


def create_multi_symbol_mock_feeds(
    symbols: list[str],
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[tuple[str, bt.feeds.PandasData]]:
    return _create_multi_symbol_mock_feeds(symbols, start_date, end_date)


def get_available_indicators() -> list[dict[str, Any]]:
    """
    获取支持的指标列表

    Returns:
        指标列表
    """
    return [
        {
            "id": "ma_fast",
            "name": "快速均线",
            "type": "line",
            "color": "#22c55e",
        },
        {
            "id": "ma_slow",
            "name": "慢速均线",
            "type": "line",
            "color": "#f59e0b",
        },
        {
            "id": "boll_upper",
            "name": "布林上轨",
            "type": "band",
            "color": "rgba(168, 85, 247, 0.3)",
        },
        {
            "id": "boll_mid",
            "name": "布林中轨",
            "type": "line",
            "color": "#a855f7",
        },
        {
            "id": "boll_lower",
            "name": "布林下轨",
            "type": "band",
            "color": "rgba(168, 85, 247, 0.3)",
        },
        {
            "id": "rsi",
            "name": "RSI",
            "type": "subplot",
            "color": "#3b82f6",
        },
        {
            "id": "momentum",
            "name": "动量",
            "type": "subplot",
            "color": "#ec4819",
        },
    ]
