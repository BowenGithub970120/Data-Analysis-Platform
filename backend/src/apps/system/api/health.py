"""
增强健康检查路由

提供多层级健康检查：
  GET /health         — 轻量存活检查（负载均衡器用）
  GET /health/full    — 完整依赖状态检查（监控面板用）
  GET /health/ready   — 就绪检查（Kubernetes readiness probe）
  GET /health/features — 运行时 Feature Flag（前端初始化用）
"""

import os

from fastapi import APIRouter, Depends, Request

from backend.src.apps.monitor.infrastructure.health_service import health_service
from backend.src.shared.core.app_state import get_cache_manager
from backend.src.shared.core.cache import CacheManager

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness():
    """轻量存活检查 — 返回 200 表示进程存活。

    供负载均衡器/反向代理使用，不执行任何重量级检查。
    P2-4: 新增 ddd_mode 状态，供前端运行时读取。
    """
    return {
        "status": "ok",
        "service": "art-quant-api",
        # P2-4: 运行时 Feature Flag — 前端可据此切换 DDD 模式
        "features": {"cattle_global_ddd_mode": os.getenv("VITE_CATTLE_GLOBAL_USE_DDD_MODE", "false") == "true"},
    }


@router.get("/healthz")
def liveness_alias():
    """存活探针标准别名（交付文档《系统设计》§5.2.1 要求的 /healthz）。

    与 /health 等价，供 K8s liveness probe / 自托管负载均衡使用。
    """
    return liveness()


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


@router.get("/readyz")
def readiness_alias():
    """就绪探针标准别名（交付文档《系统设计》§5.2.1 要求的 /readyz）。

    与 /ready 等价，检查数据库等关键依赖，未就绪返回 503。
    """
    return readiness()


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


@router.get("/features")
def feature_flags():
    """P2-4: 运行时 Feature Flag 端点。

    返回当前启用的功能开关，供前端应用初始化时读取。
    前端应优先从此端点获取配置，编译时 import.meta.env 作为兜底默认值。

    示例响应:
        {
            "cattle_global_ddd_mode": true,
            "env": "production"
        }
    """
    return {
        "cattle_global_ddd_mode": os.getenv("VITE_CATTLE_GLOBAL_USE_DDD_MODE", "false") == "true",
        "env": os.getenv("APP_ENV") or os.getenv("ENV", "development"),
    }
