"""
文章相关路由（牛肉爬虫文章管理）
重构：所有 SQLite 操作委托给 BeefService
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import logging

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from backend.src.apps.market_data.infrastructure.beef_service import beef_service
from backend.src.shared.common.computation_cache import get_cache_manager
from backend.src.shared.core.app_state import get_cache_manager as get_cache_manager_dep
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, not_found, success

logger = logging.getLogger(__name__)

# ── 缓存装饰器（模块级，CacheManager 可能未注入）─────────────────────────
_cache = get_cache_manager()


class _NoopCache:
    """空缓存：当 CacheManager 未注入时的降级实现"""

    enabled = False

    def async_cached(self, ttl=300):
        """直通装饰器，不缓存"""

        def decorator(func):
            return func

        return decorator

    def get(self, *args, **kwargs):
        return None

    def set(self, *args, **kwargs):
        return False


cache_manager = _cache if _cache is not None else _NoopCache()

# ── Pydantic Schemas ────────────────────────────────────────────────────────────


class BatchDeleteRequest(BaseModel):
    """批量删除文章请求"""

    ids: list[int]


class UpdateArticleRequest(BaseModel):
    """更新文章请求"""

    title: str | None = None
    content: str | None = None
    source: str | None = None
    url: str | None = None
    publish_time: str | None = None
    category: str | None = None
    product_type: str | None = None
    metadata: dict | None = None


# ── FastAPI 路由 ───────────────────────────────────────────────────
router = APIRouter(prefix="/api/v1/beef/articles", tags=["beef-articles"], dependencies=[Depends(get_current_user)])


@router.get("/")
@cache_manager.async_cached(ttl=300)
async def get_articles(
    keyword: str = Query(""),
    source: str = Query(""),
    category: str = Query(""),
    product_type: str = Query(""),
    page: int = Query(1),
    page_size: int = Query(20),
    sort_by: str = Query("publish_time"),
    order: str = Query("desc"),
    date_from: str = Query(""),
    date_to: str = Query(""),
):
    result = beef_service.query_articles(
        keyword.strip(),
        source.strip(),
        category.strip(),
        product_type.strip(),
        page,
        page_size,
        sort_by,
        order,
        date_from.strip(),
        date_to.strip(),
    )
    return success(data=result)


@router.get("/sources")
@cache_manager.async_cached(ttl=300)
async def get_sources():
    return success(data=beef_service.get_all_sources())


@router.get("/filter-options")
@cache_manager.async_cached(ttl=300)
async def get_filter_options():
    return success(data=beef_service.get_filter_options())


@router.get("/stats")
@cache_manager.async_cached(ttl=300)
async def get_stats_endpoint(cache=Depends(get_cache_manager_dep)):
    return success(data=beef_service.get_articles_stats(cache_manager=cache))


@router.post("/batch-delete")
async def batch_delete_articles_endpoint(body: BatchDeleteRequest, cache=Depends(get_cache_manager_dep)):
    """批量删除文章"""
    if not body.ids:
        return bad_request(message="ids 参数无效，需为非空数组")
    count = beef_service.batch_delete_articles(body.ids, cache_manager=cache)
    # 缓存失效：清除文章列表和统计相关缓存命名空间
    cache.clear_namespace("get_articles")
    cache.clear_namespace("get_stats_endpoint")
    return success(data={"deleted": count})


# ── 分类管理 ─────────────────────────────────────────────────────


@router.get("/categories")
@cache_manager.async_cached(ttl=300)
async def get_categories():
    """获取文章分类列表"""
    return success(data=beef_service.get_categories())


@router.put("/{article_id}")
async def update_article_endpoint(article_id: int, body: UpdateArticleRequest, cache=Depends(get_cache_manager_dep)):
    """更新文章"""
    updated = beef_service.update_article(article_id, body.model_dump(exclude_none=True))
    if not updated:
        return not_found(message="文章不存在")
    # 缓存失效：清除文章列表和统计相关缓存命名空间
    cache.clear_namespace("get_articles")
    cache.clear_namespace("get_stats_endpoint")
    cache.delete("articles_stats")  # 也清服务层缓存
    return success(data={"updated": True})


@router.delete("/{article_id}")
async def delete_article_endpoint(article_id: int, cache=Depends(get_cache_manager_dep)):
    deleted = beef_service.delete_article(article_id, cache_manager=cache)
    if deleted:
        # 缓存失效：清除文章列表和统计相关缓存命名空间
        cache.clear_namespace("get_articles")
        cache.clear_namespace("get_stats_endpoint")
        return success(data={"deleted": True})
    return not_found(message="文章不存在")


# ── 标签管理（基于现有数据动态生成）────────────────────────


@router.get("/tags")
@cache_manager.async_cached(ttl=300)
async def get_tags():
    """获取文章标签列表（从 source 字段动态生成）"""
    return success(data=beef_service.get_tags())


# ── 回收站管理 ─────────────────────────────────────────────────


@router.get("/trash")
def get_trash_articles():
    """获取回收站文章（这里返回空列表，因为 beef 文章不区分删除状态）"""
    return success(data=[])


@router.delete("/trash")
def clear_trash():
    """清空回收站（beef 文章不支持，此接口仅为兼容前端）"""
    return success(data={"deleted": 0})


@router.post("/trash/{article_id}/restore")
def restore_article(article_id: int):
    """恢复已删除文章（beef 文章不支持软删除，此接口仅为兼容前端）"""
    return success(data={"restored": True})


@router.delete("/trash/{article_id}")
async def permanent_delete_article(article_id: int, cache=Depends(get_cache_manager_dep)):
    """永久删除文章（与 delete_article_endpoint 相同）"""
    deleted = beef_service.delete_article(article_id, cache_manager=cache)
    if deleted:
        # 缓存失效：清除文章列表和统计相关缓存命名空间
        cache.clear_namespace("get_articles")
        cache.clear_namespace("get_stats_endpoint")
        return success(data={"deleted": True})
    return not_found(message="文章不存在")
