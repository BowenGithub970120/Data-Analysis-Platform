"""代码生成器上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class GetSelectsQuery:
    """获取选项查询"""

    pass


@dataclass
class GetTableListQuery:
    """获取表列表查询"""

    keyword: str | None = None


@dataclass
class GetColumnListQuery:
    """获取字段列表查询"""

    table_name: str


@dataclass
class GetGenConfigQuery:
    """获取配置详情查询"""

    config_id: str


@dataclass
class ListGenHistoryQuery:
    """获取生成历史列表查询"""

    table_name: str | None = None
    page: int = 1
    page_size: int = 20
