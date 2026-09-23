"""
Tests for backend/core/app_state.py
依赖注入函数

注：get_alert_scheduler 已于 2026-05-21 随 AlertScheduler 迁移一同删除。
    量化告警调度现由 APScheduler 统一管理。
"""

from backend.src.shared.core.app_state import get_cache_manager


class TestGetCacheManager:
    """get_cache_manager 行为测试"""

    def test_returns_disabled_when_not_set(self, mock_request):
        """app.state 未初始化时返回禁用缓存"""
        cache = get_cache_manager(mock_request)
        assert cache.enabled is False

    def test_returns_initialized_cache(self, mock_request):
        """app.state 有 cache_manager 时返回真实实例"""
        from backend.src.shared.core.cache import CacheManager

        mock_cache = CacheManager(config={"cache": {"enable_cache": True}})
        mock_request.app.state.cache_manager = mock_cache

        cache = get_cache_manager(mock_request)
        assert cache is mock_cache
        assert cache.enabled is True
