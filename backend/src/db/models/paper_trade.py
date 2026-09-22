"""
模拟交易 ORM Models
===================
对应原表 quant_paper_accounts / quant_paper_orders / quant_paper_positions
（已迁移至 data/app/unified.db）
"""

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.src.db.engine import Base


class PaperAccount(Base):
    __tablename__ = "quant_paper_accounts"

    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    initial_cash = Column(Float, nullable=False)
    current_cash = Column(Float, nullable=False)
    strategy_id = Column(String)
    strategy_name = Column(String)
    strategy_code = Column(Text)
    strategy_params = Column(Text, default="{}")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    # 关系
    orders = relationship(
        "PaperOrder",
        back_populates="account",
        cascade="all, delete-orphan",
        order_by="PaperOrder.created_at.desc()",
    )
    positions = relationship(
        "PaperPosition",
        back_populates="account",
        cascade="all, delete-orphan",
    )

    __table_args__ = (Index("idx_quant_paper_accounts_user_created", "user_id", "created_at"),)


class PaperOrder(Base):
    __tablename__ = "quant_paper_orders"

    id = Column(String, primary_key=True)
    account_id = Column(String, ForeignKey("quant_paper_accounts.id", ondelete="CASCADE"), nullable=False)
    symbol = Column(String(30), nullable=False)
    side = Column(String(10), nullable=False)  # buy / sell
    order_type = Column(String(10), nullable=False)  # market / limit / stop
    quantity = Column(Float, nullable=False)
    price = Column(Float)
    stop_price = Column(Float)
    status = Column(String(20), nullable=False)  # pending/filled/canceled/rejected
    filled_qty = Column(Float, default=0)
    avg_fill_price = Column(Float, default=0)
    commission = Column(Float, default=0)
    reject_reason = Column(Text)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)
    filled_at = Column(String(30))
    # 业务幂等号（客户端提供；同账户内唯一，重复提交返回既有订单）
    biz_req_no = Column(String(64), nullable=True)

    # 关系
    account = relationship("PaperAccount", back_populates="orders")

    __table_args__ = (
        Index("idx_quant_paper_orders_account_created", "account_id", "created_at"),
        Index("uq_quant_paper_orders_biz_req", "account_id", "biz_req_no", unique=True),
    )


class PaperPosition(Base):
    __tablename__ = "quant_paper_positions"

    account_id = Column(
        String, ForeignKey("quant_paper_accounts.id", ondelete="CASCADE"), nullable=False, primary_key=True
    )
    symbol = Column(String(30), nullable=False, primary_key=True)
    quantity = Column(Float, nullable=False, default=0)
    avg_cost = Column(Float, nullable=False, default=0)
    realized_pnl = Column(Float, nullable=False, default=0)
    last_price = Column(Float, nullable=False, default=0)
    updated_at = Column(String(30), nullable=False)

    # 关系
    account = relationship("PaperAccount", back_populates="positions")
