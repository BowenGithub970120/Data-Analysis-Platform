"""
实盘策略交易 ORM Models
=======================

quant_strategy_positions — 策略持仓快照（按策略+交易对唯一）
quant_strategy_trades    — 策略交易流水（逐笔记录）
"""

from sqlalchemy import Column, Float, Index, String

from backend.src.db.engine import Base


class QuantStrategyPosition(Base):
    """策略持仓快照：记录每个策略在每个交易对上的当前持仓"""

    __tablename__ = "quant_strategy_positions"

    strategy_id = Column(String, primary_key=True, nullable=False)
    symbol = Column(String(30), primary_key=True, nullable=False)
    user_id = Column(String, nullable=False, index=True)
    quantity = Column(Float, nullable=False, default=0)
    avg_cost = Column(Float, nullable=False, default=0)
    realized_pnl = Column(Float, nullable=False, default=0)
    unrealized_pnl = Column(Float, nullable=False, default=0)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (Index("idx_qsp_user_updated", "user_id", "updated_at"),)


class QuantStrategyTrade(Base):
    """策略交易流水：逐笔记录每次成交"""

    __tablename__ = "quant_strategy_trades"

    id = Column(String, primary_key=True, nullable=False)
    strategy_id = Column(String, nullable=False, index=True)
    symbol = Column(String(30), nullable=False)
    user_id = Column(String, nullable=False, index=True)
    trade_type = Column(String(10), nullable=False)  # buy / sell
    price = Column(Float, nullable=False)
    amount = Column(Float, nullable=False)
    commission = Column(Float, nullable=False, default=0)
    commission_ccy = Column(String(10), default="")
    profit = Column(Float)
    created_at = Column(String(30), nullable=False)

    __table_args__ = (Index("idx_qst_strategy_created", "strategy_id", "created_at"),)
