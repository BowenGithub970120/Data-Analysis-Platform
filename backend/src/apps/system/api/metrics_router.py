"""
Prometheus Metrics 端点路由
提供 /metrics 端点供 Prometheus 抓取

Phase 1 增强（2026-05）：
- Summary 指标直接暴露 P50/P95/P99
- 慢请求分级监控
- 缓存/DB/外部 API 性能指标
"""

import logging

logger = logging.getLogger(__name__)


from fastapi import APIRouter, Depends, Response

from backend.src.shared.core.app_state import get_cache_manager
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.cache import CacheManager
from backend.src.shared.core.metrics import get_metrics, init_app_metrics

router = APIRouter(tags=["metrics"], dependencies=[Depends(get_current_user)])


def _init_metrics(cache_manager: CacheManager | None = None) -> None:
    """延迟初始化（避免循环导入）"""
    try:
        import os

        version = os.getenv("APP_VERSION", "3.0.1")
    except Exception as _exc:
        logger.exception("Suppressed error in metrics_router")
        version = "3.0.1"
    init_app_metrics(version=version, cache_manager=cache_manager)


# 启动时初始化（使用缓存管理器）
_cache_initialized = False


def _ensure_metrics_init(cache_manager: CacheManager | None = None) -> None:
    """确保指标只初始化一次"""
    global _cache_initialized
    if not _cache_initialized:
        _init_metrics(cache_manager)
        _cache_initialized = True


@router.get("/metrics")
async def metrics(
    cache_manager: CacheManager | None = Depends(get_cache_manager),
) -> Response:
    """
    Prometheus 指标端点

    返回 Prometheus 格式的指标数据，包含：
    - HTTP 请求: 计数、P50/P95/P99、慢请求分级
    - 缓存: 命中率、LRU 状态
    - 数据库: 查询延迟、错误计数
    - 外部 API: 调用延迟、错误计数

    建议 Prometheus 配置：
        scrape_configs:
          - job_name: 'art-backend'
            static_configs:
              - targets: ['localhost:8002']
            metrics_path: '/metrics'

    Grafana 查询示例（P50 延迟）：
        histogram_quantile(0.50, rate(http_request_duration_seconds_bucket[5m]))
        或直接用 Summary：
        http_request_latency_summary_seconds{quantile="0.5"}
    """
    _ensure_metrics_init(cache_manager)
    metrics_data, content_type = get_metrics()
    return Response(content=metrics_data, media_type=content_type)
