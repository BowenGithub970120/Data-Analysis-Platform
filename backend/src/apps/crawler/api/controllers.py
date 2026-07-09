"""爬虫领域 - FastAPI 控制器（聚合入口）

将 tasks / sources / process / wechat-prices / wechat-oa-prices / cattle-global
拆分为独立子模块，通过 include_router 聚合到主路由器。

@deprecated (2026-05-25): Articles endpoints 已迁至 routers/beef/articles.py
  原 /api/crawler/articles/* → /api/v1/beef/articles/*
  DDD 桥接端点 manual/stop 已迁至 routers/beef/article_crawler.py (/api/v1/article-crawler/ddd/*)
"""

from fastapi import APIRouter, HTTPException

from backend.core.auth import get_current_user  # noqa: F401  # 向后兼容
from backend.core.permissions import require_perm, require_perm_async
from backend.src.apps.crawler.cattle_global.api.router import router as cattle_global_router

from ..application.command_handlers import ArticleCommandHandler
from ..application.commands import (
    BatchDeleteArticlesCommand,
    CreateArticleCommand,
    DeleteArticleCommand,
    UpdateArticleCommand,
)
from ..application.queries import (
    GetArticleByIdQuery,
    GetArticlesQuery,
    GetFilterOptionsQuery,
    GetSourcesQuery,
    GetStatsQuery,
)
from ..application.query_handlers import ArticleQueryHandler
from ..infrastructure.repositories import SQLiteArticleRepository
from .controllers_process import router as process_router

# 向后兼容重导出（测试文件 test_src_apps_boost.py 直接导入这些函数名）
from .controllers_sources import (  # noqa: F401
    create_source,
    delete_source,
    disable_source,
    enable_source,
    list_sources,
    update_source,
)
from .controllers_sources import router as sources_router
from .controllers_tasks import (  # noqa: F401
    create_task,
    delete_task,
    get_tasks,
    update_task_status,
)
from .controllers_tasks import router as tasks_router
from .controllers_wechat_oa_prices import router as wechat_oa_router
from .controllers_wechat_prices import router as wechat_router
from .schemas import (
    ArticleBatchDeleteRequest,
    ArticleBatchDeleteResponse,
    ArticleCreateRequest,
    ArticleDeleteResponse,
    ArticleListResponse,
    ArticleUpdateRequest,
    FilterOptionsResponse,
    SourcesResponse,
    StatsResponse,
)

_article_repo = SQLiteArticleRepository()

router = APIRouter(prefix="/api/v1/crawler", tags=["爬虫管理"])

# 聚合子路由
router.include_router(tasks_router)
router.include_router(sources_router)
router.include_router(process_router)
router.include_router(wechat_router)
router.include_router(wechat_oa_router)
router.include_router(cattle_global_router)


# ==================== 文章路由 /api/crawler/articles/* ====================
# [WARN] @deprecated: 已迁至 routers/beef/articles.py → /api/v1/beef/articles/*
# 保留此路由仅向后兼容，新代码请使用 /api/v1/beef/articles/*


@router.get("/articles", response_model=ArticleListResponse)
async def get_articles(
    keyword: str = "",
    source: str = "",
    category: str = "",
    product_type: str = "",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "publish_time",
    order: str = "desc",
    date_from: str = "",
    date_to: str = "",
):
    """获取文章列表"""
    query = GetArticlesQuery(
        keyword=keyword,
        source=source,
        category=category,
        product_type=product_type,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order,
        date_from=date_from,
        date_to=date_to,
    )
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_articles(query)
    return result


@router.get("/articles/sources", response_model=SourcesResponse)
async def get_sources():
    """获取所有来源"""
    query = GetSourcesQuery()
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_sources(query)
    return result


@router.get("/articles/filter-options", response_model=FilterOptionsResponse)
async def get_filter_options():
    """获取筛选选项"""
    query = GetFilterOptionsQuery()
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_filter_options(query)
    return result


@router.get("/articles/stats", response_model=StatsResponse)
async def get_article_stats():
    """获取统计信息"""
    query = GetStatsQuery()
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_stats(query)
    return result


@router.get("/articles/{article_id}", response_model=dict)
async def get_article_by_id(article_id: int):
    """根据ID获取文章"""
    query = GetArticleByIdQuery(article_id=article_id)
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_by_id(query)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "文章不存在"))
    return result


@router.post("/articles", status_code=201)
@require_perm_async('article:article:add')
async def create_article(request: ArticleCreateRequest):
    """创建文章"""
    command = CreateArticleCommand(
        title=request.title,
        content=request.content,
        source=request.source,
        url=request.url,
        publish_time=request.publishTime,
        category=request.category,
        product_type=request.productType,
        metadata=request.metadata,
    )
    handler = ArticleCommandHandler(_article_repo)
    return handler.handle_create(command)


@router.put("/articles/{article_id}")
@require_perm_async('article:article:edit')
async def update_article(article_id: int, request: ArticleUpdateRequest):
    """更新文章"""
    command = UpdateArticleCommand(
        article_id=article_id,
        title=request.title,
        content=request.content,
        source=request.source,
        url=request.url,
        publish_time=request.publishTime,
        category=request.category,
        product_type=request.productType,
        metadata=request.metadata,
    )
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "文章不存在"))
    return result


@router.delete("/articles/{article_id}", response_model=ArticleDeleteResponse)
@require_perm_async('article:article:delete')
async def delete_article(article_id: int):
    """删除文章"""
    command = DeleteArticleCommand(article_id=article_id)
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


@router.post("/articles/batch-delete", response_model=ArticleBatchDeleteResponse)
@require_perm_async('crawler:api:batchDelete')
async def batch_delete_articles(request: ArticleBatchDeleteRequest):
    """批量删除文章"""
    command = BatchDeleteArticlesCommand(article_ids=request.ids)
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_batch_delete(command)
    return result
