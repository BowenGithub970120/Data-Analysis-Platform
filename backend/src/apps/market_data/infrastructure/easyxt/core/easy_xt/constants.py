"""
数据API — 模块级常量与工具函数
===============================
从 easy_xt/data_api.py 提取的 SUPPORTED_PERIODS、RECOMMENDED_STOCKS 和辅助函数。
与原文件完全兼容。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Union


# QMT支持的数据周期 - 基于xtdata官方文档v2023-01-31
SUPPORTED_PERIODS: dict[str, str] = {
    # Level1数据周期 (标准行情数据)
    'tick': '分笔数据',
    '1m': '1分钟线',
    '5m': '5分钟线',
    '15m': '15分钟线',
    '30m': '30分钟线',
    '1h': '1小时线',
    '1d': '日线',

    # Level2数据周期 (需要Level2权限)
    'l2quote': 'Level2实时行情快照',
    'l2order': 'Level2逐笔委托',
    'l2transaction': 'Level2逐笔成交',
    'l2quoteaux': 'Level2实时行情补充',
    'l2orderqueue': 'Level2委买委卖一档委托队列',
    'l2thousand': 'Level2千档盘口',
}


def validate_period(period: str) -> bool:
    """验证数据周期是否支持"""
    return period in SUPPORTED_PERIODS


def get_supported_periods() -> dict[str, str]:
    """获取支持的数据周期"""
    return SUPPORTED_PERIODS.copy()


# 推荐的测试股票代码
RECOMMENDED_STOCKS: list[str] = [
    '000001.SZ',  # 平安银行
    '600000.SH',  # 浦发银行
    '000002.SZ',  # 万科A
    '600036.SH',  # 招商银行
    '000858.SZ',  # 五粮液
]


def get_recommended_stocks(count: int = 5) -> list[str]:
    """获取推荐的测试股票代码"""
    return RECOMMENDED_STOCKS[:count]


def auto_time_range(days: int = 10) -> tuple[str, str]:
    """自动生成合理的时间范围"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    start_time = start_date.strftime('%Y%m%d')
    end_time = end_date.strftime('%Y%m%d')

    return start_time, end_time


def validate_stock_codes(codes: Union[str, list[str]]) -> tuple[bool, str]:
    """验证股票代码有效性"""
    if isinstance(codes, str):
        codes = [codes]

    for code in codes:
        if not isinstance(code, str):
            return False, f"股票代码必须是字符串: {code}"

        if '.' not in code:
            return False, f"股票代码格式错误，缺少市场后缀: {code}"

        parts = code.split('.')
        if len(parts) != 2:
            return False, f"股票代码格式错误: {code}"

        stock_code, market = parts
        if market not in ['SH', 'SZ']:
            return False, f"不支持的市场代码: {market}"

        if not stock_code.isdigit() or len(stock_code) != 6:
            return False, f"股票代码必须是6位数字: {stock_code}"

    return True, "股票代码验证通过"
