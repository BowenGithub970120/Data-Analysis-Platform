"""Gateway API 数据模型（过渡骨架，跑通后可清理）。

Router 层响应模型在 gateway_router.py 内定义；此处提供标准四层 api/schemas.py
门禁占位，不承载实际业务 schema。
"""

from __future__ import annotations

from pydantic import BaseModel


class GatewayConnectionView(BaseModel):
    """网关连接视图（骨架占位）。"""

    host: str
    port: int
    status: str
