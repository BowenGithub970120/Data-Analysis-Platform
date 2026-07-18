"""应用层命令定义。

包含海运运价模块的 CQRS 命令（写操作）。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CrawlCommand:
    """触发数据采集命令。

    Attributes:
        source: 数据来源标识（如 CICFI, FBX）
        triggered_by: 触发者（manual / scheduler）
    """

    source: str
    triggered_by: str = "manual"
