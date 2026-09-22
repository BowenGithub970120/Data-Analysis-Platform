"""
Exchange Rate ORM Model
=======================
美元兑人民币汇率表，按日期存储历史汇率数据。
"""

from sqlalchemy import Column, Date, Float, Integer, String

from backend.src.db.base import Base


class ExchangeRate(Base):
    __tablename__ = "exchange_rate"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date, nullable=False, unique=True, index=True)
    rate = Column(Float, nullable=False)
    create_time = Column(String(30), nullable=False)
    update_time = Column(String(30), nullable=False)
