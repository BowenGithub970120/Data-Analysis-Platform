"""领域仓储接口（抽象基类）。

定义数据访问契约，不依赖具体 ORM 或数据库实现。
基础设施层负责提供具体实现。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Any

from backend.src.apps.shipping.domain.entities import CrawlLog, ShippingPrice, ShippingRoute


class ShippingRepository(ABC):
    """海运运价仓储接口 —— 定义所有数据访问操作契约。"""

    @abstractmethod
    async def get_routes(self, source: str | None = None) -> list[ShippingRoute]:
        """获取航线列表。

        Args:
            source: 可选的数据来源筛选

        Returns:
            航线实体列表
        """
        ...

    @abstractmethod
    async def get_route_by_code(self, route_code: str) -> ShippingRoute | None:
        """按编码获取航线。

        Args:
            route_code: 航线编码

        Returns:
            ShippingRoute 或 None
        """
        ...

    @abstractmethod
    async def get_prices(
        self,
        route_ids: list[int] | None = None,
        date_start: date | None = None,
        date_end: date | None = None,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询运价数据（含关联航线信息）。

        Args:
            route_ids: 航线ID列表
            date_start: 开始日期
            date_end: 结束日期
            source: 数据来源筛选

        Returns:
            运价字典列表（含 route_code, route_name, source, unit 等关联字段）
        """
        ...

    @abstractmethod
    async def get_latest_prices(self, source: str | None = None) -> list[dict[str, Any]]:
        """获取每条航线的最新运价。

        Args:
            source: 可选的数据来源筛选

        Returns:
            最新运价字典列表
        """
        ...

    @abstractmethod
    async def get_ranking(self, limit: int = 10, sort: str = "desc") -> list[dict[str, Any]]:
        """获取涨跌幅排行。

        Args:
            limit: 返回条数上限
            sort: 排序方向 (asc/desc)

        Returns:
            排行列表
        """
        ...

    @abstractmethod
    async def upsert_prices(self, prices: list[ShippingPrice]) -> int:
        """批量插入或更新运价数据。

        使用 INSERT OR REPLACE 逻辑：同一 (route_id, price_date) 存在则更新，
        不存在则插入。

        Args:
            prices: 运价实体列表

        Returns:
            实际写入的记录数
        """
        ...

    @abstractmethod
    async def save_crawl_log(self, log: CrawlLog) -> CrawlLog:
        """保存采集日志。

        Args:
            log: 采集日志实体

        Returns:
            保存后的采集日志实体（含数据库生成的ID）
        """
        ...

    @abstractmethod
    async def get_crawl_logs(self, source: str | None = None, limit: int = 50) -> list[CrawlLog]:
        """获取采集日志列表。

        Args:
            source: 可选的数据来源筛选
            limit: 返回条数上限

        Returns:
            采集日志实体列表（按时间倒序）
        """
        ...

    @abstractmethod
    async def get_stats(self) -> dict[str, Any]:
        """获取数据概览统计。

        Returns:
            包含 total_routes, total_records, latest_crawl, sources 等统计信息
        """
        ...
