"""数据血缘注册层（ADR-024）。

每个源记录其数据血缘：真实上游 → 采集器 → 落库表。供审计、调试、可追溯性使用。
血缘数据源自 SOURCE_CATALOG（SourceSpec.lineage 字段），本层仅做面向审计/UI 的暴露。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.infrastructure.source_catalog import (
    SOURCE_CATALOG,
    lineage_of,
)


def get_lineage(source_id: str) -> list[str]:
    """返回某源的血缘步骤列表。"""
    return lineage_of(source_id)


def full_lineage() -> dict[str, list[str]]:
    """全部源的血缘映射（source_id → [steps]）。"""
    return {sid: spec.lineage for sid, spec in SOURCE_CATALOG.items()}


__all__ = ["get_lineage", "full_lineage"]
