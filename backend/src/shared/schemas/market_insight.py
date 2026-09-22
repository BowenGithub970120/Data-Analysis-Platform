"""
Market Insight Pydantic Models
==============================
Request/Response schemas for Market Insight API.

层级：Model 层（Pydantic schemas）
"""

from __future__ import annotations

from pydantic import BaseModel


class SaveForecastVersionPayload(BaseModel):
    """保存预测版本请求"""

    version: dict


class SaveRuntimeConfigPayload(BaseModel):
    """保存运行时配置请求"""

    runtime_config: dict
