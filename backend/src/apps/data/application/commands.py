"""数据资产聚合 应用层 — CQRS 命令（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CreateDataAssetCommand:
    """创建数据资产聚合实体命令。"""

    name: str


@dataclass
class DeactivateDataAssetCommand:
    """停用实体命令。"""

    name: str
