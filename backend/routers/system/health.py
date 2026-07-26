"""
增强健康检查路由

提供多层级健康检查：
  GET /health        — 轻量存活检查（负载均衡器用）
  GET /health/full   — 完整依赖状态检查（监控面板用）
  GET /health/ready  — 就绪检查（Kubernetes readiness probe）
"""

from fastapi import APIRouter, Depends, Request

from backend.core.app_state import get_cache_manager
from backend.core.cache import CacheManager
from backend.src.apps.monitor.infrastructure.health_service import health_service

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness():
    """轻量存活检查 — 返回 200 表示进程存活。

    供负载均衡器/反向代理使用，不执行任何重量级检查。
    """
    return {"status": "ok", "service": "art-quant-api"}


@router.get("/ready")
def readiness():
    """就绪检查 — 检查数据库等关键依赖是否就绪。

    供 Kubernetes readiness probe 使用。
    返回 200 表示可接受流量，503 表示尚未就绪。
    """
    from fastapi.responses import JSONResponse

    db = health_service.check_database()
    if db.get("status") == "error":
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "reason": "database", "detail": db.get("message")},
        )
    return {"status": "ready", "database": db["status"]}


@router.get("/full")
def full_health(request: Request, cache: CacheManager = Depends(get_cache_manager)):
    """完整健康检查 — 返回所有依赖状态。

    供监控面板/告警系统使用。
    """
    db = health_service.check_database()
    cache_status = health_service.check_cache(cache)
    circuit_status = health_service.check_circuit_breakers()
    scheduler_status = health_service.check_scheduler()

    overall = health_service.compute_overall(db, cache_status, circuit_status, scheduler_status)

    return {
        "status": overall,
        "timestamp": None,  # 由 middleware 注入
        "components": {
            "database": db,
            "cache": cache_status,
            "circuit_breaker": circuit_status,
            "scheduler": scheduler_status,
        },
    }
