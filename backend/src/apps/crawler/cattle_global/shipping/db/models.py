"""海运运价模块 ORM 模型 —— SQLAlchemy 2.0 Mapped 类型注解。

合并自 backend/db/models/shipping/ 下的三个独立 ORM 文件：
  - shipping_route.py  → ShippingRouteORM（航线定义）
  - shipping_price.py  → ShippingPriceORM（运价指数数据）
  - shipping_crawl_log.py → ShippingCrawlLogORM（采集日志）

对应独立数据库 shipping_freight.db 中的三张表。
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ShippingRouteORM —— 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ShippingRouteORM(Base):
    """海运航线 ORM 模型。

    每条航线由 route_code 唯一标识，origin_countries 以 JSON 数组字符串存储。
    """

    __tablename__ = "shipping_routes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="主键ID")
    route_code: Mapped[str] = mapped_column(
        String(50), unique=True, index=True, nullable=False, comment="航线编码（唯一标识）"
    )
    route_name: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="航线名称"
    )
    source: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, comment="数据来源: CICFI/XSIC/FBX/WCI/SEARATES/BDI"
    )
    origin_region: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="起运地区"
    )
    origin_countries: Mapped[str] = mapped_column(
        String(500), nullable=False, comment="起运国家列表（JSON数组字符串）"
    )
    destination: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="目的港/目的地"
    )
    unit: Mapped[str] = mapped_column(
        String(30), nullable=False, comment="运价单位（如 USD/FEU, USD/tonne）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False, comment="更新时间"
    )

    def to_dict(self) -> dict:
        """将 ORM 模型转换为字典，供 API 响应使用。"""
        return {
            "id": self.id,
            "route_code": self.route_code,
            "route_name": self.route_name,
            "source": self.source,
            "origin_region": self.origin_region,
            "origin_countries": self.origin_countries,
            "destination": self.destination,
            "unit": self.unit,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<ShippingRouteORM(id={self.id}, code={self.route_code!r}, source={self.source!r})>"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ShippingPriceORM —— 运价指数数据
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ShippingPriceORM(Base):
    """海运运价指数 ORM 模型。

    每行记录一条航线在某一天的运价指数，包含：
    - index_value: 当前运价指数值
    - prev_value: 前一期运价指数值（用于计算涨跌幅）
    - change_pct: 变化百分比

    唯一约束: (route_id, price_date) 确保同一航线同一天只有一条记录。
    """

    __tablename__ = "shipping_prices"

    __table_args__ = (
        UniqueConstraint("route_id", "price_date", name="uq_route_price_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="主键ID")
    route_id: Mapped[int] = mapped_column(
        ForeignKey("shipping_routes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
        comment="关联航线ID",
    )
    price_date: Mapped[date] = mapped_column(
        Date, index=True, nullable=False, comment="运价日期"
    )
    index_value: Mapped[float] = mapped_column(
        Float, nullable=False, comment="运价指数值"
    )
    prev_value: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="前一期运价指数值"
    )
    change_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="变化百分比（如 2.5 表示 +2.5%）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="创建时间"
    )

    def to_dict(self) -> dict:
        """将 ORM 模型转换为字典，供 API 响应使用。"""
        return {
            "id": self.id,
            "route_id": self.route_id,
            "price_date": self.price_date.isoformat() if self.price_date else None,
            "index_value": self.index_value,
            "prev_value": self.prev_value,
            "change_pct": self.change_pct,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<ShippingPriceORM(id={self.id}, route_id={self.route_id}, "
            f"date={self.price_date}, value={self.index_value})>"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ShippingCrawlLogORM —— 采集日志
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ShippingCrawlLogORM(Base):
    """海运运价采集日志 ORM 模型。

    记录每次采集任务的来源、状态、采集条数和错误信息。
    """

    __tablename__ = "shipping_crawl_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="主键ID")
    source: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, comment="采集来源: CICFI/XSIC/FBX/WCI/SEARATES/BDI"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="采集状态: SUCCESS/PARTIAL/FAILED"
    )
    records_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="采集记录数"
    )
    error_message: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="错误信息（失败时填充）"
    )
    crawled_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="采集执行时间"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="记录创建时间"
    )

    def to_dict(self) -> dict:
        """将 ORM 模型转换为字典，供 API 响应使用。"""
        return {
            "id": self.id,
            "source": self.source,
            "status": self.status,
            "records_count": self.records_count,
            "error_message": self.error_message,
            "crawled_at": self.crawled_at.isoformat() if self.crawled_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<ShippingCrawlLogORM(id={self.id}, source={self.source!r}, "
            f"status={self.status!r}, records={self.records_count})>"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ScfisFuturesORM —— SCFIS 欧线期货 OHLCV 数据
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ScfisFuturesORM(Base):
    """SCFIS 欧线期货 ORM 模型。

    存储 SCFIS 欧线期货的日度 OHLCV 数据。
    注意：Excel 中仅有 close/settle/volume/open_interest，无真正的 O/H/L。
    导入时 open/high/low 均填入 close 值（蜡烛图显示为十字星）。

    唯一约束: (trade_date, contract_type) 确保同一合约类型同一天只有一条记录。
    """

    __tablename__ = "scfis_futures"

    __table_args__ = (
        UniqueConstraint("trade_date", "contract_type", name="uq_scfis_date_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="主键ID")
    trade_date: Mapped[date] = mapped_column(
        Date, index=True, nullable=False, comment="交易日期"
    )
    open: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, comment="开盘价"
    )
    high: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, comment="最高价"
    )
    low: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, comment="最低价"
    )
    close: Mapped[float] = mapped_column(
        Float, nullable=False, comment="收盘价"
    )
    settle: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="结算价"
    )
    volume: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="成交量（手）"
    )
    open_interest: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="持仓量（手）"
    )
    contract_type: Mapped[str] = mapped_column(
        String(20), default="active", nullable=False, comment="合约类型: active(活跃)/continuous(连续)"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="创建时间"
    )

    def to_dict(self) -> dict:
        """将 ORM 模型转换为字典，供 API 响应使用。"""
        return {
            "id": self.id,
            "trade_date": self.trade_date.isoformat() if self.trade_date else None,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "settle": self.settle,
            "volume": self.volume,
            "open_interest": self.open_interest,
            "contract_type": self.contract_type,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<ScfisFuturesORM(id={self.id}, date={self.trade_date}, "
            f"close={self.close}, contract_type={self.contract_type!r})>"
        )
