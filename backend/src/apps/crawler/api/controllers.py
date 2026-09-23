"""爬虫领域 - FastAPI 控制器（聚合入口）

@deprecated (2026-05-25): Articles endpoints 已迁至 market_data/api/beef/articles.py
  原 /api/crawler/articles/* → /api/v1/beef/articles/*
  DDD 桥接端点 manual/stop 已迁至 market_data/api/beef/article_crawler.py (/api/v1/article-crawler/ddd/*)

⚠️ 2026-07-11 移除 6 个 include_router（tasks/sources/process/wechat/wechat_oa/cattle_global）：
  原因：父 router prefix=/api/v1/crawler + 子 router 自带 prefix=/api/v1/crawler
  导致 /api/v1/crawler/api/v1/crawler/* 共 57 条错误嵌套路径。
  修复：依赖 RouterRegistry 自动发现（子 router 通过 controllers.py 模块属性
  被扫描，单独以正确 prefix 注册）。cattle_global_router 同样被
  backend.src.apps.crawler.cattle_global.api.router 直接发现。
"""

from fastapi import APIRouter, Depends, HTTPException

from backend.src.shared.core.app_state import get_cache_manager as get_cache_manager_dep
from backend.src.shared.core.auth import get_current_user  # noqa: F401  # 向后兼容
from backend.src.shared.core.permissions import require_perm_async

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
from ..infrastructure.repositories import (
    SQLiteArticleRepository,
    SQLiteCrawlTaskRepository,
    SQLiteDataSourceRepository,
)
from .controllers_process import router as process_router  # noqa: F401  # 保留导入供向后兼容测试

# 向后兼容重导出（测试文件 test_src_apps_boost.py 直接导入这些函数名）
from .controllers_sources import (  # noqa: F401
    create_source,
    delete_source,
    disable_source,
    enable_source,
    list_sources,
    update_source,
)
from .controllers_sources import router as sources_router  # noqa: F401
from .controllers_tasks import (  # noqa: F401
    create_task,
    delete_task,
    get_tasks,
    update_task_status,
)
from .controllers_tasks import router as tasks_router  # noqa: F401
from .controllers_wechat_oa_prices import router as wechat_oa_router  # noqa: F401
from .controllers_wechat_prices import router as wechat_router  # noqa: F401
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
_task_repo = SQLiteCrawlTaskRepository()
_source_repo = SQLiteDataSourceRepository()

from backend.src.apps import ROUTER_PREFIX

# 父 router 仅承载 /articles/* 端点；6 个子 router（tasks/sources/process/wechat/
# wechat_oa/cattle_global）由 RouterRegistry 通过本模块属性自动发现并独立注册，
# 不再 include_router（避免双层 prefix 嵌套）。
router = APIRouter(prefix=f"{ROUTER_PREFIX}/crawler", tags=["爬虫管理"], dependencies=[Depends(get_current_user)])


# ==================== 文章路由 /api/crawler/articles/* ====================
# [WARN] @deprecated: 已迁至 market_data/api/beef/articles.py → /api/v1/beef/articles/*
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
@require_perm_async("article:article:add")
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
@require_perm_async("article:article:edit")
async def update_article(article_id: int, request: ArticleUpdateRequest, cache=Depends(get_cache_manager_dep)):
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
    # 缓存失效：清除文章列表和统计相关缓存
    cache.clear_namespace("get_articles")
    cache.clear_namespace("get_stats_endpoint")
    cache.delete("articles_stats")
    return result


@router.delete("/articles/{article_id}", response_model=ArticleDeleteResponse)
@require_perm_async("article:article:delete")
async def delete_article(article_id: int):
    """删除文章"""
    command = DeleteArticleCommand(article_id=article_id)
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


@router.post("/articles/batch-delete", response_model=ArticleBatchDeleteResponse)
@require_perm_async("crawler:api:batchDelete")
async def batch_delete_articles(request: ArticleBatchDeleteRequest):
    """批量删除文章"""
    command = BatchDeleteArticlesCommand(article_ids=request.ids)
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_batch_delete(command)
    return result
