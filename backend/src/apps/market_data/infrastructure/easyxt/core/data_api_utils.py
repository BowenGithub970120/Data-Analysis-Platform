"""
data_api 工具函数 + 公共 DataFrame 标准化工具
从 data_api.py 提取，保持向后兼容。
"""

from __future__ import annotations

import importlib
import logging
import os
from datetime import datetime
from typing import Any, Callable

import pandas as pd

from backend.src.apps.market_data.infrastructure.easyxt.core.exceptions import EasyXTConnectionError, EasyXTDataError

logger = logging.getLogger(__name__)

_xtdata = None
_XTQUANT_AVAILABLE = False


def _is_proxy_error(exc: Exception) -> bool:
    message = str(exc or "")
    lowered = message.lower()
    return any(
        keyword in lowered
        for keyword in [
            "proxyerror",
            "cannot connect to proxy",
            "remote end closed connection without response",
            "proxy",
        ]
    )


def _proxy_env_summary() -> str:
    flags = []
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    ):
        value = os.environ.get(key)
        if value is None:
            continue
        flags.append(f"{key}=set")
    return ", ".join(flags) if flags else "no-proxy-env"


def _format_external_data_error(source: str, action: str, exc: Exception) -> str:
    detail = str(exc) if str(exc) and str(exc) != "None" else repr(exc)
    if _is_proxy_error(exc):
        return f"{source} {action}失败: 检测到代理连接异常（{_proxy_env_summary()}）: {detail}"
    return f"{source} {action}失败: {detail}"


def _ensure_xtquant_loaded() -> bool:
    global _xtdata, _XTQUANT_AVAILABLE
    if _xtdata is not None:
        return _XTQUANT_AVAILABLE
    try:
        _xtdata = importlib.import_module("xtquant.xtdata")
        _XTQUANT_AVAILABLE = True
        logger.info("[EasyXT] xtquant 已加载，QMT 数据接口可用")
    except ImportError:
        _xtdata = None
        _XTQUANT_AVAILABLE = False
        logger.info("[EasyXT] xtquant 未安装，QMT 数据接口不可用，将使用备用数据源")
    return _XTQUANT_AVAILABLE


def get_xtdata():
    """获取 xtdata 模块实例（可能为 None）。"""
    _ensure_xtquant_loaded()
    return _xtdata


def get_xtquant_available() -> bool:
    """返回 xtquant 是否可用。"""
    return _XTQUANT_AVAILABLE


def to_ohlcv_dataframe(bars: list[dict[str, Any]]) -> pd.DataFrame:
    """
    将 DataAPI 返回的 list[dict] K线数据标准化为统一 DataFrame。

    保证输出列：date, open, high, low, close, volume
    可选保留列：amount

    标准化内容：
      1. 日期列统一为 "date"（从 time/datetime/trade_date/日期 归一）
      2. 数值列强转 float，NaN 行剔除
      3. amount 缺失时用 close*volume 补充
      4. 按 date 升序排列

    Args:
        bars: DataAPI.get_kline / get_futures_kline / get_option_kline 的返回值

    Returns:
        标准化 DataFrame，空输入返回空 DataFrame
    """
    if not bars:
        return pd.DataFrame()

    df = pd.DataFrame(bars)
    if df.empty:
        return df

    # ── 1. 日期列归一 ──────────────────────────────────────────────────────
    if "date" not in df.columns:
        for candidate in ("time", "datetime", "trade_date", "日期", "时间"):
            if candidate in df.columns:
                df["date"] = df[candidate]
                break

    if "date" not in df.columns:
        logger.warning("[to_ohlcv_dataframe] 未找到日期列，columns=%s", list(df.columns))
        return pd.DataFrame()

    # ── 2. 数值列强转 ──────────────────────────────────────────────────────
    for col in ("open", "high", "low", "close", "volume", "amount"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # ── 3. amount 缺失时补充 ───────────────────────────────────────────────
    if "amount" not in df.columns:
        if "close" in df.columns and "volume" in df.columns:
            df["amount"] = df["close"].fillna(0) * df["volume"].fillna(0)
        else:
            df["amount"] = 0.0

    # ── 4. 剔除无效行 ──────────────────────────────────────────────────────
    df = df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)

    # ── 5. 日期字符串化 + 排序 ────────────────────────────────────────────
    df["date"] = df["date"].astype(str)
    df = df.sort_values("date").reset_index(drop=True)

    # ── 6. 只保留标准列 ────────────────────────────────────────────────────
    keep = [c for c in ("date", "open", "high", "low", "close", "volume", "amount") if c in df.columns]
    return df[keep]
