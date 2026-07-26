"""
EasyXT 交易 API 封装
====================
提供标准化的 QMT 委托交易接口。

[WARN] 此模块需要 xtquant 环境，且必须与 QMT 客户端连接后才能使用交易功能。
   在未连接 QMT 时，所有交易接口均为安全的空操作（返回 None 并记录警告）。
"""

import importlib
import logging
from typing import Any

from backend.src.apps.market_data.infrastructure.easyxt.core.exceptions import (
    EasyXTTradeError,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.utils import format_symbol, safe_float, safe_int

logger = logging.getLogger(__name__)

_xttrader = None
StockOrder = None
XtQuantTraderCallback = None
_XTQUANT_AVAILABLE = False


def _ensure_xtquant_loaded() -> bool:
    global _xttrader, StockOrder, XtQuantTraderCallback, _XTQUANT_AVAILABLE
    if _xttrader is not None:
        return _XTQUANT_AVAILABLE
    try:
        _xttrader = importlib.import_module("xtquant.xttrader")
        xttype = importlib.import_module("xtquant.xttype")
        StockOrder = getattr(xttype, "StockOrder", None)
        XtQuantTraderCallback = getattr(xttype, "XtQuantTraderCallback", None)
        _XTQUANT_AVAILABLE = True
    except ImportError:
        _xttrader = None
        StockOrder = None
        XtQuantTraderCallback = None
        _XTQUANT_AVAILABLE = False
    return _XTQUANT_AVAILABLE


# ── 订单类型常量 ──────────────────────────────────────────────────────────────


class OrderType:
    """下单类型常量，与 xtquant 保持一致"""

    LIMIT = "LIMIT"  # 限价
    MARKET = "MARKET"  # 市价
    BEST5 = "BEST5"  # 最优五档
    CANCEL_LEFT = "CANCEL"  # 撤单剩余


class OrderSide:
    """买卖方向"""

    BUY = "BUY"
    SELL = "SELL"


class TradeAPI:
    """
    EasyXT 统一交易接口。

    所有接口在 QMT 不可用时均为安全空操作，不影响现有项目。

    Examples:
        trade = TradeAPI(account_id="your_account_id")
        # 市价买入 1000 股
        order_id = trade.buy("000001.SZ", volume=1000, order_type=OrderType.MARKET)
        # 限价卖出
        order_id = trade.sell("000001.SZ", price=12.5, volume=500)
        # 查询持仓
        positions = trade.get_positions()
    """

    def __init__(self, account_id: str | None = None, trader=None):
        """
        Args:
            account_id: QMT 账户 ID，可从 easyxt_config.py 或环境变量读取
            trader:     已初始化的 XtQuantTrader 实例（可复用）
        """
        self.account_id = account_id
        self._trader = trader
        self._connected = False

        if not _ensure_xtquant_loaded():
            logger.info("[EasyXT TradeAPI] xtquant 不可用，交易接口处于安全空操作模式")

    @property
    def is_connected(self) -> bool:
        return self._connected and _XTQUANT_AVAILABLE

    def connect(self, path: str | None = None, session_id: int = 123456) -> bool:
        """
        连接 QMT 客户端。

        Args:
            path:       QMT 安装路径（如 D:/迅投极速交易终端/userdata_mini）
            session_id: 会话 ID，不同会话使用不同值以避免冲突

        Returns:
            bool，连接是否成功
        """
        if not _ensure_xtquant_loaded():
            logger.warning("[EasyXT] xtquant 不可用，无法连接 QMT")
            return False
        try:
            self._trader = _xttrader.XtQuantTrader(path or "", session_id)
            self._trader.start()
            connect_result = self._trader.connect()
            if connect_result == 0:
                self._connected = True
                logger.info("[EasyXT TradeAPI] 成功连接 QMT")
                return True
            logger.error("[EasyXT TradeAPI] 连接 QMT 失败，错误码: %d", connect_result)
            return False
        except Exception as e:
            logger.error("[EasyXT TradeAPI] 连接异常: %s", e)
            return False

    # ── 委托交易 ───────────────────────────────────────────────────────────────

    def buy(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = OrderType.MARKET,
        remark: str = "",
    ) -> int | None:
        """
        买入委托。

        Args:
            symbol:     股票代码
            volume:     数量（股）
            price:      价格（市价时忽略）
            order_type: 订单类型
            remark:     备注

        Returns:
            order_id（int），失败或未连接时返回 None
        """
        return self._place_order(
            symbol=symbol,
            volume=volume,
            price=price,
            side=OrderSide.BUY,
            order_type=order_type,
            remark=remark,
        )

    def sell(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = OrderType.MARKET,
        remark: str = "",
    ) -> int | None:
        """卖出委托"""
        return self._place_order(
            symbol=symbol,
            volume=volume,
            price=price,
            side=OrderSide.SELL,
            order_type=order_type,
            remark=remark,
        )

    def cancel_order(self, order_id: int) -> bool:
        """撤单"""
        if not self.is_connected:
            logger.warning("[EasyXT TradeAPI] 未连接 QMT，忽略撤单请求")
            return False
        try:
            result = self._trader.cancel_order_stock(self.account_id, order_id)
            return result == 0
        except Exception as e:
            raise EasyXTTradeError(f"撤单失败 [{order_id}]: {e}") from e

    # ── 账户查询 ───────────────────────────────────────────────────────────────

    def get_positions(self) -> list:
        """查询当前持仓列表"""
        if not self.is_connected:
            return []
        try:
            positions = self._trader.query_stock_positions(self.account_id)
            return [self._position_to_dict(p) for p in (positions or [])]
        except Exception as e:
            logger.error("[EasyXT] query_positions error: %s", e)
            return []

    def get_orders(self) -> list:
        """查询当日委托列表"""
        if not self.is_connected:
            return []
        try:
            orders = self._trader.query_stock_orders(self.account_id)
            return [self._order_to_dict(o) for o in (orders or [])]
        except Exception as e:
            logger.error("[EasyXT] query_orders error: %s", e)
            return []

    def get_account_info(self) -> dict[str, Any]:
        """查询账户资金信息"""
        if not self.is_connected:
            return {}
        try:
            assets = self._trader.query_stock_asset(self.account_id)
            if not assets:
                return {}
            return {
                "total_asset": safe_float(assets.total_asset),
                "cash": safe_float(assets.cash),
                "market_value": safe_float(assets.market_value),
                "frozen_cash": safe_float(assets.frozen_cash),
            }
        except Exception as e:
            logger.error("[EasyXT] query_account error: %s", e)
            return {}

    # ── 内部方法 ───────────────────────────────────────────────────────────────

    def _place_order(self, symbol, volume, price, side, order_type, remark):
        if not self.is_connected:
            logger.warning("[EasyXT TradeAPI] 未连接 QMT，忽略下单请求 [%s %s %d]", side, symbol, volume)
            return None
        symbol = format_symbol(symbol)
        volume = safe_int(volume)
        price = safe_float(price)
        try:
            _side_map = {
                OrderSide.BUY: 23,  # xtquant: 23=买入
                OrderSide.SELL: 24,  # xtquant: 24=卖出
            }
            _type_map = {
                OrderType.LIMIT: 11,
                OrderType.MARKET: 5,
            }
            order_id = self._trader.order_stock(
                account=self.account_id,
                stock_code=symbol,
                order_type=_side_map.get(side, 23),
                order_volume=volume,
                price_type=_type_map.get(order_type, 5),
                price=price,
                strategy_name="EasyXT",
                order_remark=remark,
            )
            logger.info("[EasyXT] 下单成功: %s %s %d @ %.2f, order_id=%s", side, symbol, volume, price, order_id)
            return order_id
        except Exception as e:
            raise EasyXTTradeError(f"下单失败 [{side} {symbol}]: {e}") from e

    @staticmethod
    def _position_to_dict(p) -> dict:
        return {
            "symbol": getattr(p, "stock_code", ""),
            "volume": safe_int(getattr(p, "volume", 0)),
            "available": safe_int(getattr(p, "can_use_volume", 0)),
            "cost_price": safe_float(getattr(p, "open_price", 0)),
            "market_value": safe_float(getattr(p, "market_value", 0)),
            "profit": safe_float(getattr(p, "profit", 0)),
        }

    @staticmethod
    def _order_to_dict(o) -> dict:
        return {
            "order_id": getattr(o, "order_id", 0),
            "symbol": getattr(o, "stock_code", ""),
            "price": safe_float(getattr(o, "price", 0)),
            "volume": safe_int(getattr(o, "order_volume", 0)),
            "traded_volume": safe_int(getattr(o, "traded_volume", 0)),
            "status": getattr(o, "order_status", ""),
            "order_time": getattr(o, "order_time", ""),
        }

    # ══════════════════════════════════════════════════════════════════════════════
    # 期货交易接口
    # ══════════════════════════════════════════════════════════════════════════════

    def get_futures_positions(self) -> list:
        """
        查询期货持仓。

        Returns:
            list of dict，每个 dict 包含 symbol, volume, open_price, profit 等
        """
        if not self.is_connected:
            logger.warning("[EasyXT] 未连接 QMT，无法查询期货持仓")
            return []
        try:
            positions = self._trader.query_futures_positions(self.account_id)
            result = []
            for p in positions or []:
                result.append(
                    {
                        "symbol": getattr(p, "stock_code", ""),
                        "name": getattr(p, "stock_name", ""),
                        "volume": safe_int(getattr(p, "volume", 0)),
                        "available": safe_int(getattr(p, "can_use_volume", 0)),
                        "open_price": safe_float(getattr(p, "open_price", 0)),
                        "last_price": safe_float(getattr(p, "last_price", 0)),
                        "close_profit": safe_float(getattr(p, "close_profit", 0)),
                        "position_profit": safe_float(getattr(p, "position_profit", 0)),
                        "market_value": safe_float(getattr(p, "market_value", 0)),
                        "exchange": getattr(p, "exchange_code", ""),
                    }
                )
            return result
        except Exception as e:
            logger.error("[EasyXT] 查询期货持仓失败: %s", e)
            return []

    def buy_futures(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = OrderType.MARKET,
        remark: str = "",
    ) -> int | None:
        """
        买入期货。

        Args:
            symbol: 期货代码
            volume: 数量（手）
            price: 价格（市价时忽略）
            order_type: 订单类型
            remark: 备注

        Returns:
            order_id，失败时返回 None
        """
        return self._place_futures_order(
            symbol=symbol,
            volume=volume,
            price=price,
            side=OrderSide.BUY,
            order_type=order_type,
            remark=remark,
        )

    def sell_futures(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = OrderType.MARKET,
        remark: str = "",
    ) -> int | None:
        """
        卖出期货。

        Args:
            symbol: 期货代码
            volume: 数量（手）
            price: 价格（市价时忽略）
            order_type: 订单类型
            remark: 备注

        Returns:
            order_id，失败时返回 None
        """
        return self._place_futures_order(
            symbol=symbol,
            volume=volume,
            price=price,
            side=OrderSide.SELL,
            order_type=order_type,
            remark=remark,
        )

    def cancel_futures_order(self, order_id: int) -> bool:
        """撤消期货订单"""
        if not self.is_connected:
            return False
        try:
            result = self._trader.cancel_order_futures(self.account_id, order_id)
            return result == 0
        except Exception as e:
            logger.error("[EasyXT] 撤消期货订单失败 [%s]: %s", order_id, e)
            return False

    def get_futures_orders(self) -> list:
        """查询当日期货委托列表"""
        if not self.is_connected:
            return []
        try:
            orders = self._trader.query_futures_orders(self.account_id)
            result = []
            for o in orders or []:
                result.append(
                    {
                        "order_id": getattr(o, "order_id", 0),
                        "symbol": getattr(o, "stock_code", ""),
                        "name": getattr(o, "stock_name", ""),
                        "price": safe_float(getattr(o, "price", 0)),
                        "volume": safe_int(getattr(o, "order_volume", 0)),
                        "traded_volume": safe_int(getattr(o, "traded_volume", 0)),
                        "status": getattr(o, "order_status", ""),
                        "order_time": getattr(o, "order_time", ""),
                    }
                )
            return result
        except Exception as e:
            logger.error("[EasyXT] 查询期货委托失败: %s", e)
            return []

    def _place_futures_order(self, symbol, volume, price, side, order_type, remark):
        """内部方法：发送期货委托"""
        if not self.is_connected:
            logger.warning("[EasyXT] 未连接 QMT，忽略期货下单请求 [%s %s %d]", side, symbol, volume)
            return None
        try:
            _side_map = {
                OrderSide.BUY: 25,  # 期货买入
                OrderSide.SELL: 26,  # 期货卖出
            }
            _type_map = {
                OrderType.LIMIT: 11,
                OrderType.MARKET: 4,  # 期货市价
            }
            order_id = self._trader.order_future(
                account=self.account_id,
                stock_code=symbol,
                order_type=_side_map.get(side, 25),
                order_volume=volume,
                price_type=_type_map.get(order_type, 4),
                price=price,
                strategy_name="EasyXT",
                order_remark=remark,
            )
            logger.info("[EasyXT] 期货下单成功: %s %s %d @ %.2f, order_id=%s", side, symbol, volume, price, order_id)
            return order_id
        except Exception as e:
            logger.error("[EasyXT] 期货下单失败 [%s %s]: %s", side, symbol, e)
            return None

    # ══════════════════════════════════════════════════════════════════════════════
    # 期权交易接口
    # ══════════════════════════════════════════════════════════════════════════════

    def get_option_positions(self) -> list:
        """
        查询期权持仓。

        Returns:
            list of dict
        """
        if not self.is_connected:
            logger.warning("[EasyXT] 未连接 QMT，无法查询期权持仓")
            return []
        try:
            positions = self._trader.query_option_positions(self.account_id)
            result = []
            for p in positions or []:
                result.append(
                    {
                        "symbol": getattr(p, "stock_code", ""),
                        "name": getattr(p, "stock_name", ""),
                        "volume": safe_int(getattr(p, "volume", 0)),
                        "available": safe_int(getattr(p, "can_use_volume", 0)),
                        "open_price": safe_float(getattr(p, "open_price", 0)),
                        "last_price": safe_float(getattr(p, "last_price", 0)),
                        "market_value": safe_float(getattr(p, "market_value", 0)),
                        "profit": safe_float(getattr(p, "profit", 0)),
                        "exchange": getattr(p, "exchange_code", ""),
                    }
                )
            return result
        except Exception as e:
            logger.error("[EasyXT] 查询期权持仓失败: %s", e)
            return []

    def buy_option(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = OrderType.MARKET,
        remark: str = "",
    ) -> int | None:
        """
        买入期权（开仓认购/认沽）。

        Args:
            symbol: 期权代码
            volume: 数量
            price: 价格
            order_type: 订单类型
            remark: 备注

        Returns:
            order_id
        """
        return self._place_option_order(
            symbol=symbol,
            volume=volume,
            price=price,
            side=OrderSide.BUY,
            order_type=order_type,
            remark=remark,
        )

    def sell_option(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        order_type: str = OrderType.MARKET,
        remark: str = "",
    ) -> int | None:
        """
        卖出期权（平仓）。

        Args:
            symbol: 期权代码
            volume: 数量
            price: 价格
            order_type: 订单类型
            remark: 备注

        Returns:
            order_id
        """
        return self._place_option_order(
            symbol=symbol,
            volume=volume,
            price=price,
            side=OrderSide.SELL,
            order_type=order_type,
            remark=remark,
        )

    def cancel_option_order(self, order_id: int) -> bool:
        """撤消期权订单"""
        if not self.is_connected:
            return False
        try:
            result = self._trader.cancel_order_option(self.account_id, order_id)
            return result == 0
        except Exception as e:
            logger.error("[EasyXT] 撤消期权订单失败 [%s]: %s", order_id, e)
            return False

    def get_option_orders(self) -> list:
        """查询当日期权委托列表"""
        if not self.is_connected:
            return []
        try:
            orders = self._trader.query_option_orders(self.account_id)
            result = []
            for o in orders or []:
                result.append(
                    {
                        "order_id": getattr(o, "order_id", 0),
                        "symbol": getattr(o, "stock_code", ""),
                        "name": getattr(o, "stock_name", ""),
                        "price": safe_float(getattr(o, "price", 0)),
                        "volume": safe_int(getattr(o, "order_volume", 0)),
                        "traded_volume": safe_int(getattr(o, "traded_volume", 0)),
                        "status": getattr(o, "order_status", ""),
                        "order_time": getattr(o, "order_time", ""),
                    }
                )
            return result
        except Exception as e:
            logger.error("[EasyXT] 查询期权委托失败: %s", e)
            return []

    def _place_option_order(self, symbol, volume, price, side, order_type, remark):
        """内部方法：发送期权委托"""
        if not self.is_connected:
            logger.warning("[EasyXT] 未连接 QMT，忽略期权下单请求 [%s %s %d]", side, symbol, volume)
            return None
        try:
            _side_map = {
                OrderSide.BUY: 27,  # 期权买入开仓
                OrderSide.SELL: 28,  # 期权卖出平仓
            }
            _type_map = {
                OrderType.LIMIT: 11,
                OrderType.MARKET: 4,
            }
            order_id = self._trader.order_option(
                account=self.account_id,
                stock_code=symbol,
                order_type=_side_map.get(side, 27),
                order_volume=volume,
                price_type=_type_map.get(order_type, 4),
                price=price,
                strategy_name="EasyXT",
                order_remark=remark,
            )
            logger.info("[EasyXT] 期权下单成功: %s %s %d @ %.2f, order_id=%s", side, symbol, volume, price, order_id)
            return order_id
        except Exception as e:
            logger.error("[EasyXT] 期权下单失败 [%s %s]: %s", side, symbol, e)
            return None
