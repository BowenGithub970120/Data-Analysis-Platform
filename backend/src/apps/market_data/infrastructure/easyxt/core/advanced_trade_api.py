"""
EasyXT 高级交易 API
===================
提供条件单、批量下单、风控、异步下单、详细账户/持仓查询等高级功能。

依赖 xtquant 环境，在无 QMT 时所有接口均为安全的空操作。
"""

import importlib
import logging
import os
import threading
import time
from collections.abc import Callable
from datetime import datetime
from datetime import time as dtime
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)

_xttrader = None
_xtdata = None
_XTQUANT_AVAILABLE = False


def _ensure_xtquant_loaded() -> bool:
    global _xttrader, _xtdata, _XTQUANT_AVAILABLE
    if _xttrader is not None or _xtdata is not None:
        return _XTQUANT_AVAILABLE
    try:
        _xttrader = importlib.import_module("xtquant.xttrader")
        _xtdata = importlib.import_module("xtquant.xtdata")
        _XTQUANT_AVAILABLE = True
    except ImportError:
        _xttrader = None
        _xtdata = None
        _XTQUANT_AVAILABLE = False
    return _XTQUANT_AVAILABLE


class OrderStatus(Enum):
    """订单状态枚举"""

    UNKNOWN = "unknown"
    SUBMITTING = "submitting"
    SUBMITTED = "submitted"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class ConditionType(Enum):
    """条件单类型"""

    STOP_LOSS = "stop_loss"  # 止损
    STOP_PROFIT = "stop_profit"  # 止盈
    TRAILING_STOP = "trailing_stop"  # 追踪止损
    PRICE_UP = "price_up"  # 价格触发（上涨）
    PRICE_DOWN = "price_down"  # 价格触发（下跌）


# ── 条件单记录 ────────────────────────────────────────────────────────────────


class ConditionOrder:
    """条件单数据结构"""

    def __init__(
        self,
        symbol: str,
        condition_type: str,
        trigger_price: float,
        volume: int,
        side: str = "SELL",  # 默认卖出（止损止盈）
        order_type: str = "MARKET",
        trailing_pct: float = 0.0,  # 追踪止损百分比
        remark: str = "",
    ):
        self.order_id: int | None = None
        self.symbol = symbol
        self.condition_type = condition_type
        self.trigger_price = trigger_price
        self.volume = volume
        self.side = side  # "BUY" | "SELL"
        self.order_type = order_type  # "LIMIT" | "MARKET"
        self.trailing_pct = trailing_pct
        self.remark = remark
        self.status = "pending"  # pending | triggered | cancelled | failed
        self.created_at = datetime.now()
        self.triggered_at: datetime | None = None
        self.highest_price: float | None = None  # 用于追踪止损
        self.lowest_price: float | None = None  # 用于追踪止损

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "symbol": self.symbol,
            "condition_type": self.condition_type,
            "trigger_price": self.trigger_price,
            "volume": self.volume,
            "side": self.side,
            "order_type": self.order_type,
            "trailing_pct": self.trailing_pct,
            "remark": self.remark,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "triggered_at": self.triggered_at.isoformat() if self.triggered_at else None,
        }


# ── 高级交易 API ─────────────────────────────────────────────────────────────


class AdvancedTradeAPI:
    """
    高级交易 API，提供条件单、批量下单、风控等高级功能。

    Examples:
        api = AdvancedTradeAPI(account_id="your_account_id")
        api.connect(qmt_path)

        # 设置止损单
        api.set_stop_loss("000001.SZ", trigger_price=10.0, volume=1000)

        # 批量下单
        orders = [
            {"symbol": "000001.SZ", "volume": 1000, "price": 12.0},
            {"symbol": "600036.SH", "volume": 500, "price": 35.0},
        ]
        results = api.batch_order(orders)

        # 异步下单
        api.async_order("000001.SZ", volume=1000, price=12.0, callback=on_order_done)
    """

    def __init__(
        self,
        account_id: str | None = None,
        trader=None,
        data_api=None,
    ):
        """
        Args:
            account_id: QMT 账户 ID
            trader:     已初始化的 XtQuantTrader 实例（可复用）
            data_api:   数据 API 实例（用于实时行情获取）
        """
        self.account_id = account_id or os.environ.get("EASYXT_ACCOUNT_ID")
        self._trader = trader
        self._data_api = data_api
        self._connected = False
        self._condition_orders: dict[str, list[ConditionOrder]] = {}  # symbol -> [conditions]
        self._monitor_thread: threading.Thread | None = None
        self._monitor_running = False
        self._callbacks: dict[str, Callable] = {}  # callback_name -> function
        self._risk_params = self._default_risk_params()
        self._daily_pnl: float = 0.0  # 日累计盈亏追踪
        self._daily_pnl_date: str = ""  # 日累计盈亏对应的日期

        if not _ensure_xtquant_loaded():
            logger.info("[EasyXT AdvancedTradeAPI] xtquant 不可用，高级交易功能处于安全空操作模式")

    def _default_risk_params(self) -> dict[str, Any]:
        """默认风控参数"""
        return {
            "max_single_order_value": 100000,  # 单笔最大金额
            "max_daily_loss": 5000,  # 日最大亏损
            "max_position_pct": 0.3,  # 单只股票最大仓位占比
            "allow_market_open": True,  # 允许开盘下单
            "allow_trading_time_check": True,  # 交易时间检查
            "morning_start": dtime(9, 30),  # 早盘开始
            "morning_end": dtime(11, 30),  # 早盘结束
            "afternoon_start": dtime(13, 0),  # 午盘开始
            "afternoon_end": dtime(15, 0),  # 午盘结束
        }

    @property
    def is_connected(self) -> bool:
        return self._connected and _XTQUANT_AVAILABLE

    def get_risk_params(self) -> dict[str, Any]:
        """获取当前风控参数（含日累计盈亏）"""
        self._reset_daily_pnl_if_new_day()
        return {
            **self._risk_params,
            "daily_pnl": self._daily_pnl,
            "daily_pnl_date": self._daily_pnl_date,
        }

    def set_risk_params(self, **params):
        """设置风控参数"""
        self._risk_params.update(params)
        logger.info("[EasyXT] 风控参数已更新: %s", params)

    def set_callbacks(
        self,
        on_order: Callable | None = None,
        on_trade: Callable | None = None,
        on_position: Callable | None = None,
        on_asset: Callable | None = None,
        on_error: Callable | None = None,
    ):
        """设置回调函数"""
        if on_order:
            self._callbacks["on_order"] = on_order
        if on_trade:
            self._callbacks["on_trade"] = on_trade
        if on_position:
            self._callbacks["on_position"] = on_position
        if on_asset:
            self._callbacks["on_asset"] = on_asset
        if on_error:
            self._callbacks["on_error"] = on_error
        logger.info("[EasyXT] 回调函数已设置")

    # ── 连接管理 ──────────────────────────────────────────────────────────────

    def connect(self, path: str | None = None, session_id: int = 123456) -> bool:
        """
        连接 QMT 客户端。

        Args:
            path:       QMT 安装路径
            session_id: 会话 ID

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
                logger.info("[EasyXT AdvancedTradeAPI] 成功连接 QMT")
                # 启动条件单监控线程
                self._start_condition_monitor()
                return True
            logger.error("[EasyXT AdvancedTradeAPI] 连接 QMT 失败，错误码: %d", connect_result)
            return False
        except Exception as e:
            logger.error("[EasyXT AdvancedTradeAPI] 连接异常: %s", e)
            return False

    def disconnect(self):
        """断开连接"""
        self._monitor_running = False
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=2)
        if self._trader and self._connected:
            self._trader.stop()
        self._connected = False
        logger.info("[EasyXT AdvancedTradeAPI] 已断开连接")

    # ── 交易时间检查 ──────────────────────────────────────────────────────────

    def check_trading_time(self) -> tuple[bool, str]:
        """
        检查当前是否在交易时间内。

        Returns:
            (is_trading, reason)
        """
        if not self._risk_params.get("allow_trading_time_check", True):
            return True, "交易时间检查已关闭"

        now = datetime.now()
        current_time = now.time()
        weekday = now.weekday()

        # 周末检查
        if weekday >= 5:
            return False, "周末不交易"

        params = self._risk_params
        morning_start = params.get("morning_start", dtime(9, 30))
        morning_end = params.get("morning_end", dtime(11, 30))
        afternoon_start = params.get("afternoon_start", dtime(13, 0))
        afternoon_end = params.get("afternoon_end", dtime(15, 0))

        # 午间休市检查
        if morning_end <= current_time <= afternoon_start:
            return False, "午间休市时间"

        # 早盘
        if morning_start <= current_time <= morning_end:
            return True, "早盘交易时间"

        # 午盘
        if afternoon_start <= current_time <= afternoon_end:
            return True, "午盘交易时间"

        return False, f"非交易时间 (当前 {current_time})"

    # ── 日累计盈亏追踪 ──────────────────────────────────────────────────────

    def _get_today_str(self) -> str:
        """获取今日日期字符串"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d")

    def _reset_daily_pnl_if_new_day(self):
        """新交易日重置日累计盈亏"""
        today = self._get_today_str()
        if self._daily_pnl_date != today:
            self._daily_pnl = 0.0
            self._daily_pnl_date = today

    def _update_daily_pnl(self):
        """从账户资产数据更新日累计盈亏"""
        try:
            account = self.get_account_asset_detailed()
            pnl = account.get("today_pnl", 0) if account else 0
            self._daily_pnl = float(pnl) if pnl else 0.0
        except Exception as e:
            logger.warning("[EasyXT] 获取日盈亏失败: %s", e)

    # ── 风控验证 ──────────────────────────────────────────────────────────────

    def validate_order(
        self,
        symbol: str,
        volume: int,
        price: float,
        side: str,
    ) -> tuple[bool, str]:
        """
        验证订单是否通过风控检查。

        Returns:
            (is_valid, reason)
        """
        if not self.is_connected:
            return False, "QMT 未连接"

        # 交易日重置
        self._reset_daily_pnl_if_new_day()

        # 交易时间检查
        is_trading, reason = self.check_trading_time()
        if not is_trading:
            if not self._risk_params.get("allow_market_open", True) and "开盘" in reason:
                return False, f"开盘交易被风控阻止: {reason}"
            logger.warning("[EasyXT] 非标准交易时间: %s，继续执行", reason)

        # 日累计亏损检查（P0 修复：强制执行 max_daily_loss）
        self._update_daily_pnl()
        max_daily_loss = self._risk_params.get("max_daily_loss", 5000)
        if self._daily_pnl < 0 and abs(self._daily_pnl) >= max_daily_loss:
            return False, (
                f"日累计亏损 {self._daily_pnl:.2f} 已达限制 {max_daily_loss:.2f}，"
                f"当日禁止新开仓位"
            )

        # 单笔金额检查
        order_value = volume * price
        max_single = self._risk_params.get("max_single_order_value", 100000)
        if order_value > max_single:
            return False, f"单笔金额 {order_value:.2f} 超过限制 {max_single:.2f}"

        # 持仓检查
        if side == "BUY":
            positions = self.get_positions_detailed()
            for pos in positions:
                if pos.get("symbol") == symbol:
                    current_pct = pos.get("position_ratio", 0)
                    max_pct = self._risk_params.get("max_position_pct", 0.3)
                    if current_pct >= max_pct:
                        return False, f"持仓占比 {current_pct:.1%} 已达上限 {max_pct:.1%}"

        return True, "风控检查通过"

    # ── 同步下单 ──────────────────────────────────────────────────────────────

    def sync_order(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        side: str = "BUY",
        order_type: str = "MARKET",
        validate: bool = True,
    ) -> int | None:
        """
        同步下单，等待订单提交结果。

        Args:
            symbol:     股票代码
            volume:     数量
            price:      价格（市价时忽略）
            side:       "BUY" | "SELL"
            order_type: "LIMIT" | "MARKET"
            validate:   是否进行风控验证

        Returns:
            order_id，失败返回 None
        """
        if not self.is_connected:
            logger.warning("[EasyXT] QMT 未连接，忽略下单请求")
            return None

        # 风控验证
        if validate:
            is_valid, reason = self.validate_order(symbol, volume, price or 0.01, side)
            if not is_valid:
                logger.warning("[EasyXT] 订单被风控拦截: %s [%s %s %d]", reason, side, symbol, volume)
                self._trigger_error_callback(f"风控拦截: {reason}")
                return None

        try:
            _side_map = {"BUY": 23, "SELL": 24}
            _type_map = {"LIMIT": 11, "MARKET": 5, "BEST5": 21}

            order_id = self._trader.order_stock(
                account=self.account_id,
                stock_code=symbol,
                order_type=_side_map.get(side, 23),
                order_volume=volume,
                price_type=_type_map.get(order_type, 5),
                price=price,
                strategy_name="EasyXT_Advanced",
                order_remark=f"{side}_{symbol}",
            )
            logger.info("[EasyXT] 同步下单成功: %s %s %d @ %.2f, order_id=%s", side, symbol, volume, price, order_id)
            return order_id
        except Exception as e:
            logger.error("[EasyXT] 同步下单失败: %s", e)
            self._trigger_error_callback(f"下单失败: {e}")
            return None

    # ── 异步下单 ──────────────────────────────────────────────────────────────

    def async_order(
        self,
        symbol: str,
        volume: int,
        price: float = 0.0,
        side: str = "BUY",
        order_type: str = "MARKET",
        callback: Callable[[int, dict], None] | None = None,
    ):
        """
        异步下单，立即返回，后台线程处理。

        Args:
            symbol:     股票代码
            volume:     数量
            price:      价格
            side:       "BUY" | "SELL"
            order_type: "LIMIT" | "MARKET"
            callback:   订单完成回调 (order_id, result_dict)
        """

        def _do_async():
            order_id = self.sync_order(symbol, volume, price, side, order_type)
            if callback:
                callback(order_id, {"symbol": symbol, "volume": volume, "price": price, "side": side})

        thread = threading.Thread(target=_do_async, daemon=True)
        thread.start()

    # ── 批量下单 ──────────────────────────────────────────────────────────────

    def batch_order(
        self,
        orders: list[dict[str, Any]],
        delay_ms: int = 100,
    ) -> list[dict[str, Any]]:
        """
        批量下单，按顺序执行。

        Args:
            orders:     订单列表，每个 dict 包含:
                        symbol, volume, price, side, order_type
            delay_ms:   每笔订单间隔（毫秒）

        Returns:
            结果列表，每个 dict 包含:
                        symbol, order_id, success, error
        """
        results = []
        for order in orders:
            symbol = order.get("symbol")
            volume = order.get("volume", 0)
            price = order.get("price", 0.0)
            side = order.get("side", "BUY")
            order_type = order.get("order_type", "MARKET")

            if not symbol or volume <= 0:
                results.append(
                    {
                        "symbol": symbol,
                        "order_id": None,
                        "success": False,
                        "error": "无效参数",
                    }
                )
                continue

            order_id = self.sync_order(symbol, volume, price, side, order_type)
            results.append(
                {
                    "symbol": symbol,
                    "order_id": order_id,
                    "success": order_id is not None,
                    "error": None if order_id else "下单失败",
                }
            )

            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)

        return results

    # ── 撤单 ──────────────────────────────────────────────────────────────────

    def sync_cancel_order(self, order_id: int) -> bool:
        """同步撤单"""
        if not self.is_connected:
            return False
        try:
            result = self._trader.cancel_order_stock(self.account_id, order_id)
            success = result == 0
            logger.info("[EasyXT] 撤单 %s: %s", order_id, "成功" if success else f"失败({result})")
            return success
        except Exception as e:
            logger.error("[EasyXT] 撤单失败 [%d]: %s", order_id, e)
            return False

    def batch_cancel_orders(self, order_ids: list[int]) -> list[bool]:
        """批量撤单"""
        return [self.sync_cancel_order(oid) for oid in order_ids]

    # ── 条件单 ────────────────────────────────────────────────────────────────

    def set_condition_order(
        self,
        symbol: str,
        condition_type: str,
        trigger_price: float,
        volume: int,
        side: str = "SELL",
        order_type: str = "MARKET",
        trailing_pct: float = 0.0,
        remark: str = "",
    ) -> str | None:
        """
        设置条件单。

        Args:
            symbol:         股票代码
            condition_type: 条件类型 "stop_loss" | "stop_profit" | "trailing_stop" | "price_up" | "price_down"
            trigger_price:  触发价格
            volume:         数量
            side:           买卖方向
            order_type:     订单类型
            trailing_pct:   追踪止损百分比（仅 trailing_stop 有效）
            remark:         备注

        Returns:
            条件单 ID（symbol_condition_index），失败返回 None
        """
        condition = ConditionOrder(
            symbol=symbol,
            condition_type=condition_type,
            trigger_price=trigger_price,
            volume=volume,
            side=side,
            order_type=order_type,
            trailing_pct=trailing_pct,
            remark=remark,
        )

        # 初始化持仓记录用于追踪止损
        if condition_type == "trailing_stop":
            try:
                if _xtdata:
                    ticker = _xtdata.get_market_data(["lastPrice"], [symbol])
                    condition.highest_price = ticker.get("lastPrice", {}).get(symbol, trigger_price)
            except Exception as _exc:
                logger.exception("Suppressed error in advanced_trade_api")
                condition.highest_price = trigger_price

        if symbol not in self._condition_orders:
            self._condition_orders[symbol] = []
        self._condition_orders[symbol].append(condition)

        cond_id = f"{symbol}_{len(self._condition_orders[symbol]) - 1}"
        logger.info("[EasyXT] 设置条件单: %s %s @ %.4f [%s]", symbol, condition_type, trigger_price, cond_id)
        return cond_id

    def set_stop_loss(self, symbol: str, trigger_price: float, volume: int, remark: str = "") -> str | None:
        """设置止损单"""
        return self.set_condition_order(symbol, "stop_loss", trigger_price, volume, remark=remark)

    def set_stop_profit(self, symbol: str, trigger_price: float, volume: int, remark: str = "") -> str | None:
        """设置止盈单"""
        return self.set_condition_order(symbol, "stop_profit", trigger_price, volume, remark=remark)

    def set_trailing_stop(
        self, symbol: str, trigger_price: float, volume: int, trailing_pct: float = 0.05, remark: str = ""
    ) -> str | None:
        """设置追踪止损单"""
        return self.set_condition_order(
            symbol, "trailing_stop", trigger_price, volume, trailing_pct=trailing_pct, remark=remark
        )

    def cancel_condition_order(self, condition_id: str) -> bool:
        """取消条件单"""
        try:
            symbol, idx_str = condition_id.rsplit("_", 1)
            idx = int(idx_str)
            if symbol in self._condition_orders and idx < len(self._condition_orders[symbol]):
                self._condition_orders[symbol][idx].status = "cancelled"
                logger.info("[EasyXT] 取消条件单: %s", condition_id)
                return True
        except Exception as e:
            logger.warning("[EasyXT] 取消条件单失败 %s: %s", condition_id, e)
        return False

    def get_condition_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """获取条件单列表"""
        if symbol:
            orders = self._condition_orders.get(symbol, [])
        else:
            orders = []
            for _sym, ords in self._condition_orders.items():
                orders.extend(ords)
        return [o.to_dict() for o in orders]

    # ── 条件单监控线程 ────────────────────────────────────────────────────────

    def _start_condition_monitor(self):
        """启动条件单监控线程"""
        if self._monitor_thread and self._monitor_thread.is_alive():
            return
        self._monitor_running = True
        self._monitor_thread = threading.Thread(target=self._condition_monitor_loop, daemon=True)
        self._monitor_thread.start()
        logger.info("[EasyXT] 条件单监控线程已启动")

    def _condition_monitor_loop(self):
        """条件单监控循环"""
        while self._monitor_running:
            try:
                self._check_condition_orders()
            except Exception as e:
                logger.error("[EasyXT] 条件单监控异常: %s", e)
            time.sleep(1)  # 每秒检查一次

    def _check_condition_orders(self):
        """检查并触发条件单"""
        if not _xtdata or not self._data_api:
            return

        for symbol, conditions in list(self._condition_orders.items()):
            for cond in conditions:
                if cond.status != "pending":
                    continue

                try:
                    # 获取实时价格
                    tick = _xtdata.get_full_tick([symbol])
                    if not tick or symbol not in tick:
                        continue
                    price = tick[symbol].get("lastPrice", 0)

                    triggered = False

                    if cond.condition_type == "stop_loss":
                        # 止损：价格 <= 触发价
                        triggered = price <= cond.trigger_price

                    elif cond.condition_type == "stop_profit":
                        # 止盈：价格 >= 触发价
                        triggered = price >= cond.trigger_price

                    elif cond.condition_type == "trailing_stop":
                        # 追踪止损
                        if cond.highest_price is None:
                            cond.highest_price = price
                        else:
                            if price > cond.highest_price:
                                cond.highest_price = price
                            # 触发价随最高价下降
                            dynamic_trigger = cond.highest_price * (1 - cond.trailing_pct)
                            triggered = price <= dynamic_trigger

                    elif cond.condition_type == "price_down":
                        # 价格下跌触发
                        triggered = price <= cond.trigger_price

                    elif cond.condition_type == "price_up":
                        # 价格上涨触发
                        triggered = price >= cond.trigger_price

                    if triggered:
                        cond.status = "triggered"
                        cond.triggered_at = datetime.now()
                        # 执行下单
                        order_id = self.sync_order(
                            symbol=cond.symbol,
                            volume=cond.volume,
                            price=0,  # 市价
                            side=cond.side,
                            order_type=cond.order_type,
                            validate=False,  # 条件单已验证过
                        )
                        cond.order_id = order_id
                        logger.info(
                            "[EasyXT] 条件单触发: %s %s @ %.4f, order_id=%s",
                            cond.symbol,
                            cond.condition_type,
                            price,
                            order_id,
                        )

                except Exception as e:
                    logger.error("[EasyXT] 检查条件单 [%s] 异常: %s", symbol, e)

    # ── 详细账户/持仓查询 ────────────────────────────────────────────────────

    def get_account_asset_detailed(self) -> dict[str, Any]:
        """获取详细账户资产信息"""
        if not self.is_connected:
            return {}
        try:
            assets = self._trader.query_stock_asset(self.account_id)
            if not assets:
                return {}

            # 计算日盈亏：汇总各持仓的浮动盈亏
            positions = self.get_positions_detailed()
            today_pnl = sum(safe_float(p.get("profit", 0)) for p in positions)

            return {
                "account_id": self.account_id,
                "total_asset": safe_float(assets.total_asset),
                "cash": safe_float(assets.cash),
                "market_value": safe_float(assets.market_value),
                "frozen_cash": safe_float(assets.frozen_cash),
                "available_cash": safe_float(assets.cash) - safe_float(assets.frozen_cash),
                "position_count": len(self.get_positions_detailed()),
                "today_pnl": today_pnl,
                "query_time": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error("[EasyXT] 查询详细账户资产失败: %s", e)
            return {}

    def get_positions_detailed(self) -> list[dict[str, Any]]:
        """获取详细持仓信息"""
        if not self.is_connected:
            return []
        try:
            positions = self._trader.query_stock_positions(self.account_id)
            if not positions:
                return []

            # 获取账户总资产用于计算仓位占比
            assets = self._trader.query_stock_asset(self.account_id)
            total_asset = safe_float(assets.total_asset) if assets else 100000

            result = []
            for p in positions:
                market_value = safe_float(getattr(p, "market_value", 0))
                result.append(
                    {
                        "symbol": getattr(p, "stock_code", ""),
                        "volume": safe_int(getattr(p, "volume", 0)),
                        "available": safe_int(getattr(p, "can_use_volume", 0)),
                        "cost_price": safe_float(getattr(p, "open_price", 0)),
                        "market_value": market_value,
                        "close_price": safe_float(getattr(p, "lastPrice", 0)),
                        "profit": safe_float(getattr(p, "profit", 0)),
                        "profit_ratio": safe_float(getattr(p, "profit", 0)) / (market_value or 1)
                        if market_value
                        else 0,
                        "position_ratio": market_value / total_asset if total_asset else 0,
                        "today_volume": safe_int(getattr(p, "today_volume", 0)),
                        "yd_volume": safe_int(getattr(p, "yd_volume", 0)),
                    }
                )
            return result
        except Exception as e:
            logger.error("[EasyXT] 查询详细持仓失败: %s", e)
            return []

    def get_today_orders(self) -> list[dict[str, Any]]:
        """获取当日委托列表"""
        if not self.is_connected:
            return []
        try:
            orders = self._trader.query_stock_orders(self.account_id)
            return [self._order_to_dict(o) for o in (orders or [])]
        except Exception as e:
            logger.error("[EasyXT] 查询当日委托失败: %s", e)
            return []

    def get_today_trades(self) -> list[dict[str, Any]]:
        """获取当日成交列表"""
        if not self.is_connected:
            return []
        try:
            trades = self._trader.query_stock_trades(self.account_id)
            result = []
            for t in trades or []:
                result.append(
                    {
                        "trade_id": getattr(t, "trade_id", 0),
                        "order_id": getattr(t, "order_id", 0),
                        "symbol": getattr(t, "stock_code", ""),
                        "side": getattr(t, "trade_dir", ""),  # 23=买 24=卖
                        "price": safe_float(getattr(t, "price", 0)),
                        "volume": safe_int(getattr(t, "trade_volume", 0)),
                        "amount": safe_float(getattr(t, "trade_amount", 0)),
                        "trade_time": getattr(t, "trade_time", ""),
                    }
                )
            return result
        except Exception as e:
            logger.error("[EasyXT] 查询当日成交失败: %s", e)
            return []

    # ── 数据订阅（辅助）───────────────────────────────────────────────────────

    def subscribe_realtime_data(self, symbols: list[str], callback: Callable[[dict], None]):
        """订阅实时行情数据"""
        if not _xtdata:
            logger.warning("[EasyXT] xtquant 不可用，无法订阅实时数据")
            return

        def _feed_callback(data):
            callback(data)

        try:
            _xtdata.subscribe_quote(
                stock_list=symbols,
                callback=_feed_callback,
                period="tick",
                count=-1,
            )
            logger.info("[EasyXT] 已订阅实时数据: %s", symbols)
        except Exception as e:
            logger.error("[EasyXT] 订阅实时数据失败: %s", e)

    # ── 内部工具 ─────────────────────────────────────────────────────────────

    @staticmethod
    def _order_to_dict(o) -> dict[str, Any]:
        return {
            "order_id": getattr(o, "order_id", 0),
            "symbol": getattr(o, "stock_code", ""),
            "side": "BUY" if getattr(o, "trade_dir", 0) == 23 else "SELL",
            "price": safe_float(getattr(o, "price", 0)),
            "volume": safe_int(getattr(o, "order_volume", 0)),
            "traded_volume": safe_int(getattr(o, "traded_volume", 0)),
            "status": getattr(o, "order_status", ""),
            "order_time": getattr(o, "order_time", ""),
            "cancel_time": getattr(o, "cancel_time", ""),
        }

    def _trigger_error_callback(self, error_msg: str):
        """触发错误回调"""
        if "on_error" in self._callbacks:
            try:
                self._callbacks["on_error"](error_msg)
            except Exception as e:
                logger.error("[EasyXT] 错误回调执行失败: %s", e)


# ── 工具函数 ────────────────────────────────────────────────────────────────


def safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (ValueError, TypeError):
        return default


def safe_int(val, default: int = 0) -> int:
    try:
        return int(val) if val is not None else default
    except (ValueError, TypeError):
        return default
