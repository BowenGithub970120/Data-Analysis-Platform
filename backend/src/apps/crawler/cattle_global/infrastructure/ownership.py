"""源→表所有权解析层（ADR-023）。

审计发现「共享库掩盖逐源真相」（如 usa.db 60 表 / 10 源、climate.db 43 表 / 10 源）。
本层基于 SOURCE_CATALOG.owned_tables 提供正向/反向所有权查询，使任一表可追溯到
其真实拥有源，任一源的写权限于其 owned_tables。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.infrastructure.source_catalog import (
    SOURCE_CATALOG,
    source_owning_table,
    tables_owned_by,
)


def resolve_table_owner(table_name: str) -> str | None:
    """返回拥有该表的源 id（无则 None）。"""
    return source_owning_table(table_name)


def list_source_tables(source_id: str) -> list[str]:
    """返回该源拥有的全部表。"""
    return tables_owned_by(source_id)


def ownership_matrix() -> dict[str, list[str]]:
    """源 → [表] 所有权矩阵（便于审计/UI 展示）。"""
    return {sid: spec.owned_tables for sid, spec in SOURCE_CATALOG.items() if spec.owned_tables}


__all__ = ["resolve_table_owner", "list_source_tables", "ownership_matrix"]
