"""海运运价 API —— FastAPI 请求/响应 Schema。

引用 backend/models/shipping.py 中的 Pydantic DTO 定义，
在此处定义 API 层的统一响应包装。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 统一 API 响应格式
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ApiResponse(BaseModel):
    """统一 API 响应格式。

    所有海运运价端点必须使用此格式包裹返回值。

    Fields:
        success: 请求是否成功
        data: 响应数据
        error: 错误信息（仅 success=False 时有值）
    """

    success: bool = True
    data: Any | None = None
    error: str | None = None
