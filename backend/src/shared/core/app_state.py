"""
FastAPI App State 统一管理

将原本散落在模块中的全局变量统一存入 app.state，
通过 FastAPI 依赖注入获取，避免模块级 global 变量。

用法：
    from fastapi import Request, Depends
    from backend.src.shared.core.app_state import get_cache_manager

    @router.get("/example")
    def example(cache=Depends(get_cache_manager)):
        cache.get("key")
"""

from typing import TYPE_CHECKING

from fastapi import Request

if TYPE_CHECKING:
    from backend.src.shared.core.cache import CacheManager


def get_cache_manager(request: Request) -> "CacheManager":
    """
    从 app.state 获取 CacheManager 实例。

    lifespan 会在应用启动时将 CacheManager 实例存入 app.state.cache_manager。
    路由中使用 Depends(get_cache_manager) 即可安全访问。
    """
    cm: CacheManager | None = getattr(request.app.state, "cache_manager", None)
    if cm is None:
        # 启动阶段可能未初始化，返回禁用缓存的空实现
        class _DisabledCache:
            enabled = False

            def get(self, *args, **kwargs):
                return None

            def set(self, *args, **kwargs):
                return False

            def clear_all(self):
                pass

            def get_stats(self):
                return {"enabled": False}

        return _DisabledCache()  # type: ignore[return-value]
    return cm
