"""经营分析上下文 - API Schemas"""

from typing import Any

from pydantic import BaseModel

# ── 业务记录 Schemas ──────────────────────────────────────────────────────────


class BusinessRecordCreate(BaseModel):
    """创建业务记录请求"""

    user_id: str | None = None
    userId: str | None = None
    user_email: str | None = None
    userEmail: str | None = None
    user_name: str | None = None
    userName: str | None = None
    business_data: dict[str, Any] | None = None
    businessData: dict[str, Any] | None = None


class BusinessRecordUpdate(BaseModel):
    """更新业务记录请求"""

    business_data: dict[str, Any] | None = None
    businessData: dict[str, Any] | None = None


class BusinessRecordResponse(BaseModel):
    """业务记录响应"""

    id: int
    userId: str
    userEmail: str
    userName: str
    businessData: dict[str, Any]
    createTime: str
    updateTime: str


class BusinessRecordListResponse(BaseModel):
    """业务记录列表响应"""

    records: list[BusinessRecordResponse]
    total: int
    success: bool = True


# ── 草稿 Schemas ──────────────────────────────────────────────────────────────


class DraftSave(BaseModel):
    """保存草稿请求"""

    user_id: str | None = None
    userId: str | None = None
    user_email: str | None = None
    userEmail: str | None = None
    draft_data: dict[str, Any] | None = None
    draftData: dict[str, Any] | None = None
    form_data: dict[str, Any] | None = None
    formData: dict[str, Any] | None = None
    current_step: int = 0


class DraftResponse(BaseModel):
    """草稿响应"""

    userId: str
    email: str
    draftData: dict[str, Any]
    currentStep: int
    updateTime: str | None = None
