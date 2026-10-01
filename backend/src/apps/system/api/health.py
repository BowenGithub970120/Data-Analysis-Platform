"""
增强健康检查路由

提供多层级健康检查：
  GET /health         — 轻量存活检查（负载均衡器用；**前端 DDD 开关也从这里读**）
  GET /health/full    — 完整依赖状态检查（监控面板用）
  GET /health/ready   — 就绪检查（Kubernetes readiness probe）
  GET /features       — 运行时 Feature Flag（**注意：不在 /health 下**，本 router 无 prefix）

前端契约：``src/api/system/cattle-global-ddd.ts::initCGDDDMode()`` 读的是
``GET /health`` 的 ``features.cattle_global_ddd_mode``，**不是** ``/features``。
两者共用 ``ddd_mode_enabled()``，由 ``test_ddd_mode_switch_contract.py`` 锁死一致性。
"""

import os

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from backend.src.apps.monitor.infrastructure.health_service import health_service
from backend.src.apps.system.infrastructure.backup_probe import compute_backup_freshness
from backend.src.shared.core.app_state import get_cache_manager
from backend.src.shared.core.cache import CacheManager
from backend.src.shared.core.db_conn_mode import describe as describe_conn_mode
from backend.src.shared.core.paths import BACKEND_DIR
from backend.src.shared.core.process_role import describe as describe_process_role

router = APIRouter(tags=["health"])

#: cattle_global DDD 模式开关的环境变量名，按优先级排列。
#:
#: 优先用不带前缀的 ``CATTLE_GLOBAL_USE_DDD_MODE``；``VITE_`` 版保留为回退（历史包袱）。
#: ``VITE_*`` 本是 **Vite 的前端注入约定**，后端读它属于语义错位 —— 之所以能生效，
#: 只是因为 ``main.py`` 会以 ``override=True`` 加载仓库根的 ``.env.local``
#: （见 ``shared/core/paths.py::ENV_FILES``）。一旦有人把变量挪进 ``backend/.env``
#: （后端专属文件）而没同步根文件，或调整 Vite 前缀约定，开关就会**静默失效**。
_DDD_MODE_ENV_KEYS: tuple[str, ...] = (
    "CATTLE_GLOBAL_USE_DDD_MODE",
    "VITE_CATTLE_GLOBAL_USE_DDD_MODE",
)


def ddd_mode_enabled() -> bool:
    """cattle_global DDD 模式是否开启（**唯一判定点**）。

    原先 ``/health`` 与 ``/features`` 各写了一份 ``os.getenv(...) == "true"``，
    两处漂移就会让前端拿到互相矛盾的开关。现在统一走这里。

    判定规则：按 ``_DDD_MODE_ENV_KEYS`` 顺序取第一个「非空」变量，其值
    去空白后大小写不敏感地等于 ``true`` 才算开；全都没设 → 关。
    """
    for key in _DDD_MODE_ENV_KEYS:
        raw = os.getenv(key)
        if raw is not None and raw.strip():
            return raw.strip().lower() == "true"
    return False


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
        # D01: 连接模型开关快照（requested/effective/degraded）—— 只在 /health 与 /features
        #      两处同时暴露，否则会出现"两个端点给出矛盾开关"的老问题。
        "features": {
            "cattle_global_ddd_mode": ddd_mode_enabled(),
            "db_conn_mode": describe_conn_mode(),
            "process_role": describe_process_role(),
        },
        # ADR-050 / Phase 1: 暴露数据库备份新鲜度(RPO 可观测)。
        # 当前无集中备份 → status=unknown，这是要被"看见"的缺口，而非假装健康。
        "backup": compute_backup_freshness(),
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

    ADR-042（F02）：额外暴露**装配期路由统计**。此前 router 导入失败只写一行
    warning、进程照起、/health 仍 200 —— 于是"某个功能的路由整体消失"与
    "一切正常"在探针层面完全无法区分（这就是本项目最擅长的失败模式）。
    现在 /ready 会报告 imported / failed / stale 三个计数。

    行为保持不变：默认不因路由问题返回 503（历史上的 stale 模块是已知残留）。
    设 ``ROUTER_READY_STRICT=1`` 后可让"存在真导入失败"直接判 not_ready；
    manifest 化（ADR-043）落地后此开关应翻为默认开启。
    """
    import os

    from fastapi.responses import JSONResponse

    db = health_service.check_database()
    if db.get("status") == "error":
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "reason": "database", "detail": db.get("message")},
        )

    routers: dict = {}
    try:
        from backend.src.bootstrap.router_registry import get_assembly_stats

        routers = get_assembly_stats()
    except Exception as exc:  # pragma: no cover - 统计不可用不得影响就绪判定
        routers = {"error": str(exc)}

    strict = os.environ.get("ROUTER_READY_STRICT", "").strip().lower() in ("1", "true", "yes")
    if strict and routers.get("failed"):
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "router_assembly",
                "detail": f"{routers['failed']} 个路由模块导入失败",
                "routers": routers,
            },
        )

    return {"status": "ready", "database": db["status"], "routers": routers}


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
            # ADR-050 / Phase 1: 备份新鲜度纳入完整健康组件
            "backup": compute_backup_freshness(),
        },
    }


@router.get("/features")
def feature_flags():
    """P2-4: 运行时 Feature Flag 端点（``/features``，**不在 /health 下**）。

    ⚠️ 前端当前的 DDD 开关**不是**从这里读的 —— ``initCGDDDMode()`` 读的是
    ``GET /health`` 的 ``features.cattle_global_ddd_mode``（见 health.py 模块 docstring）。
    本端点提供更完整的开关清单，供管理页/运维使用。

    两者共用 ``ddd_mode_enabled()``，所以答案恒等；但**新增开关时若只加在这边，
    前端不会看到** —— 需要同步 ``/health.features``。

    示例响应:
        {
            "cattle_global_ddd_mode": true,
            "db_conn_mode": {"requested": "static", "effective": "static", "degraded": false},
            "env": "production"
        }
    """
    return {
        "cattle_global_ddd_mode": ddd_mode_enabled(),
        "db_conn_mode": describe_conn_mode(),
        "process_role": describe_process_role(),
        "env": os.getenv("APP_ENV") or os.getenv("ENV", "development"),
    }


# ── P1 看板：本地指标页面（公开，无鉴权）────────────────────────────────────────
# 与 /health 同源公开，避免浏览器跨域 + Token 门槛；Prometheus 明细由页面内填 Token 后拉取。
_DASHBOARD_HTML = BACKEND_DIR / "dashboards" / "local-metrics.html"


@router.get("/dashboard/metrics", include_in_schema=False)
def metrics_dashboard():
    """P1 看板脚手架：返回本地指标 HTML 页面（进程角色 / 连接模型 / 备份 / 锁等待等）。

    仅做文件透传，无业务逻辑、无 DB 访问，纯静态资产。
    """
    if _DASHBOARD_HTML.exists():
        return FileResponse(str(_DASHBOARD_HTML), media_type="text/html")
    return {"error": "dashboard html not found at " + str(_DASHBOARD_HTML)}
