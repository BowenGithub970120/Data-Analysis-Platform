"""应用层 —— CQRS 命令定义。

命令是不可变的值对象，描述一个意图（做什么），由 CommandHandler 执行。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FetchSourceCommand:
    """采集单个数据源命令。

    Attributes:
        source_name: 数据源名称（如 'argentina', 'brazil'）
        full_refresh: 是否全量刷新（忽略 checkpoint）
    """

    source_name: str
    full_refresh: bool = False


@dataclass(frozen=True)
class FetchAllCommand:
    """采集所有（或指定）数据源命令。

    Attributes:
        source_names: 要采集的数据源名称列表，空列表表示全部
        full_refresh: 是否全量刷新（忽略 checkpoint）
    """

    source_names: list[str] = field(default_factory=list)
    full_refresh: bool = False


@dataclass(frozen=True)
class StopSourceCommand:
    """停止正在运行的采集命令。

    Attributes:
        source_name: 数据源名称
    """

    source_name: str
