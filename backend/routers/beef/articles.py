"""
文章相关路由（牛肉爬虫文章管理）
重构：所有 SQLite 操作委托给 BeefService
"""

import logging

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from backend.core.app_state import get_cache_manager
from backend.core.auth import get_current_user
from backend.services.beef_service import beef_service

logger = logging.getLogger(__name__)

# ── Pydantic Schemas ────────────────────────────────────────────────────────────


class BatchDeleteRequest(BaseModel):
    """批量删除文章请求"""

    ids: list[int]


class ArticleResponse(BaseModel):
    """通用文章响应"""

    code: int
    data: dict | None = None
    msg: str | None = None


# ── FastAPI 路由 ───────────────────────────────────────────────────
router = APIRouter(prefix="/api/v1/beef/articles", tags=["beef-articles"], dependencies=[Depends(get_current_user)])


@router.get("/")
def get_articles(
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
    return {"code": 0, "data": result}


@router.get("/sources")
def get_sources():
    return {"code": 0, "data": beef_service.get_all_sources()}


@router.get("/filter-options")
def get_filter_options():
    return {"code": 0, "data": beef_service.get_filter_options()}


@router.get("/stats")
def get_stats_endpoint(cache=Depends(get_cache_manager)):
    return {"code": 0, "data": beef_service.get_articles_stats(cache_manager=cache)}


@router.post("/batch-delete")
async def batch_delete_articles_endpoint(body: BatchDeleteRequest, cache=Depends(get_cache_manager)):
    """批量删除文章"""
    if not body.ids:
        return {"code": -1, "msg": "ids 参数无效，需为非空数组"}
    count = beef_service.batch_delete_articles(body.ids, cache_manager=cache)
    return {"code": 0, "data": {"deleted": count}}


# ── 分类管理 ─────────────────────────────────────────────────────


@router.get("/categories")
def get_categories():
    """获取文章分类列表"""
    return {"code": 0, "data": beef_service.get_categories()}


@router.delete("/{article_id}")
def delete_article_endpoint(article_id: int, cache=Depends(get_cache_manager)):
    deleted = beef_service.delete_article(article_id, cache_manager=cache)
    if deleted:
        return {"code": 0, "data": {"deleted": True}}
    return {"code": -1, "msg": "文章不存在"}


# ── 标签管理（基于现有数据动态生成）────────────────────────


@router.get("/tags")
def get_tags():
    """获取文章标签列表（从 source 字段动态生成）"""
    return {"code": 0, "data": beef_service.get_tags()}


# ── 回收站管理 ─────────────────────────────────────────────────


@router.get("/trash")
def get_trash_articles():
    """获取回收站文章（这里返回空列表，因为 beef 文章不区分删除状态）"""
    return {"code": 0, "data": []}


@router.delete("/trash")
def clear_trash():
    """清空回收站（beef 文章不支持，此接口仅为兼容前端）"""
    return {"code": 0, "data": {"deleted": 0}}


@router.post("/trash/{article_id}/restore")
def restore_article(article_id: int):
    """恢复已删除文章（beef 文章不支持软删除，此接口仅为兼容前端）"""
    return {"code": 0, "data": {"restored": True}}


@router.delete("/trash/{article_id}")
def permanent_delete_article(article_id: int, cache=Depends(get_cache_manager)):
    """永久删除文章（与 delete_article_endpoint 相同）"""
    deleted = beef_service.delete_article(article_id, cache_manager=cache)
    if deleted:
        return {"code": 0, "data": {"deleted": True}}
    return {"code": -1, "msg": "文章不存在"}
