"""文章管理领域 - FastAPI 控制器

命名约定：
  - article_crud_router: 文章 CRUD + 搜索（/api/articles/*）
  - category_router: 分类管理（/api/articles/categories/*）
"""

# ── router 注册元信息（声明式配置，被 router_registry 消费）──
__router_meta__ = {
    "article_crud_router": {"domain": "Article"},
    "category_router": {"domain": "Article"},
}

from fastapi import APIRouter, Depends, HTTPException

from backend.core.auth import get_current_user
from backend.core.permissions import require_perm_async

from ..application.command_handlers import ArticleCommandHandler, CategoryCommandHandler
from ..application.commands import (
    ArchiveArticleCommand,
    CreateArticleCommand,
    CreateCategoryCommand,
    DeleteArticleCommand,
    DeleteCategoryCommand,
    DisableCategoryCommand,
    EnableCategoryCommand,
    PublishArticleCommand,
    UpdateArticleCommand,
    UpdateCategoryCommand,
)
from ..application.queries import (
    GetArticleByIdQuery,
    GetArticlesQuery,
    GetCategoriesQuery,
    GetCategoryByIdQuery,
    GetCategoryChildrenQuery,
    SearchArticlesQuery,
)
from ..application.query_handlers import ArticleQueryHandler, CategoryQueryHandler
from ..infrastructure.repositories import (
    SQLiteArticleCategoryRepository,
    SQLiteArticleRepository,
    SQLiteArticleVersionRepository,
)
from .schemas import (
    ArticleCreateRequest,
    ArticleListResponse,
    ArticleUpdateRequest,
    CategoryCreateRequest,
    CategoryListResponse,
    CategoryUpdateRequest,
)

# 创建仓储实例
_article_repo = SQLiteArticleRepository()
_version_repo = SQLiteArticleVersionRepository()
_category_repo = SQLiteArticleCategoryRepository()

# 创建处理器
_article_handler = ArticleCommandHandler(_article_repo, _version_repo)
_article_query_handler = ArticleQueryHandler(_article_repo)
_category_handler = CategoryCommandHandler(_category_repo)
_category_query_handler = CategoryQueryHandler(_category_repo)


# ── 响应格式包装器（向后兼容）──


def _wrap_response(result: dict) -> dict:
    """将 handler 返回的 {success, data/error} 格式统一包装为 {code, message, data, success}

    保持向后兼容：保留 success 字段，同时添加 code/message 标准字段。
    """
    if result.get("success") is True:
        return {
            "code": 200,
            "message": "success",
            "data": result.get("data"),
            "success": True,
        }
    elif result.get("success") is False:
        return {
            "code": result.get("code", 400),
            "message": result.get("error", "unknown error"),
            "data": result.get("data"),
            "success": False,
        }
    else:
        # 无 success 字段（如列表查询），保持原样但补充 code/message
        return {
            "code": 200,
            "message": "success",
            "data": result,
            "success": True,
        }


# ==================== 文章 CRUD 路由 ====================

from backend.src.apps import ROUTER_PREFIX

article_crud_router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/articles", tags=["文章"], dependencies=[Depends(get_current_user)]
)


@article_crud_router.get("", response_model=ArticleListResponse)
async def get_articles(
    keyword: str = "",
    category: str = "",
    status: str = "",
    page: int = 1,
    page_size: int = 10,
):
    """获取文章列表"""
    query = GetArticlesQuery(
        keyword=keyword,
        category=category,
        status=status,
        page=page,
        page_size=page_size,
    )
    return _wrap_response(_article_query_handler.handle_get_articles(query))


@article_crud_router.get("/{article_id}", response_model=dict)
async def get_article(article_id: str):
    """根据ID获取文章"""
    query = GetArticleByIdQuery(article_id=article_id)
    result = _article_query_handler.handle_get_by_id(query)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "文章不存在"))
    return _wrap_response(result)


@article_crud_router.post("")
@require_perm_async("article:article:add")
async def create_article(request: ArticleCreateRequest):
    """创建文章"""
    command = CreateArticleCommand(
        title=request.title,
        content=request.content,
        summary=request.summary,
        cover=request.cover,
        category=request.category,
        tags=request.tags,
        author=request.author,
        source=request.source,
    )
    result = _article_handler.handle_create(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@article_crud_router.put("/{article_id}")
@require_perm_async("article:article:edit")
async def update_article(article_id: str, request: ArticleUpdateRequest):
    """更新文章"""
    command = UpdateArticleCommand(
        article_id=article_id,
        title=request.title,
        content=request.content,
        summary=request.summary,
        cover=request.cover,
        category=request.category,
        tags=request.tags,
        author=request.author,
        source=request.source,
    )
    result = _article_handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@article_crud_router.post("/{article_id}/publish")
@require_perm_async("article:article:publish")
async def publish_article(article_id: str):
    """发布文章"""
    command = PublishArticleCommand(article_id=article_id)
    result = _article_handler.handle_publish(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@article_crud_router.post("/{article_id}/archive")
@require_perm_async("article:article:archive")
async def archive_article(article_id: str):
    """归档文章"""
    command = ArchiveArticleCommand(article_id=article_id)
    result = _article_handler.handle_archive(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@article_crud_router.delete("/{article_id}")
@require_perm_async("article:article:delete")
async def delete_article(article_id: str):
    """删除文章"""
    command = DeleteArticleCommand(article_id=article_id)
    result = _article_handler.handle_delete(command)
    return _wrap_response(result)


@article_crud_router.get("/search", response_model=ArticleListResponse)
async def search_articles(keyword: str, page: int = 1, page_size: int = 10):
    """搜索文章"""
    query = SearchArticlesQuery(
        keyword=keyword,
        page=page,
        page_size=page_size,
    )
    return _wrap_response(_article_query_handler.handle_search(query))


# ==================== 分类路由 ====================

category_router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/articles/categories", tags=["分类"], dependencies=[Depends(get_current_user)]
)


@category_router.get("", response_model=CategoryListResponse)
async def get_categories(enabled_only: bool = False):
    """获取分类列表"""
    query = GetCategoriesQuery(enabled_only=enabled_only)
    return _wrap_response(_category_query_handler.handle_get_categories(query))


@category_router.get("/{category_id}", response_model=dict)
async def get_category(category_id: int):
    """根据ID获取分类"""
    query = GetCategoryByIdQuery(category_id=category_id)
    result = _category_query_handler.handle_get_by_id(query)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "分类不存在"))
    return _wrap_response(result)


@category_router.get("/{parent_id}/children", response_model=CategoryListResponse)
async def get_category_children(parent_id: int):
    """获取子分类"""
    query = GetCategoryChildrenQuery(parent_id=parent_id)
    return _wrap_response(_category_query_handler.handle_get_children(query))


@category_router.post("")
@require_perm_async("article:category:add")
async def create_category(request: CategoryCreateRequest):
    """创建分类"""
    command = CreateCategoryCommand(
        name=request.name,
        description=request.description,
        parent_id=request.parentId,
        sort_order=request.sortOrder,
    )
    result = _category_handler.handle_create(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@category_router.put("/{category_id}")
@require_perm_async("article:category:edit")
async def update_category(category_id: int, request: CategoryUpdateRequest):
    """更新分类"""
    command = UpdateCategoryCommand(
        category_id=category_id,
        name=request.name,
        description=request.description,
        parent_id=request.parentId,
        sort_order=request.sortOrder,
        enabled=request.enabled,
    )
    result = _category_handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@category_router.delete("/{category_id}")
@require_perm_async("article:category:delete")
async def delete_category(category_id: int):
    """删除分类"""
    command = DeleteCategoryCommand(category_id=category_id)
    result = _category_handler.handle_delete(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@category_router.post("/{category_id}/enable")
@require_perm_async("article:category:enable")
async def enable_category(category_id: int):
    """启用分类"""
    command = EnableCategoryCommand(category_id=category_id)
    result = _category_handler.handle_enable(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)


@category_router.post("/{category_id}/disable")
@require_perm_async("article:category:disable")
async def disable_category(category_id: int):
    """禁用分类"""
    command = DisableCategoryCommand(category_id=category_id)
    result = _category_handler.handle_disable(command)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return _wrap_response(result)
