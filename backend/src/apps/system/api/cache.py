"""
缓存管理路由
包含：健康检查、缓存统计、缓存清空、批量操作、命名空间管理

使用 FastAPI app.state 存储 CacheManager 实例，
通过 Depends(get_cache_manager) 依赖注入获取，无需模块级全局变量。
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.src.shared.core.app_state import get_cache_manager
from backend.src.shared.core.auth import get_current_super_user
from backend.src.shared.core.cache import CACHE_TTL_PROFILES, CacheManager
from backend.src.shared.core.metrics import CACHE_HITS, CACHE_MISSES

# 公开路由（无需认证）
public_router = APIRouter(prefix="/health", tags=["cache-public"])
# 受保护路由（需要超级用户权限）
protected_router = APIRouter(tags=["cache"], dependencies=[Depends(get_current_super_user)])
# 向后兼容：router 指向 protected_router
router = protected_router


class BatchGetRequest(BaseModel):
    keys: list[str]


class BatchSetRequest(BaseModel):
    mapping: dict[str, object]
    ttl: int | None = None


@public_router.get("")
def health(cache: CacheManager = Depends(get_cache_manager)):
    return {
        "status": "ok",
        "cache_enabled": cache.enabled,
    }


@protected_router.get("/stats")
def cache_stats(cache: CacheManager = Depends(get_cache_manager)):
    if cache.enabled:
        try:
            pass
        except Exception:
            pass
        return {"status": "success", "data": cache.get_stats()}
    return {"status": "error", "message": "CacheManager not initialized"}


@protected_router.get("/ttl-profiles")
def cache_ttl_profiles():
    """获取预定义 TTL 分级配置"""
    return {"status": "success", "data": CACHE_TTL_PROFILES}


@protected_router.delete("/clear")
def clear_cache(cache: CacheManager = Depends(get_cache_manager)):
    """清空全部缓存"""
    if cache.enabled:
        cache.clear_all()
        return {"status": "success", "message": "Cache cleared"}
    return {"status": "error", "message": "CacheManager not initialized"}


@protected_router.delete("/clear-namespace")
def clear_cache_namespace(
    namespace: str = Query(..., description="命名空间前缀"),
    cache: CacheManager = Depends(get_cache_manager),
):
    """清空指定命名空间的缓存"""
    if not cache.enabled:
        return {"status": "error", "message": "CacheManager not initialized"}
    count = cache.clear_namespace(namespace)
    return {"status": "success", "message": f"Cleared {count} keys in namespace '{namespace}'", "count": count}


@protected_router.post("/batch-get")
def batch_get(req: BatchGetRequest, cache: CacheManager = Depends(get_cache_manager)):
    """批量读取缓存"""
    if not cache.enabled:
        raise HTTPException(status_code=503, detail="缓存服务不可用")
    return {"status": "success", "data": cache.get_many(req.keys)}


@protected_router.post("/batch-set")
def batch_set(req: BatchSetRequest, cache: CacheManager = Depends(get_cache_manager)):
    """批量写入缓存"""
    if not cache.enabled:
        raise HTTPException(status_code=503, detail="缓存服务不可用")
    cache.set_many(req.mapping, ttl=req.ttl)
    return {"status": "success", "message": f"Set {len(req.mapping)} keys"}


# ── Key 级别管理 ──────────────────────────────────────────────────────────────


class KeySetRequest(BaseModel):
    value: object
    ttl: int | None = None


@protected_router.get("/keys")
def list_keys(
    namespace: str = Query("", description="命名空间过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=500, description="每页数量"),
    cache: CacheManager = Depends(get_cache_manager),
):
    """列出所有缓存 key（分页，可过滤命名空间）"""
    if not cache.enabled:
        return {"status": "error", "message": "CacheManager not initialized"}
    all_keys = cache.keys()
    if namespace:
        all_keys = [k for k in all_keys if k.startswith(namespace)]

    total = len(all_keys)
    start = (page - 1) * page_size
    end = start + page_size
    paged_keys = all_keys[start:end]

    items = []
    for k in paged_keys:
        val = cache.get(k)
        try:
            if val is not None:
                CACHE_HITS.labels(cache_type="memory").inc()
            else:
                CACHE_MISSES.labels(cache_type="memory").inc()
        except Exception:
            pass
        size = len(str(val)) if val is not None else 0
        items.append(
            {
                "key": k,
                "type": type(val).__name__ if val is not None else "None",
                "value": val,
                "size": size,
            }
        )

    return {"status": "success", "data": {"items": items, "total": total, "page": page, "page_size": page_size}}


@protected_router.get("/keys/{key:path}")
def get_key(
    key: str,
    cache: CacheManager = Depends(get_cache_manager),
):
    """获取单个 key 的值"""
    if not cache.enabled:
        raise HTTPException(status_code=503, detail="缓存服务不可用")
    val = cache.get(key)
    if val is None:
        raise HTTPException(status_code=404, detail=f"Key '{key}' 不存在")
    return {"status": "success", "data": {"key": key, "type": type(val).__name__, "value": val}}


@protected_router.put("/keys/{key:path}")
def set_key(
    key: str,
    req: KeySetRequest,
    cache: CacheManager = Depends(get_cache_manager),
):
    """设置单个 key 的值"""
    if not cache.enabled:
        raise HTTPException(status_code=503, detail="缓存服务不可用")
    cache.set(key, req.value, ttl=req.ttl)
    return {"status": "success", "message": f"Key '{key}' 已设置"}


@protected_router.delete("/keys/{key:path}")
def delete_key(
    key: str,
    cache: CacheManager = Depends(get_cache_manager),
):
    """删除单个 key"""
    if not cache.enabled:
        raise HTTPException(status_code=503, detail="缓存服务不可用")
    cache.delete(key)
    return {"status": "success", "message": f"Key '{key}' 已删除"}


@protected_router.delete("/namespace/{namespace:path}")
def delete_namespace(
    namespace: str,
    cache: CacheManager = Depends(get_cache_manager),
):
    """删除整个命名空间下的所有 key"""
    if not cache.enabled:
        raise HTTPException(status_code=503, detail="缓存服务不可用")
    count = cache.clear_namespace(namespace)
    return {"status": "success", "message": f"命名空间 '{namespace}' 已清除 {count} 个 key", "count": count}
