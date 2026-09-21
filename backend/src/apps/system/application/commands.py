"""系统管理聚合 应用层 — CQRS 命令（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CreateSystemSettingCommand:
    """创建系统管理聚合实体命令。"""

    name: str


@dataclass
class DeactivateSystemSettingCommand:
    """停用实体命令。"""

    name: str
