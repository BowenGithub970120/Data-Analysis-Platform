"""宏观分析查询对象"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class GetSourceConfigQuery:
    pass


@dataclass
class GetAvailableColumnsQuery:
    pass


@dataclass
class GetRuntimeConfigQuery:
    pass
