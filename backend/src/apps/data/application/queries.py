"""数据资产聚合 应用层 — CQRS 查询（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class GetDataAssetQuery:
    """按名称查询实体。"""

    name: str


@dataclass
class ListDataAssetQueries:
    """列出全部实体。"""
