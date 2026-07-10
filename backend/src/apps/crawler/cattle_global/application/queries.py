"""应用层 —— CQRS 查询定义。

查询是不可变的值对象，描述一个读取意图（查什么），由 QueryHandler 执行。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GetSourceStatusQuery:
    """查询单个数据源状态。

    Attributes:
        source_name: 数据源名称
    """

    source_name: str


@dataclass(frozen=True)
class GetAllStatusQuery:
    """查询所有数据源状态。"""

    pass


@dataclass(frozen=True)
class QueryDataQuery:
    """查询已采集的数据。

    Attributes:
        source_name: 数据源名称
        table_name: 表名
        filters: 列过滤条件
        page: 页码（从 1 开始）
        page_size: 每页条数
        date_range: 日期范围过滤 {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}
    """

    source_name: str
    table_name: str
    filters: dict[str, Any] | None = None
    page: int = 1
    page_size: int = 50
    date_range: dict[str, str] | None = None


@dataclass(frozen=True)
class GetTableSchemaQuery:
    """查询表结构。

    Attributes:
        source_name: 数据源名称
        table_name: 表名
    """

    source_name: str
    table_name: str


@dataclass(frozen=True)
class ListTablesQuery:
    """列出所有表。

    Attributes:
        source_name: 可选数据源名称过滤
    """

    source_name: str | None = None


@dataclass(frozen=True)
class GetStatsQuery:
    """获取数据统计概览。

    Attributes:
        source_name: 可选数据源名称过滤
    """

    source_name: str | None = None
