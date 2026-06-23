"""文章管理领域 - Pydantic schemas"""

from typing import Any

from pydantic import BaseModel, Field

# ==================== 文章 schemas ====================


class ArticleResponse(BaseModel):
    """文章响应"""

    id: str = ""
    title: str = ""
    content: str = ""
    summary: str | None = ""
    cover: str | None = ""
    category: str = ""
    tags: list[str] = Field(default_factory=list)
    status: str = "draft"
    author: str | None = ""
    source: str = "原创"
    createdAt: str = ""
    updatedAt: str = ""
    publishTime: str | None = None


class ArticleCreateRequest(BaseModel):
    """创建文章请求"""

    title: str
    content: str
    summary: str = ""
    cover: str = ""
    category: str = ""
    tags: list[str] | None = None
    author: str = ""
    source: str = "原创"


class ArticleUpdateRequest(BaseModel):
    """更新文章请求"""

    title: str | None = None
    content: str | None = None
    summary: str | None = None
    cover: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    author: str | None = None
    source: str | None = None


class ArticleListResponse(BaseModel):
    """文章列表响应"""

    data: list[ArticleResponse]
    total: int = 0
    page: int = 1
    pageSize: int = 10


# ==================== 分类 schemas ====================


class CategoryResponse(BaseModel):
    """分类响应"""

    id: int | None = None
    name: str = ""
    description: str = ""
    parentId: int | None = None
    sortOrder: int = 0
    enabled: bool = True


class CategoryCreateRequest(BaseModel):
    """创建分类请求"""

    name: str
    description: str = ""
    parentId: int | None = None
    sortOrder: int = 0


class CategoryUpdateRequest(BaseModel):
    """更新分类请求"""

    name: str | None = None
    description: str | None = None
    parentId: int | None = None
    sortOrder: int | None = None
    enabled: bool | None = None


class CategoryListResponse(BaseModel):
    """分类列表响应"""

    success: bool = True
    data: list[CategoryResponse]


# ==================== 版本 schemas ====================


class VersionResponse(BaseModel):
    """版本响应"""

    id: int | None = None
    articleId: str = ""
    versionNumber: int = 1
    content: str = ""
    changedBy: str = ""
    changeDescription: str = ""
    createdAt: str = ""


class VersionListResponse(BaseModel):
    """版本列表响应"""

    success: bool = True
    data: list[VersionResponse]


# ==================== 通用 schemas ====================


class SuccessResponse(BaseModel):
    """成功响应"""

    success: bool = True
    data: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    """错误响应"""

    success: bool = False
    error: str = ""
