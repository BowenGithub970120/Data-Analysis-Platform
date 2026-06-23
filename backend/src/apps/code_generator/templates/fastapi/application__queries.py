"""{{ module_name }} 上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class Get{{ class_name }}ByIdQuery:
    """根据ID获取{{ table_comment }}查询"""
    {{ class_name|lower }}_id: str


@dataclass
class List{{ class_name }}Query:
    """获取{{ table_comment }}列表查询"""
    keyword: str | None = None
    page: int = 1
    page_size: int = 20
