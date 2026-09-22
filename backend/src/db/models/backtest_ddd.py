"""
回测模块 ORM Models（DDD 新版）
==========================

对应统一 DB 中的表：
  - quant_backtests
  - quant_backtest_orders
  - quant_backtest_positions

旧表 backtest_history（backend/src/db/models/backtest.py）保留，供历史数据兼容。
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.src.db.engine import Base


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Backtest(Base):
    __tablename__ = "quant_backtests"

    id = Column(Integer, primary_key=True, index=True)
    strategy_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    initial_capital = Column(Float, nullable=False)
    commission = Column(Float, nullable=False, default=0.0003)

    # 状态
    status = Column(String(20), nullable=False, default="pending", index=True)
    # pending / running / completed / failed / cancelled

    # 结果指标
    final_value = Column(Float, default=0.0)
    total_return = Column(Float, default=0.0)
    annual_return = Column(Float, default=0.0)
    sharpe_ratio = Column(Float, default=0.0)
    max_drawdown = Column(Float, default=0.0)
    max_drawdown_duration = Column(Integer, default=0)
    win_rate = Column(Float, default=0.0)
    profit_loss_ratio = Column(Float, default=0.0)
    total_trades = Column(Integer, default=0)

    # JSON 字段（权益曲线、成交记录等）
    result_json = Column(Text, default="{}")
    equity_curve_json = Column(Text, default="[]")
    trades_json = Column(Text, default="[]")

    # 时间戳
    created_at = Column(String(30), nullable=False, default=_now_str)
    updated_at = Column(String(30), nullable=False, default=_now_str)

    # 关系
    orders = relationship(
        "BacktestOrder",
        back_populates="backtest",
        cascade="all, delete-orphan",
        order_by="BacktestOrder.created_at.asc()",
    )
    positions = relationship(
        "BacktestPosition",
        back_populates="backtest",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_quant_backtests_strategy_status", "strategy_id", "status"),
        Index("idx_quant_backtests_created_at", "created_at"),
        Index("idx_quant_backtests_status_created", "status", "created_at"),  # 新增：按状态+时间查询
    )

    def to_frontend_dict(self) -> dict:
        import json as _json

        def _safe_json(val: str, default=None):
            try:
                return _json.loads(val) if val else default
            except (_json.JSONDecodeError, TypeError):
                return default

        return {
            "id": self.id,
            "strategyId": self.strategy_id,
            "name": self.name,
            "startDate": self.start_date,
            "endDate": self.end_date,
            "initialCapital": self.initial_capital,
            "commission": self.commission,
            "status": self.status,
            "finalValue": self.final_value,
            "totalReturn": self.total_return,
            "annualReturn": self.annual_return,
            "sharpeRatio": self.sharpe_ratio,
            "maxDrawdown": self.max_drawdown,
            "maxDrawdownDuration": self.max_drawdown_duration,
            "winRate": self.win_rate,
            "profitLossRatio": self.profit_loss_ratio,
            "totalTrades": self.total_trades,
            "result": _safe_json(self.result_json, {}),
            "equityCurve": _safe_json(self.equity_curve_json, []),
            "trades": _safe_json(self.trades_json, []),
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }


class BacktestOrder(Base):
    __tablename__ = "quant_backtest_orders"

    id = Column(Integer, primary_key=True, index=True)
    backtest_id = Column(Integer, ForeignKey("quant_backtests.id", ondelete="CASCADE"), nullable=False, index=True)
    stock_code = Column(String(20), nullable=False, index=True)
    side = Column(String(10), nullable=False)  # buy / sell
    order_type = Column(String(10), nullable=False, default="market")
    price = Column(Float, default=0.0)
    quantity = Column(Integer, nullable=False)
    filled_quantity = Column(Integer, default=0)
    avg_fill_price = Column(Float, default=0.0)
    status = Column(String(20), nullable=False, default="pending")
    commission = Column(Float, default=0.0)
    pnl = Column(Float, default=0.0)
    created_at = Column(String(30), nullable=False, default=_now_str)
    filled_at = Column(String(30))

    # 关系
    backtest = relationship("Backtest", back_populates="orders")

    __table_args__ = (
        Index("idx_quant_backtest_orders_backtest_side", "backtest_id", "side"),
        Index("idx_quant_backtest_orders_stock_status", "stock_code", "status"),  # 新增：按股票+状态查询
        Index("idx_quant_backtest_orders_backtest_created", "backtest_id", "created_at"),  # 新增：按回测+时间排序
    )

    def to_frontend_dict(self) -> dict:
        return {
            "id": self.id,
            "backtestId": self.backtest_id,
            "stockCode": self.stock_code,
            "side": self.side,
            "orderType": self.order_type,
            "price": self.price,
            "quantity": self.quantity,
            "filledQuantity": self.filled_quantity,
            "avgFillPrice": self.avg_fill_price,
            "status": self.status,
            "commission": self.commission,
            "pnl": self.pnl,
            "createdAt": self.created_at,
            "filledAt": self.filled_at,
        }


class BacktestPosition(Base):
    __tablename__ = "quant_backtest_positions"

    backtest_id = Column(
        Integer, ForeignKey("quant_backtests.id", ondelete="CASCADE"), nullable=False, primary_key=True
    )
    stock_code = Column(String(20), nullable=False, primary_key=True)
    quantity = Column(Integer, nullable=False, default=0)
    avg_cost = Column(Float, nullable=False, default=0.0)
    current_price = Column(Float, nullable=False, default=0.0)
    realized_pnl = Column(Float, nullable=False, default=0.0)
    updated_at = Column(String(30), nullable=False, default=_now_str)

    # 关系
    backtest = relationship("Backtest", back_populates="positions")

    __table_args__ = (
        Index("idx_quant_backtest_positions_backtest", "backtest_id"),
        Index("idx_quant_backtest_positions_stock", "stock_code"),  # 新增：按股票代码查询
    )

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost(self) -> float:
        return self.quantity * self.avg_cost

    @property
    def unrealized_pnl(self) -> float:
        return self.market_value - self.cost

    @property
    def unrealized_pnl_rate(self) -> float:
        return self.unrealized_pnl / self.cost if self.cost else 0.0

    def to_frontend_dict(self) -> dict:
        return {
            "backtestId": self.backtest_id,
            "stockCode": self.stock_code,
            "quantity": self.quantity,
            "avgCost": self.avg_cost,
            "currentPrice": self.current_price,
            "marketValue": self.market_value,
            "cost": self.cost,
            "unrealizedPnl": self.unrealized_pnl,
            "unrealizedPnlRate": self.unrealized_pnl_rate,
            "realizedPnl": self.realized_pnl,
            "updatedAt": self.updated_at,
        }
