"""
easy_xt_adapter 包
==================
将外部 easy_xt 库适配到项目内部接口。

架构：
  __init__.py  — 公开 API：EasyXTAdapter, get_adapter, is_available
  _types.py    — 类型定义 + 工具函数
  _stock.py    — 股票行情适配（K线/实时/列表）
  _financial.py — 财务数据 + 交易日历
  _factor.py   — 因子计算适配
  _futures.py  — 期货数据适配（TDX/Eastmoney）
  _options.py  — 期权数据适配（TDX/Eastmoney）

使用：
  from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter
  adapter = get_adapter()
  kline = adapter.get_kline("000001.SZ", period="1d", count=100)
"""

import threading
from typing import Optional

from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._financial import (
    get_financial_data,
    get_trading_dates,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._futures import (
    get_futures_kline,
    get_futures_list,
    get_futures_quote,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._options import (
    get_option_kline,
    get_option_list,
    get_option_quote,
    get_option_underlying_list,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._stock import (
    download_history_batch,
    get_kline,
    get_price_robust,
    get_realtime_quote,
    get_realtime_quotes,
    get_stock_list,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._types import is_available

__all__ = [
    "EasyXTAdapter",
    "get_adapter",
    "is_available",
]


class EasyXTAdapter:
    """
    统一适配器门面。

    所有方法调用底层模块函数，本类仅做薄包装以保持单例接口。
    """

    # ── 股票数据 ─────────────────────────────────────────────────
    def get_kline(self, symbol, period="1d", count=100, start_date=None, end_date=None):
        return get_kline(symbol, period, count, start_date, end_date)

    def get_realtime_quote(self, symbol):
        return get_realtime_quote(symbol)

    def get_realtime_quotes(self, symbols):
        return get_realtime_quotes(symbols)

    def get_stock_list(self, market="SH"):
        return get_stock_list(market)

    def get_price_robust(self, codes, period="1d", count=250, start=None, end=None):
        return get_price_robust(codes, period, count, start, end)

    def download_history_batch(self, codes, period="1d", start=None, end=None):
        return download_history_batch(codes, period, start, end)

    # ── 财务数据 ─────────────────────────────────────────────────
    def get_financial_data(self, codes, tables=None, start=None, end=None, report_type="report_time"):
        return get_financial_data(codes, tables, start, end, report_type)

    def get_trading_dates(self, market="SH", start=None, end=None, count=-1):
        return get_trading_dates(market, start, end, count)

    # ── 因子计算 ─────────────────────────────────────────────────
    # NOTE: compute_easy_factor 已废弃，由 factor_engine 接管
    # 保留空方法签名以兼容外部调用（返回空列表）
    def compute_easy_factor(self, codes, factors, start_date=None, end_date=None):
        """已废弃：因子计算已迁移到 factor_engine 模块。"""
        return []

    # ── 期货数据 ─────────────────────────────────────────────────
    def get_futures_list(self, category="futures"):
        return get_futures_list(category)

    def get_futures_quote(self, symbols):
        return get_futures_quote(symbols)

    def get_futures_kline(self, symbol, period="1d", count=100, start_date=None, end_date=None):
        return get_futures_kline(symbol, period, count, start_date, end_date)

    # ── 期权数据 ─────────────────────────────────────────────────
    def get_option_underlying_list(self):
        return get_option_underlying_list()

    def get_option_list(self, underlying=None, option_type="ALL"):
        return get_option_list(underlying, option_type)

    def get_option_quote(self, symbols):
        return get_option_quote(symbols)

    def get_option_kline(self, symbol, period="1d", count=100, start_date=None, end_date=None):
        return get_option_kline(symbol, period, count, start_date, end_date)


# ── 全局单例 ──────────────────────────────────────────────────────
_instance: Optional["EasyXTAdapter"] = None
_lock = threading.Lock()


def get_adapter() -> EasyXTAdapter:
    """获取全局单例适配器实例"""
    global _instance
    if _instance is None:
        with _lock:
            if _instance is None:
                _instance = EasyXTAdapter()
    return _instance
