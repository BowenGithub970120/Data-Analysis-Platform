"""系统管理聚合 API 数据模型（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from pydantic import BaseModel


class SystemSettingView(BaseModel):
    """实体视图（骨架占位）。"""

    name: str
    status: str
