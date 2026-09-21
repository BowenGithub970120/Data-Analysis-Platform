"""数据资产聚合 应用层 — 查询处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import DataAsset
from ..domain.repositories import DataAssetRepository
from .queries import GetDataAssetQuery, ListDataAssetQueries


class DataQueryHandler:
    """查询处理器。"""

    def __init__(self, repository: DataAssetRepository) -> None:
        self._repo = repository

    def handle_get(self, query: GetDataAssetQuery) -> DataAsset | None:
        """处理按名查询。"""
        return self._repo.get(query.name)

    def handle_list(self, query: ListDataAssetQueries) -> list[DataAsset]:
        """处理列表查询（骨架返回空列表）。"""
        return []
