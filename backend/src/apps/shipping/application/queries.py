"""应用层查询定义。

包含海运运价模块的 CQRS 查询（读操作）。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class GetRoutesQuery:
    """查询航线列表。

    Attributes:
        source: 可选的数据来源筛选
    """

    source: str | None = None


@dataclass
class GetPricesQuery:
    """查询运价数据。

    Attributes:
        route_ids: 航线ID列表
        date_start: 开始日期
        date_end: 结束日期
        source: 数据来源筛选
    """

    route_ids: list[int] | None = None
    date_start: date | None = None
    date_end: date | None = None
    source: str | None = None


@dataclass
class GetLatestPricesQuery:
    """查询最新运价（每条航线最新一条记录）。

    Attributes:
        source: 可选的数据来源筛选
    """

    source: str | None = None


@dataclass
class GetRankingQuery:
    """查询涨跌幅排行。

    Attributes:
        limit: 返回条数上限
        sort: 排序方向 (asc/desc)
    """

    limit: int = 10
    sort: str = "desc"


@dataclass
class GetCrawlLogsQuery:
    """查询采集日志。

    Attributes:
        source: 可选的数据来源筛选
        limit: 返回条数上限
    """

    source: str | None = None
    limit: int = 50


@dataclass
class GetStatsQuery:
    """查询数据概览。"""
