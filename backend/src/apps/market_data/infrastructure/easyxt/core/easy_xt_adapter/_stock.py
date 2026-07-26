"""
股票行情适配
============
K线、实时行情、股票列表、批量下载 — 对接 easy_xt.DataAPI
"""

import logging  # noqa: E402
from typing import Any  # noqa: E402

logger = logging.getLogger(__name__)

from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._types import (  # noqa: E402
    _get_data_api,
    df_row_to_dict,
    df_to_list,
    is_available,
)


def get_kline(
    symbol: str,
    period: str = "1d",
    count: int = 100,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """
    获取K线数据（通过 easy_xt.DataAPI.get_price）。

    Returns:
        List[Dict]，每项包含 open/high/low/close/volume/date 等字段
    """
    if not is_available():
        return []
    api = _get_data_api()
    if not api:
        return []
    try:
        df = api.get_price(
            codes=symbol,
            start=start_date,
            end=end_date,
            period=period,
            count=count,
        )
        return df_to_list(df)
    except Exception as e:
        logger.warning("[stock adapter] get_kline 失败 [%s]: %s", symbol, e)
        return []


def get_realtime_quote(symbol: str) -> dict[str, Any]:
    """
    获取单只股票实时行情。

    Returns:
        dict，包含 price/open/high/low/volume/amount 等字段
    """
    if not is_available():
        return {}
    api = _get_data_api()
    if not api:
        return {}
    try:
        df = api.get_current_price(symbol)
        return df_row_to_dict(df)
    except Exception as e:
        logger.warning("[stock adapter] get_realtime_quote 失败 [%s]: %s", symbol, e)
        return {}


def get_realtime_quotes(symbols: list[str]) -> dict[str, dict[str, Any]]:
    """
    批量获取实时行情。

    Returns:
        {symbol: {price, open, high, ...}, ...}
    """
    if not is_available():
        return {}
    api = _get_data_api()
    if not api:
        return {}
    try:
        df = api.get_current_price(symbols)
        result = {}
        import pandas as pd  # noqa: E402

        if isinstance(df, pd.DataFrame) and not df.empty:
            for _, row in df.iterrows():
                code = str(row.get("code", ""))
                if code:
                    result[code] = row.where(row.notna(), None).to_dict()
        return result
    except Exception as e:
        logger.warning("[stock adapter] get_realtime_quotes 失败: %s", e)
        return {}


def get_stock_list(market: str = "SH") -> list[str]:
    """
    获取股票列表。

    Args:
        market: "SH" / "SZ" / "A股" / 板块名称

    Returns:
        股票代码列表
    """
    if not is_available():
        return []
    api = _get_data_api()
    if not api:
        return []
    try:
        return api.get_stock_list(sector=market)
    except Exception as e:
        logger.warning("[stock adapter] get_stock_list 失败 [%s]: %s", market, e)
        return []


def get_price_robust(
    codes,
    period: str = "1d",
    count: int = 250,
    start: str | None = None,
    end: str | None = None,
) -> list[dict[str, Any]]:
    """健壮批量历史行情（自动重试）"""
    if not is_available():
        return []
    api = _get_data_api()
    if not api:
        return []
    try:
        df = api.get_price_robust(
            codes=codes,
            period=period,
            count=count,
            start=start,
            end=end,
        )
        return df_to_list(df)
    except Exception as e:
        logger.warning("[stock adapter] get_price_robust 失败: %s", e)
        return []


def download_history_batch(
    codes,
    period: str = "1d",
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """
    批量下载历史数据（后台任务）。

    Returns:
        {"success": bool, "results": {code: bool}, "message": str}
    """
    if not is_available():
        return {"success": False, "results": {}, "message": "easy_xt 不可用"}
    api = _get_data_api()
    if not api:
        return {"success": False, "results": {}, "message": "DataAPI 未连接"}
    try:
        results = api.download_history_data_batch(
            stock_list=codes if isinstance(codes, list) else [codes],
            period=period,
            start_time=start or "",
            end_time=end or "",
        )
        return {"success": True, "results": results, "message": "下载完成"}
    except Exception as e:
        return {"success": False, "results": {}, "message": str(e)}
