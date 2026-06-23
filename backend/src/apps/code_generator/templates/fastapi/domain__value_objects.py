"""{{ module_name }} 上下文 - 值对象"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class {{ class_name }}Status:
    """
    状态值对象

    Attributes:
        value: 状态值
        label: 显示名称
    """
    value: str
    label: str = ""

    ACTIVE = "active"
    INACTIVE = "inactive"

    _LABELS: dict[str, str] = {
        "active": "启用",
        "inactive": "停用",
    }

    def __post_init__(self) -> None:
        valid = {"active", "inactive"}
        if self.value not in valid:
            raise ValueError(f"Invalid status: {self.value}. Must be one of {valid}")

    @classmethod
    def active(cls) -> "{{ class_name }}Status":
        return cls(value="active", label="启用")

    @classmethod
    def inactive(cls) -> "{{ class_name }}Status":
        return cls(value="inactive", label="停用")

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "label": self.label or self._LABELS.get(self.value, self.value),
        }
