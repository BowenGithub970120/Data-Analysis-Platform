"""领域实体定义。

包含海运运价模块的核心业务实体，使用 dataclass 保持纯 Python 实现。
不依赖任何 ORM 或框架，仅表达业务概念。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class ShippingRoute:
    """航线实体 —— 表示一条海运航线。

    Attributes:
        route_code: 航线编码（唯一标识）
        route_name: 航线名称
        source: 数据来源
        origin_region: 起运地区
        origin_countries: 起运国家列表（JSON数组字符串）
        destination: 目的港
        unit: 运价单位
    """

    route_code: str
    route_name: str
    source: str
    origin_region: str
    origin_countries: str
    destination: str
    unit: str
    id: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class ShippingPrice:
    """运价实体 —— 表示一条航线在某一天的运价指数。

    Attributes:
        route_id: 关联航线ID
        price_date: 运价日期
        index_value: 运价指数值
        prev_value: 前一期运价指数值
        change_pct: 变化百分比
    """

    route_id: int
    price_date: date
    index_value: float
    prev_value: float | None = None
    change_pct: float | None = None
    id: int | None = None
    created_at: datetime | None = None


@dataclass
class CrawlLog:
    """采集日志实体 —— 记录一次数据采集任务。

    Attributes:
        source: 采集来源
        status: 采集状态
        records_count: 采集记录数
        error_message: 错误信息
        crawled_at: 采集执行时间
    """

    source: str
    status: str
    records_count: int = 0
    error_message: str | None = None
    crawled_at: datetime | None = None
    id: int | None = None
    created_at: datetime | None = None
