"""回测交易上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class BacktestStatus(Enum):
    """回测状态"""

    PENDING = "pending"  # 待执行
    RUNNING = "running"  # 执行中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"  # 失败
    CANCELLED = "cancelled"  # 已取消


class OrderStatus(Enum):
    """订单状态"""

    PENDING = "pending"  # 待成交
    FILLED = "filled"  # 已成交
    PARTIAL = "partial"  # 部分成交
    CANCELLED = "cancelled"  # 已取消
    REJECTED = "rejected"  # 已拒绝


class OrderSide(Enum):
    """订单方向"""

    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    """订单类型"""

    MARKET = "market"  # 市价单
    LIMIT = "limit"  # 限价单
    STOP = "stop"  # 止损单


@dataclass
class Backtest:
    """
    回测聚合根

    代表一次完整的回测执行。

    Attributes:
        id: 回测ID
        strategy_id: 关联策略ID
        name: 回测名称
        start_date: 开始日期
        end_date: 结束日期
        initial_capital: 初始资金
        status: 回测状态
        created_at: 创建时间
        completed_at: 完成时间
        result: 回测结果
    """

    id: int | None = None
    strategy_id: int = 0
    name: str = ""
    start_date: date = field(default_factory=date.today)
    end_date: date = field(default_factory=date.today)
    initial_capital: float = 1000000.0
    commission: float = 0.0003
    status: BacktestStatus = BacktestStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: datetime | None = None
    result: dict[str, Any] | None = None

    # 回测结果指标
    final_value: float = 0.0
    total_return: float = 0.0
    annual_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_duration: int = 0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    total_trades: int = 0

    def start(self) -> None:
        """开始回测"""
        self.status = BacktestStatus.RUNNING

    def complete(self, result: dict[str, Any]) -> None:
        """完成回测"""
        self.status = BacktestStatus.COMPLETED
        self.completed_at = datetime.now()
        self.result = result
        self._extract_metrics(result)

    def fail(self, error: str) -> None:
        """回测失败"""
        self.status = BacktestStatus.FAILED
        self.completed_at = datetime.now()
        self.result = {"error": error}

    def cancel(self) -> None:
        """取消回测"""
        if self.status in (BacktestStatus.PENDING, BacktestStatus.RUNNING):
            self.status = BacktestStatus.CANCELLED

    @staticmethod
    def _to_float(value: Any, default: float = 0.0) -> float:
        """把引擎返回的指标转成 float。

        真实引擎（backtrader_engine）返回的是**数值**（如 total_return=0.1523），
        而旧实现按字符串处理（.replace("%","")），遇到数值直接 AttributeError。
        这里同时兼容两种形态：
          - 数值 → 原样使用
          - 字符串 → 去掉货币符号、千分位、百分号；带 % 的按百分数换算
        """
        if value is None:
            return default
        if isinstance(value, (int, float)):
            return float(value)
        text = str(value).strip().replace("¥", "").replace(",", "").replace(" ", "")
        if not text:
            return default
        is_percent = text.endswith("%")
        if is_percent:
            text = text[:-1]
        try:
            number = float(text)
        except ValueError:
            return default
        return number / 100.0 if is_percent else number

    def _extract_metrics(self, result: dict[str, Any]) -> None:
        """从结果中提取关键指标"""
        if "summary" in result:
            summary = result["summary"] or {}
            self.final_value = self._to_float(summary.get("final_value"))
            total_return = self._to_float(summary.get("total_return"))
            self.total_return = total_return / 100.0 if total_return > 1 else total_return
            annual_return = self._to_float(summary.get("annual_return"))
            self.annual_return = annual_return / 100.0 if annual_return > 1 else annual_return
            self.sharpe_ratio = self._to_float(summary.get("sharpe_ratio"))
            max_drawdown = self._to_float(summary.get("max_drawdown"))
            self.max_drawdown = max_drawdown / 100.0 if max_drawdown > 1 else max_drawdown
            self.max_drawdown_duration = summary.get("max_drawdown_duration", 0)
            win_rate = self._to_float(summary.get("win_rate"))
            self.win_rate = win_rate / 100.0 if win_rate > 1 else win_rate
            self.profit_loss_ratio = self._to_float(summary.get("profit_loss_ratio"))
            self.total_trades = summary.get("total_trades", 0)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "strategy_id": self.strategy_id,
            "name": self.name,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "initial_capital": self.initial_capital,
            "commission": self.commission,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "final_value": self.final_value,
            "total_return": self.total_return,
            "annual_return": self.annual_return,
            "sharpe_ratio": self.sharpe_ratio,
            "max_drawdown": self.max_drawdown,
            "max_drawdown_duration": self.max_drawdown_duration,
            "win_rate": self.win_rate,
            "profit_loss_ratio": self.profit_loss_ratio,
            "total_trades": self.total_trades,
        }


@dataclass
class Order:
    """
    订单实体

    Attributes:
        id: 订单ID
        backtest_id: 关联回测ID
        stock_code: 股票代码
        side: 买卖方向
        order_type: 订单类型
        price: 价格
        quantity: 数量
        filled_quantity: 成交数量
        status: 订单状态
        created_at: 创建时间
        filled_at: 成交时间
    """

    id: int | None = None
    backtest_id: int = 0
    stock_code: str = ""
    side: OrderSide = OrderSide.BUY
    order_type: OrderType = OrderType.MARKET
    price: float = 0.0
    quantity: int = 0
    filled_quantity: int = 0
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    filled_at: datetime | None = None

    @property
    def is_buy(self) -> bool:
        return self.side == OrderSide.BUY

    @property
    def is_sell(self) -> bool:
        return self.side == OrderSide.SELL

    @property
    def remaining_quantity(self) -> int:
        return self.quantity - self.filled_quantity

    def fill(self, quantity: int, price: float) -> None:
        """成交"""
        self.filled_quantity = quantity
        self.price = price
        self.status = OrderStatus.FILLED
        self.filled_at = datetime.now()

    def cancel(self) -> None:
        """取消订单"""
        if self.status == OrderStatus.PENDING:
            self.status = OrderStatus.CANCELLED

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "backtest_id": self.backtest_id,
            "stock_code": self.stock_code,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "price": self.price,
            "quantity": self.quantity,
            "filled_quantity": self.filled_quantity,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "filled_at": self.filled_at.isoformat() if self.filled_at else None,
        }


@dataclass
class Position:
    """
    持仓实体

    Attributes:
        backtest_id: 关联回测ID
        stock_code: 股票代码
        quantity: 持仓数量
        avg_cost: 平均成本
        current_price: 当前价格
        market_value: 市值
        unrealized_pnl: 浮动盈亏
        realized_pnl: 已实现盈亏
    """

    backtest_id: int = 0
    stock_code: str = ""
    quantity: int = 0
    avg_cost: float = 0.0
    current_price: float = 0.0
    realized_pnl: float = 0.0

    @property
    def market_value(self) -> float:
        """市值"""
        return self.quantity * self.current_price

    @property
    def cost(self) -> float:
        """持仓成本"""
        return self.quantity * self.avg_cost

    @property
    def unrealized_pnl(self) -> float:
        """浮动盈亏"""
        return self.market_value - self.cost

    @property
    def unrealized_pnl_rate(self) -> float:
        """浮动盈亏率"""
        if self.cost == 0:
            return 0.0
        return self.unrealized_pnl / self.cost

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "backtest_id": self.backtest_id,
            "stock_code": self.stock_code,
            "quantity": self.quantity,
            "avg_cost": self.avg_cost,
            "current_price": self.current_price,
            "market_value": self.market_value,
            "cost": self.cost,
            "unrealized_pnl": self.unrealized_pnl,
            "unrealized_pnl_rate": self.unrealized_pnl_rate,
            "realized_pnl": self.realized_pnl,
        }
