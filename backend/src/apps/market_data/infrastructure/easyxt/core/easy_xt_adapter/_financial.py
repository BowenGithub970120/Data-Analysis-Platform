"""
财务数据 + 交易日历适配
======================
对接 easy_xt.DataAPI 的 get_financial_data / get_trading_dates。
"""

import logging  # noqa: E402
from typing import Any  # noqa: E402

logger = logging.getLogger(__name__)

from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._types import (  # noqa: E402
    _get_data_api,
    df_to_list,
    is_available,
)


def get_financial_data(
    codes,
    tables: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    report_type: str = "report_time",
) -> list[dict[str, Any]]:
    """
    获取财务数据。

    Args:
        codes: 股票代码列表
        tables: 报表类型 ["Balance", "Income", "CashFlow"]
        start/end: 日期范围
        report_type: "report_time" / "announce_time"

    Returns:
        展平的 List[Dict]，每项含 code, table, 以及各字段
    """
    if not is_available():
        return []
    api = _get_data_api()
    if not api:
        return []
    try:
        # easy_xt 返回 Dict[code, Dict[table, DataFrame]]
        raw = api.get_financial_data(
            codes=codes,
            tables=tables,
            start=start,
            end=end,
            report_type=report_type,
        )
        # 展平为 List[Dict]
        result = []
        if isinstance(raw, dict):
            for code, table_data in raw.items():
                if isinstance(table_data, dict):
                    for table_name, df in table_data.items():
                        rows = df_to_list(df)
                        for row in rows:
                            row["code"] = code
                            row["table"] = table_name
                            result.append(row)
                else:
                    # 直接是 DataFrame
                    rows = df_to_list(table_data)
                    for row in rows:
                        row["code"] = code
                        result.append(row)
        return result
    except Exception as e:
        logger.warning("[financial adapter] get_financial_data 失败: %s", e)
        return []


def get_trading_dates(
    market: str = "SH",
    start: str | None = None,
    end: str | None = None,
    count: int = -1,
) -> list[str]:
    """
    获取交易日列表。

    Args:
        market: "SH" / "SZ"
        start/end: 日期范围
        count: 数量，-1 表示全部

    Returns:
        日期字符串列表 ["2026-01-02", ...]
    """
    if not is_available():
        return []
    api = _get_data_api()
    if not api:
        return []
    try:
        dates = api.get_trading_dates(market=market, start=start, end=end, count=count)
        # easy_xt 返回的日期可能是 YYYYMMDD 格式，标准化
        result = []
        for d in dates:
            if isinstance(d, str):
                if len(d) == 8:
                    result.append(f"{d[:4]}-{d[4:6]}-{d[6:8]}")
                else:
                    result.append(d)
        return result
    except Exception as e:
        logger.warning("[financial adapter] get_trading_dates 失败: %s", e)
        return []
