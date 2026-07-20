"""仓储实现层 —— 为海运运价模块提供 ShippingRepository 接口的具体实现。

使用 SQLAlchemy 2.0 异步会话操作 shipping_freight.db。
从 backend/src/apps/shipping/infrastructure/repositories.py 迁移，
ORM 导入路径调整为 cattle_global 模块内的 ..db.models。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import desc, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.src.apps.crawler.cattle_global.shipping.db.models import (
    ScfisFuturesORM,
    ShippingCrawlLogORM,
    ShippingPriceORM,
    ShippingRouteORM,
)
from backend.src.apps.crawler.cattle_global.shipping.domain.entities import (
    CrawlLog,
    ShippingPrice,
    ShippingRoute,
)
from backend.src.apps.crawler.cattle_global.shipping.domain.repositories import (
    ShippingRepository,
)

logger = logging.getLogger(__name__)


class SqlShippingRepository(ShippingRepository):
    """SQLAlchemy 异步仓储实现 —— 操作 shipping_freight.db。

    使用 SQLAlchemy 2.0 异步 API（select/insert/update），
    通过 async session 与 SQLite 交互。
    """

    def __init__(self, session: AsyncSession) -> None:
        """初始化仓储。

        Args:
            session: SQLAlchemy 异步会话（由 get_async_db 依赖注入提供）
        """
        self._session = session

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 航线查询
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_routes(self, source: str | None = None) -> list[ShippingRoute]:
        """获取航线列表，支持按数据来源筛选。"""
        stmt = select(ShippingRouteORM).order_by(ShippingRouteORM.id)
        if source:
            stmt = stmt.where(ShippingRouteORM.source == source)

        result = await self._session.execute(stmt)
        orm_list = result.scalars().all()
        return [self._orm_to_route_entity(orm) for orm in orm_list]

    async def get_route_by_code(self, route_code: str) -> ShippingRoute | None:
        """按编码获取航线。"""
        stmt = select(ShippingRouteORM).where(ShippingRouteORM.route_code == route_code)
        result = await self._session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            return None
        return self._orm_to_route_entity(orm)

    async def insert_route(self, route: ShippingRoute) -> ShippingRoute:
        """插入新航线。

        Args:
            route: 航线实体

        Returns:
            插入后的航线实体（含数据库生成的ID）
        """
        orm = ShippingRouteORM(
            route_code=route.route_code,
            route_name=route.route_name,
            source=route.source,
            origin_region=route.origin_region,
            origin_countries=route.origin_countries,
            destination=route.destination,
            unit=route.unit,
        )
        self._session.add(orm)
        await self._session.flush()
        await self._session.refresh(orm)
        return self._orm_to_route_entity(orm)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 运价查询
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_prices(
        self,
        route_ids: list[int] | None = None,
        date_start: date | None = None,
        date_end: date | None = None,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询运价数据（JOIN 航线表，返回含航线信息的完整数据）。"""
        stmt = select(
            ShippingPriceORM,
            ShippingRouteORM.route_code,
            ShippingRouteORM.route_name,
            ShippingRouteORM.source,
            ShippingRouteORM.unit,
        ).join(ShippingRouteORM, ShippingPriceORM.route_id == ShippingRouteORM.id)

        if route_ids:
            stmt = stmt.where(ShippingPriceORM.route_id.in_(route_ids))
        if date_start:
            stmt = stmt.where(ShippingPriceORM.price_date >= date_start)
        if date_end:
            stmt = stmt.where(ShippingPriceORM.price_date <= date_end)
        if source:
            stmt = stmt.where(ShippingRouteORM.source == source)

        stmt = stmt.order_by(ShippingPriceORM.price_date.desc(), ShippingPriceORM.route_id)

        result = await self._session.execute(stmt)
        rows = result.all()
        return [self._row_to_price_dict(row) for row in rows]

    async def get_latest_prices(self, source: str | None = None) -> list[dict[str, Any]]:
        """获取每条航线的最新运价。

        使用子查询：先找每条航线的最大 price_date，再 JOIN 获取完整数据。
        """
        latest_date_subq = (
            select(
                ShippingPriceORM.route_id,
                func.max(ShippingPriceORM.price_date).label("max_date"),
            )
            .group_by(ShippingPriceORM.route_id)
            .subquery()
        )

        stmt = (
            select(
                ShippingPriceORM,
                ShippingRouteORM.route_code,
                ShippingRouteORM.route_name,
                ShippingRouteORM.source,
                ShippingRouteORM.unit,
            )
            .join(ShippingRouteORM, ShippingPriceORM.route_id == ShippingRouteORM.id)
            .join(
                latest_date_subq,
                (ShippingPriceORM.route_id == latest_date_subq.c.route_id)
                & (ShippingPriceORM.price_date == latest_date_subq.c.max_date),
            )
        )

        if source:
            stmt = stmt.where(ShippingRouteORM.source == source)

        stmt = stmt.order_by(ShippingRouteORM.id)

        result = await self._session.execute(stmt)
        rows = result.all()
        return [self._row_to_price_dict(row) for row in rows]

    async def get_ranking(self, limit: int = 10, sort: str = "desc") -> list[dict[str, Any]]:
        """获取涨跌幅排行。

        基于最新运价记录的 change_pct 排序。
        """
        latest_subq = (
            select(
                ShippingPriceORM.route_id,
                func.max(ShippingPriceORM.id).label("max_id"),
            )
            .group_by(ShippingPriceORM.route_id)
            .subquery()
        )

        stmt = (
            select(
                ShippingPriceORM,
                ShippingRouteORM.route_code,
                ShippingRouteORM.route_name,
                ShippingRouteORM.source,
                ShippingRouteORM.unit,
            )
            .join(ShippingRouteORM, ShippingPriceORM.route_id == ShippingRouteORM.id)
            .join(
                latest_subq,
                (ShippingPriceORM.route_id == latest_subq.c.route_id) & (ShippingPriceORM.id == latest_subq.c.max_id),
            )
        )

        stmt = stmt.where(ShippingPriceORM.change_pct.isnot(None))

        if sort == "asc":
            stmt = stmt.order_by(ShippingPriceORM.change_pct.asc())
        else:
            stmt = stmt.order_by(ShippingPriceORM.change_pct.desc())

        stmt = stmt.limit(limit)

        result = await self._session.execute(stmt)
        rows = result.all()
        return [self._row_to_price_dict(row) for row in rows]

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 写入操作
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def upsert_prices(self, prices: list[ShippingPrice]) -> int:
        """批量 upsert 运价数据。

        使用 SQLite 的 INSERT ... ON CONFLICT DO UPDATE 语义：
        对每条记录，先尝试 MERGE（通过原生 SQL），
        如果 (route_id, price_date) 已存在则更新，否则插入。

        返回实际写入的记录数。
        """
        if not prices:
            return 0

        written_count = 0
        for price in prices:
            upsert_sql = text("""
                INSERT INTO shipping_prices (route_id, price_date, index_value, prev_value, change_pct, created_at)
                VALUES (:route_id, :price_date, :index_value, :prev_value, :change_pct, datetime('now'))
                ON CONFLICT (route_id, price_date)
                DO UPDATE SET
                    index_value = excluded.index_value,
                    prev_value = excluded.prev_value,
                    change_pct = excluded.change_pct
            """)
            await self._session.execute(
                upsert_sql,
                {
                    "route_id": price.route_id,
                    "price_date": price.price_date,
                    "index_value": price.index_value,
                    "prev_value": price.prev_value,
                    "change_pct": price.change_pct,
                },
            )
            written_count += 1

        await self._session.flush()
        return written_count

    async def save_crawl_log(self, log: CrawlLog) -> CrawlLog:
        """保存采集日志。"""
        orm = ShippingCrawlLogORM(
            source=log.source,
            status=log.status,
            records_count=log.records_count,
            error_message=log.error_message,
            crawled_at=log.crawled_at or datetime.now(timezone.utc),
        )
        self._session.add(orm)
        await self._session.flush()
        await self._session.refresh(orm)

        log.id = orm.id
        log.created_at = orm.created_at
        return log

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 日志查询
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_crawl_logs(self, source: str | None = None, limit: int = 50) -> list[CrawlLog]:
        """获取采集日志列表（按时间倒序）。"""
        stmt = select(ShippingCrawlLogORM).order_by(desc(ShippingCrawlLogORM.crawled_at))

        if source:
            stmt = stmt.where(ShippingCrawlLogORM.source == source)

        stmt = stmt.limit(limit)

        result = await self._session.execute(stmt)
        orm_list = result.scalars().all()
        return [self._orm_to_crawl_log_entity(orm) for orm in orm_list]

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 统计查询
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_stats(self) -> dict[str, Any]:
        """获取数据概览统计。

        包含：航线总数、运价记录总数、最近采集时间、各数据源统计。
        """
        total_routes_result = await self._session.execute(select(func.count()).select_from(ShippingRouteORM))
        total_routes: int = total_routes_result.scalar_one()

        total_records_result = await self._session.execute(select(func.count()).select_from(ShippingPriceORM))
        total_records: int = total_records_result.scalar_one()

        latest_crawl_result = await self._session.execute(select(func.max(ShippingCrawlLogORM.crawled_at)))
        latest_crawl_dt: datetime | None = latest_crawl_result.scalar_one()
        latest_crawl: str | None = latest_crawl_dt.isoformat() if latest_crawl_dt else None

        sources_result = await self._session.execute(
            select(
                ShippingRouteORM.source,
                func.count(ShippingRouteORM.id.distinct()).label("route_count"),
            ).group_by(ShippingRouteORM.source)
        )
        source_rows = sources_result.all()

        sources_stats: list[dict[str, Any]] = []
        for row in source_rows:
            source_name: str = row[0]
            route_count: int = row[1]

            price_count_result = await self._session.execute(
                select(func.count())
                .select_from(ShippingPriceORM)
                .join(ShippingRouteORM, ShippingPriceORM.route_id == ShippingRouteORM.id)
                .where(ShippingRouteORM.source == source_name)
            )
            price_count: int = price_count_result.scalar_one()

            latest_date_result = await self._session.execute(
                select(func.max(ShippingPriceORM.price_date))
                .join(ShippingRouteORM, ShippingPriceORM.route_id == ShippingRouteORM.id)
                .where(ShippingRouteORM.source == source_name)
            )
            latest_date_val: date | None = latest_date_result.scalar_one()

            last_log_result = await self._session.execute(
                select(ShippingCrawlLogORM)
                .where(ShippingCrawlLogORM.source == source_name)
                .order_by(desc(ShippingCrawlLogORM.crawled_at))
                .limit(1)
            )
            last_log = last_log_result.scalar_one_or_none()

            sources_stats.append(
                {
                    "source": source_name,
                    "route_count": route_count,
                    "price_count": price_count,
                    "latest_date": latest_date_val.isoformat() if latest_date_val else None,
                    "last_crawl": last_log.crawled_at.isoformat() if last_log and last_log.crawled_at else None,
                    "last_status": last_log.status if last_log else None,
                }
            )

        return {
            "total_routes": total_routes,
            "total_records": total_records,
            "latest_crawl": latest_crawl,
            "sources": sources_stats,
        }

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Section 查询
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_prices_by_source_list(
        self,
        sources: list[str],
        date_start: date | None = None,
        date_end: date | None = None,
    ) -> list[dict[str, Any]]:
        """按数据来源列表查询运价数据（用于 Section API）。

        Args:
            sources: 数据来源列表（如 ["BDI", "BDTI", "CDFI"]）
            date_start: 可选开始日期
            date_end: 可选结束日期

        Returns:
            运价字典列表（含关联航线信息）
        """
        if not sources:
            return []

        stmt = (
            select(
                ShippingPriceORM,
                ShippingRouteORM.route_code,
                ShippingRouteORM.route_name,
                ShippingRouteORM.source,
                ShippingRouteORM.unit,
            )
            .join(ShippingRouteORM, ShippingPriceORM.route_id == ShippingRouteORM.id)
            .where(ShippingRouteORM.source.in_(sources))
        )

        if date_start:
            stmt = stmt.where(ShippingPriceORM.price_date >= date_start)
        if date_end:
            stmt = stmt.where(ShippingPriceORM.price_date <= date_end)

        stmt = stmt.order_by(ShippingPriceORM.price_date.asc(), ShippingPriceORM.route_id)

        result = await self._session.execute(stmt)
        rows = result.all()
        return [self._row_to_price_dict(row) for row in rows]

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SCFIS 期货操作
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def upsert_scfis_futures(self, futures: list[dict[str, object]]) -> int:
        """批量插入或更新 SCFIS 期货数据。

        使用原生 SQL 的 INSERT ... ON CONFLICT DO UPDATE 实现 upsert。

        Args:
            futures: 期货数据字典列表，每个 dict 包含:
                     trade_date, open, high, low, close, settle, volume,
                     open_interest, contract_type

        Returns:
            实际写入的记录数
        """
        if not futures:
            return 0

        written_count = 0
        for f in futures:
            upsert_sql = text("""
                INSERT INTO scfis_futures
                    (trade_date, open, high, low, close, settle, volume, open_interest, contract_type, created_at)
                VALUES
                    (:trade_date, :open, :high, :low, :close, :settle, :volume, :open_interest, :contract_type, datetime('now'))
                ON CONFLICT (trade_date, contract_type)
                DO UPDATE SET
                    open = excluded.open,
                    high = excluded.high,
                    low = excluded.low,
                    close = excluded.close,
                    settle = excluded.settle,
                    volume = excluded.volume,
                    open_interest = excluded.open_interest
            """)
            await self._session.execute(
                upsert_sql,
                {
                    "trade_date": f["trade_date"],
                    "open": float(f["open"]),
                    "high": float(f["high"]),
                    "low": float(f["low"]),
                    "close": float(f["close"]),
                    "settle": f.get("settle"),
                    "volume": int(f.get("volume", 0)),
                    "open_interest": int(f.get("open_interest", 0)),
                    "contract_type": str(f.get("contract_type", "active")),
                },
            )
            written_count += 1

        await self._session.flush()
        return written_count

    async def get_scfis_futures(
        self,
        contract_type: str | None = None,
        date_start: date | None = None,
        date_end: date | None = None,
    ) -> list[dict[str, Any]]:
        """查询 SCFIS 期货数据。

        Args:
            contract_type: 合约类型筛选（active/continuous），默认不筛选
            date_start: 可选开始日期
            date_end: 可选结束日期

        Returns:
            期货数据字典列表
        """
        stmt = select(ScfisFuturesORM).order_by(ScfisFuturesORM.trade_date.asc())

        if contract_type:
            stmt = stmt.where(ScfisFuturesORM.contract_type == contract_type)
        if date_start:
            stmt = stmt.where(ScfisFuturesORM.trade_date >= date_start)
        if date_end:
            stmt = stmt.where(ScfisFuturesORM.trade_date <= date_end)

        result = await self._session.execute(stmt)
        orm_list = result.scalars().all()
        return [orm.to_dict() for orm in orm_list]

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有辅助方法：ORM → 领域实体 / 字典 转换
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _orm_to_route_entity(orm: ShippingRouteORM) -> ShippingRoute:
        """将 ORM 模型转换为 ShippingRoute 领域实体。"""
        return ShippingRoute(
            id=orm.id,
            route_code=orm.route_code,
            route_name=orm.route_name,
            source=orm.source,
            origin_region=orm.origin_region,
            origin_countries=orm.origin_countries,
            destination=orm.destination,
            unit=orm.unit,
            created_at=orm.created_at,
            updated_at=orm.updated_at,
        )

    @staticmethod
    def _orm_to_price_entity(orm: ShippingPriceORM) -> ShippingPrice:
        """将 ORM 模型转换为 ShippingPrice 领域实体。"""
        return ShippingPrice(
            id=orm.id,
            route_id=orm.route_id,
            price_date=orm.price_date,
            index_value=orm.index_value,
            prev_value=orm.prev_value,
            change_pct=orm.change_pct,
            created_at=orm.created_at,
        )

    @staticmethod
    def _orm_to_crawl_log_entity(orm: ShippingCrawlLogORM) -> CrawlLog:
        """将 ORM 模型转换为 CrawlLog 领域实体。"""
        return CrawlLog(
            id=orm.id,
            source=orm.source,
            status=orm.status,
            records_count=orm.records_count,
            error_message=orm.error_message,
            crawled_at=orm.crawled_at,
            created_at=orm.created_at,
        )

    @staticmethod
    def _row_to_price_dict(row: Any) -> dict[str, Any]:
        """将 JOIN 查询结果行转换为运价字典（含航线信息）。"""
        price_orm: ShippingPriceORM = row[0]
        route_code: str = row[1]
        route_name: str = row[2]
        source: str = row[3]
        unit: str = row[4]

        return {
            "route_id": price_orm.route_id,
            "route_code": route_code,
            "route_name": route_name,
            "source": source,
            "price_date": price_orm.price_date.isoformat() if price_orm.price_date else None,
            "index_value": price_orm.index_value,
            "prev_value": price_orm.prev_value,
            "change_pct": price_orm.change_pct,
            "unit": unit,
        }
