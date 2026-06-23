"""
量化策略 ORM Models
===================
对应原表 quant_strategies + quant_strategy_versions（database/data/quant_strategy.db）
"""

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

from backend.db.engine import Base


class Strategy(Base):
    __tablename__ = "quant_strategies"

    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    code = Column(Text, default="")
    params = Column(Text, default="{}")
    asset_class = Column(String(20), default="stock")
    status = Column(String(20), default="draft")
    tags = Column(Text, default="[]")
    template_id = Column(String)
    latest_evaluation = Column(Text)
    score = Column(Float)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    # 关系
    versions = relationship(
        "StrategyVersion",
        back_populates="strategy",
        cascade="all, delete-orphan",
        order_by="StrategyVersion.created_at.desc()",
    )

    __table_args__ = (Index("idx_quant_strategies_user_updated", "user_id", "updated_at"),)


class StrategyVersion(Base):
    __tablename__ = "quant_strategy_versions"

    id = Column(String, primary_key=True)
    strategy_id = Column(String, ForeignKey("quant_strategies.id", ondelete="CASCADE"), nullable=False)
    version_name = Column(String(80), nullable=False)
    code = Column(Text, default="")
    params = Column(Text, default="{}")
    summary = Column(Text, default="")
    is_default = Column(Integer, default=0)
    created_at = Column(String(30), nullable=False)

    # 关系
    strategy = relationship("Strategy", back_populates="versions")

    __table_args__ = (Index("idx_quant_strategy_versions_strategy_created", "strategy_id", "created_at"),)
