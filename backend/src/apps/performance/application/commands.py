"""绩效分析聚合 应用层 — CQRS 命令（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CreatePerformanceSnapshotCommand:
    """创建绩效分析聚合实体命令。"""

    name: str


@dataclass
class DeactivatePerformanceSnapshotCommand:
    """停用实体命令。"""

    name: str
