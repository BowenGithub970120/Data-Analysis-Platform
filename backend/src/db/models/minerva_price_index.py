"""Minerva-南美牛肉现货价格指数 ORM 模型"""

from __future__ import annotations

from sqlalchemy import Column, Float, Integer, String, UniqueConstraint

from backend.src.db.base import Base


class MinervaPriceIndex(Base):
    """Minerva-南美牛肉现货价格指数表（周度数据）"""

    __tablename__ = "minerva_price_index"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, index=True, comment="日期，格式 YYYY-MM-DD")
    index_value = Column(Float, nullable=False, comment="指数值")
    spot_price = Column(Float, nullable=True, comment="现货价格（元/千克）")

    __table_args__ = (
        UniqueConstraint("date", name="uq_minerva_date"),
        {"comment": "Minerva-南美牛肉现货价格指数表（周度）"},
    )
