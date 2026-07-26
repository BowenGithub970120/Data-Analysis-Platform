"""
EasyXT 统一 API 入口
====================
整合 DataAPI、TradeAPI、AdvancedTradeAPI，提供一站式量化交易接口。

这是 EasyXT 的主要使用入口，同时兼容 client.py 的简版用法。

Examples:
    from backend.src.apps.market_data.infrastructure.easyxt.core.api import EasyXT

    # 初始化（自动检测可用数据源）
    xt = EasyXT()

    # 数据功能
    bars = xt.get_kline("000001.SZ", period="1d", count=100)
    quote = xt.get_quote("000001.SZ")

    # 基础交易（需 QMT）
    xt.init_trade(account_id="your_id", qmt_path="D:/QMT/userdata_mini")
    xt.buy("000001.SZ", volume=1000, price=12.5)
    xt.sell("000001.SZ", volume=500)

    # 高级交易
    xt.set_stop_loss("000001.SZ", trigger_price=10.0, volume=1000)
    positions = xt.get_positions()
"""

import logging
import os
from typing import Any

from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI
from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI, _xtdata
from backend.src.apps.market_data.infrastructure.easyxt.core.exceptions import (
    EasyXTTradeError,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.trade_api import TradeAPI

logger = logging.getLogger(__name__)


class EasyXT:
    """
    EasyXT 统一 API 主类。

    提供数据获取、交易下单、高级交易（条件单/批量/风控）的统一接口。
    所有功能在无 QMT 时均为安全空操作，不影响现有项目。
    """

    def __init__(
        self,
        account_id: str | None = None,
        qmt_path: str | None = None,
        prefer_data_source: str | None = None,
        auto_connect_trade: bool = False,
    ):
        """
        Args:
            account_id:           QMT 账户 ID（不使用交易时可不传）
            qmt_path:            QMT 安装路径（不使用交易时可不传）
            prefer_data_source:  优先数据源 "xtquant" | "akshare" | "tushare"
            auto_connect_trade:  是否在初始化时自动连接交易（默认 False）
        """
        # 从环境变量读取配置
        self._account_id = account_id or os.environ.get("EASYXT_ACCOUNT_ID")
        self._qmt_path = qmt_path or os.environ.get("EASYXT_QMT_PATH")
        self._prefer_data_source = prefer_data_source or os.environ.get("EASYXT_DATA_SOURCE")

        # 初始化子模块
        self._data = DataAPI(prefer_source=self._prefer_data_source)
        self._trade = TradeAPI(account_id=self._account_id)
        self._advanced: AdvancedTradeAPI | None = None

        # 自动连接
        self._trade_connected = False
        self._advanced_connected = False

        if auto_connect_trade and self._qmt_path:
            self.init_trade(self._account_id, self._qmt_path)

        logger.info("[EasyXT] 初始化完成，数据源: %s", self._data.source)

    # ── 属性访问 ─────────────────────────────────────────────────────────────

    @property
    def data(self) -> DataAPI:
        """数据接口"""
        return self._data

    @property
    def trade(self) -> TradeAPI:
        """基础交易接口（需 QMT 连接）"""
        return self._trade

    @property
    def advanced(self) -> AdvancedTradeAPI:
        """高级交易接口（延迟初始化，需 QMT 连接）"""
        if self._advanced is None:
            self._advanced = AdvancedTradeAPI(
                account_id=self._account_id,
                trader=self._trade._trader if self._trade.is_connected else None,
                data_api=self._data,
            )
        return self._advanced

    # ── 状态查询 ─────────────────────────────────────────────────────────────

    def status(self) -> dict[str, Any]:
        """返回当前状态"""
        return {
            "data_source": self._data.source,
            "data_connected": self._data.source != "none",
            "trade_connected": self._trade.is_connected,
            "advanced_connected": self._advanced is not None and self._advanced.is_connected,
            "account_id": self._account_id,
            "qmt_path": self._qmt_path,
            "data_dir": self.get_data_dir(),
        }

    def __repr__(self):
        return f"EasyXT(data={self._data.source}, trade={self._trade.is_connected})"

    # ══════════════════════════════════════════════════════════════════════════
    # 数据接口（委托给 DataAPI）
    # ══════════════════════════════════════════════════════════════════════════

    def get_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """获取 K 线数据"""
        return self._data.get_kline(symbol, period, count, start_date, end_date)

    def get_quote(self, symbol: str) -> dict[str, Any]:
        """获取实时行情"""
        return self._data.get_realtime_quote(symbol)

    def get_quotes(self, symbols: list[str]) -> dict[str, dict]:
        """批量获取实时行情"""
        return self._data.get_realtime_quotes(symbols)

    def get_data_dir(self) -> str | None:
        """返回 xtquant/QMT 本地数据目录。"""
        if _xtdata is None:
            return None
        for attr in (
            "get_data_dir",
            "data_dir",
            "data_path",
            "client_path",
            "__data_dir_from_server",
            "default_data_dir",
        ):
            value = getattr(_xtdata, attr, None)
            if attr == "get_data_dir" and callable(value):
                try:
                    value = value()
                except Exception as _exc:
                    logger.exception("Suppressed error in api")
                    value = None
            if isinstance(value, str) and value.strip():
                normalized = value.replace("\\", "/")
                if "/../" in normalized:
                    normalized = os.path.normpath(normalized).replace("\\", "/")
                return normalized
        return None

    def download_data(
        self,
        symbol: str,
        period: str = "1d",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> bool:
        """
        下载历史数据到本地（仅 xtquant 支持）。

        Returns:
            bool，是否成功
        """
        if self._data.source != "xtquant":
            logger.warning("[EasyXT] download_data 仅 xtquant 数据源支持")
            return False
        try:
            if _xtdata is None:
                return False
            _start = (start_date or "20200101").replace("-", "")
            _end = (end_date or "").replace("-", "")
            _period_map = {"1d": "1d", "1w": "1w", "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "60m": "1h"}
            _xtdata.download_history_data(
                symbol,
                _period_map.get(period, "1d"),
                start_time=_start,
                end_time=_end,
            )
            logger.info("[EasyXT] 数据下载完成: %s", symbol)
            return True
        except Exception as e:
            logger.error("[EasyXT] 数据下载失败 [%s]: %s", symbol, e)
            return False

    # ══════════════════════════════════════════════════════════════════════════
    # 交易接口（委托给 TradeAPI / AdvancedTradeAPI）
    # ══════════════════════════════════════════════════════════════════════════

    def init_trade(self, account_id: str, qmt_path: str) -> bool:
        """
        初始化交易接口（连接 QMT）。

        Args:
            account_id: QMT 账户 ID
            qmt_path:   QMT 安装路径

        Returns:
            bool，连接是否成功
        """
        self._account_id = account_id
        self._qmt_path = qmt_path
        self._trade = TradeAPI(account_id=account_id)
        connected = self._trade.connect(path=qmt_path)
        self._trade_connected = connected
        if connected:
            logger.info("[EasyXT] 交易接口已连接")
        else:
            logger.warning("[EasyXT] 交易接口连接失败")
        return connected

    def buy(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = "MARKET",
    ) -> int | None:
        """
        买入委托。

        Returns:
            order_id，失败返回 None
        """
        return self._trade.buy(symbol, volume, price, order_type)

    def sell(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = "MARKET",
    ) -> int | None:
        """卖出委托"""
        return self._trade.sell(symbol, volume, price, order_type)

    def quick_buy(self, symbol: str, amount: float) -> int | None:
        """按金额快速买入（市价单）"""
        quote = self.get_quote(symbol)
        price = quote.get("price", 0)
        if price <= 0:
            raise EasyXTTradeError(f"无法获取 {symbol} 当前价格")
        volume = int(amount / price / 100) * 100  # 整手
        return self.buy(symbol, volume=volume, order_type="MARKET")

    def quick_sell(self, symbol: str, volume: int) -> int | None:
        """快速卖出（市价单）"""
        return self.sell(symbol, volume=volume, order_type="MARKET")

    def cancel_order(self, order_id: int) -> bool:
        """撤单"""
        return self._trade.cancel_order(order_id)

    def get_positions(self) -> list[dict[str, Any]]:
        """查询持仓"""
        return self._trade.get_positions()

    def get_account(self) -> dict[str, Any]:
        """查询账户资金"""
        return self._trade.get_account_info()

    def get_orders(self) -> list[dict[str, Any]]:
        """查询当日委托"""
        return self._trade.get_orders()

    # ── 高级交易接口（委托给 AdvancedTradeAPI）───────────────────────────────

    def get_risk_params(self) -> dict[str, Any]:
        """获取当前风控参数（含日累计盈亏）"""
        if not self._trade.is_connected:
            logger.warning("[EasyXT] QMT 未连接，无法获取风控参数")
            return {}
        return self.advanced.get_risk_params()

    def set_risk_params(self, **params):
        """设置风控参数"""
        if not self._trade.is_connected:
            logger.warning("[EasyXT] QMT 未连接，无法设置风控参数")
            return
        self.advanced.set_risk_params(**params)

    def set_stop_loss(self, symbol: str, trigger_price: float, volume: int, remark: str = "") -> str | None:
        """设置止损单"""
        if not self._trade.is_connected:
            logger.warning("[EasyXT] QMT 未连接，无法设置止损单")
            return None
        return self.advanced.set_stop_loss(symbol, trigger_price, volume, remark)

    def set_stop_profit(self, symbol: str, trigger_price: float, volume: int, remark: str = "") -> str | None:
        """设置止盈单"""
        if not self._trade.is_connected:
            logger.warning("[EasyXT] QMT 未连接，无法设置止盈单")
            return None
        return self.advanced.set_stop_profit(symbol, trigger_price, volume, remark)

    def set_trailing_stop(
        self, symbol: str, trigger_price: float, volume: int, trailing_pct: float = 0.05, remark: str = ""
    ) -> str | None:
        """设置追踪止损单"""
        if not self._trade.is_connected:
            logger.warning("[EasyXT] QMT 未连接，无法设置追踪止损")
            return None
        return self.advanced.set_trailing_stop(symbol, trigger_price, volume, trailing_pct, remark)

    def get_condition_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """获取条件单列表"""
        if not self._trade.is_connected:
            return []
        return self.advanced.get_condition_orders(symbol)

    def cancel_condition_order(self, condition_id: str) -> bool:
        """取消条件单"""
        if not self._trade.is_connected:
            return False
        return self.advanced.cancel_condition_order(condition_id)

    def batch_order(self, orders: list[dict[str, Any]], delay_ms: int = 100) -> list[dict[str, Any]]:
        """批量下单"""
        if not self._trade.is_connected:
            return [{"symbol": o.get("symbol"), "order_id": None, "success": False, "error": "未连接"} for o in orders]
        return self.advanced.batch_order(orders, delay_ms)

    def get_positions_detailed(self) -> list[dict[str, Any]]:
        """获取详细持仓"""
        if not self._trade.is_connected:
            return []
        return self.advanced.get_positions_detailed()

    def get_account_detailed(self) -> dict[str, Any]:
        """获取详细账户"""
        if not self._trade.is_connected:
            return {}
        return self.advanced.get_account_asset_detailed()

    def get_today_trades(self) -> list[dict[str, Any]]:
        """获取当日成交"""
        if not self._trade.is_connected:
            return []
        return self.advanced.get_today_trades()

    # ══════════════════════════════════════════════════════════════════════════
    # 期货数据接口
    # ══════════════════════════════════════════════════════════════════════════

    def get_futures_list(self, category: str = "futures") -> list[dict[str, Any]]:
        """获取期货合约列表"""
        return self._data.get_futures_list(category)

    def get_futures_quote(self, symbols: list[str]) -> dict[str, dict]:
        """批量获取期货实时行情"""
        return self._data.get_futures_quote(symbols)

    def get_futures_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """获取期货K线数据"""
        return self._data.get_futures_kline(symbol, period, count, start_date, end_date)

    def get_futures_positions(self) -> list[dict[str, Any]]:
        """查询期货持仓"""
        return self._trade.get_futures_positions()

    def buy_futures(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = "MARKET",
    ) -> int | None:
        """买入期货"""
        return self._trade.buy_futures(symbol, volume, price, order_type)

    def sell_futures(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = "MARKET",
    ) -> int | None:
        """卖出期货"""
        return self._trade.sell_futures(symbol, volume, price, order_type)

    def cancel_futures_order(self, order_id: int) -> bool:
        """撤消期货订单"""
        return self._trade.cancel_futures_order(order_id)

    # ══════════════════════════════════════════════════════════════════════════
    # 期权数据接口
    # ══════════════════════════════════════════════════════════════════════════

    def get_option_underlying_list(self) -> list[dict[str, str]]:
        """获取期权标的列表"""
        return self._data.get_option_underlying_list()

    def get_option_list(
        self,
        underlying: str = "510300.XSHG",
        dedate: str | None = None,
        opt_type: str = "ALL",
    ) -> list[dict[str, Any]]:
        """获取期权合约列表"""
        return self._data.get_option_list(underlying, dedate, opt_type)

    def get_option_quote(self, symbols: list[str]) -> dict[str, dict]:
        """批量获取期权实时行情"""
        return self._data.get_option_quote(symbols)

    def get_option_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """获取期权K线数据"""
        return self._data.get_option_kline(symbol, period, count, start_date, end_date)

    def get_option_positions(self) -> list[dict[str, Any]]:
        """查询期权持仓"""
        return self._trade.get_option_positions()

    def buy_option(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = "MARKET",
    ) -> int | None:
        """买入期权"""
        return self._trade.buy_option(symbol, volume, price, order_type)

    def sell_option(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = "MARKET",
    ) -> int | None:
        """卖出期权"""
        return self._trade.sell_option(symbol, volume, price, order_type)

    def cancel_option_order(self, order_id: int) -> bool:
        """撤消期权订单"""
        return self._trade.cancel_option_order(order_id)

    # ══════════════════════════════════════════════════════════════════════════════
    # easy_xt 扩展接口（财务数据 / 交易日历 / 因子 / 批量下载）
    # ══════════════════════════════════════════════════════════════════════════════

    def get_financial_data(self, codes, tables=None, start=None, end=None, report_type="report_time"):
        """获取财务数据（easy_xt 扩展）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter

        return get_adapter().get_financial_data(codes, tables, start, end, report_type)

    def get_trading_dates(self, market="SH", start=None, end=None, count=-1):
        """获取交易日列表（easy_xt 扩展）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter

        return get_adapter().get_trading_dates(market, start, end, count)

    def get_price_robust(self, codes, period="1d", count=250, start=None, end=None):
        """健壮批量历史行情（easy_xt 扩展，自动重试+降级）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter

        return get_adapter().get_price_robust(codes, period, count, start, end)

    def download_history_batch(self, codes, period="1d", start=None, end=None):
        """批量下载历史数据到本地（easy_xt 扩展）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter

        return get_adapter().download_history_batch(codes, period, start, end)

    def compute_easy_factor(self, codes, factors, start_date=None, end_date=None):
        """计算因子值（easy_xt 扩展，支持 50+ 因子）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter

        return get_adapter().compute_easy_factor(codes, factors, start_date, end_date)


# ── 兼容性别名 ────────────────────────────────────────────────────────────────

# 兼容旧的导入方式
EasyXTClient = EasyXT
