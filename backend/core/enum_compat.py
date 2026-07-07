"""
Python 3.10 兼容层：提供 StrEnum 回退实现。

Python 3.11+ 的 enum.StrEnum 在 3.10 中不可用，
此模块提供等价实现，避免 ImportError。
"""

from enum import Enum


class StrEnum(str, Enum):
    """str + Enum 混合类，等价于 Python 3.11+ 的 enum.StrEnum。

    在 3.11+ 环境中，可直接 from enum import StrEnum 替代。
    """

    def __str__(self) -> str:
        return str(self.value)

    @classmethod
    def _missing_(cls, value):
        if isinstance(value, str):
            for member in cls:
                if member.value == value:
                    return member
        return None
