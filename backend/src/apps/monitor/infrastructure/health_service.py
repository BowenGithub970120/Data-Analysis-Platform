"""
健康检查服务

封装各层级健康探测逻辑，Router 层仅调用此服务，
不再直接 import backend.src.db 或其他基础设施模块。
"""

import logging
from typing import Any

from backend.src.shared.core.cache import CacheManager

logger = logging.getLogger(__name__)


class HealthService:
    """聚合各依赖组件的健康状态"""

    def check_database(self) -> dict[str, Any]:
        """检查数据库连接状态"""
        try:
            from backend.src.db.registry import registry

            stats = registry.get_all_stats()
            db_stats = stats.get("databases", stats) if isinstance(stats, dict) else {}
            unhealthy = [k for k, v in db_stats.items() if not v.get("engine_ready", True)]
            return {
                "status": "ok" if not unhealthy else "degraded",
                "total_databases": stats.get("total_databases", len(db_stats)),
                "unhealthy": unhealthy,
            }
        except ImportError:
            return {"status": "unknown", "message": "DatabaseRegistry not available"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def check_cache(self, cache: CacheManager | None = None) -> dict[str, Any]:
        """检查缓存层状态"""
        if cache is None:
            return {"status": "unknown", "message": "Cache not injected"}
        if not cache.enabled:
            return {"status": "disabled", "message": "Caching disabled"}
        stats = cache.get_stats()
        return {
            "status": "ok",
            "l1_size": stats["l1"]["size"],
            "l1_hit_rate": stats["l1"]["hit_rate"],
            "l2_available": stats["l2"].get("available", False),
            "l2_size": stats["l2"].get("size", 0),
        }

    def check_circuit_breakers(self) -> dict[str, Any]:
        """检查熔断器状态"""
        try:
            from backend.src.shared.core.circuit_breaker import list_circuit_breakers

            all_stats = list_circuit_breakers()
            if not all_stats:
                return {"status": "ok", "circuits": {}, "message": "No circuits registered"}

            open_circuits = [name for name, s in all_stats.items() if s.get("state") == "OPEN"]
            return {
                "status": "degraded" if open_circuits else "ok",
                "circuits": all_stats,
                "open_circuits": open_circuits,
            }
        except ImportError:
            return {"status": "unknown", "message": "CircuitBreaker not available"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def check_scheduler(self) -> dict[str, Any]:
        """检查 APScheduler 状态"""
        try:
            from backend.src.bootstrap.scheduler_engine import APSchedulerEngine

            engine = APSchedulerEngine.get_instance()
            if engine is None:
                return {"status": "not_initialized", "message": "Scheduler not started"}
            jobs = engine.get_jobs()
            return {
                "status": "ok",
                "job_count": len(jobs),
                "running": engine.running,
            }
        except ImportError:
            return {"status": "unknown", "message": "APScheduler not available"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def compute_overall(self, *statuses: dict[str, Any]) -> str:
        """根据各组件状态计算整体健康状态"""
        status_values = [s.get("status", "unknown") for s in statuses]
        if "error" in status_values:
            return "unhealthy"
        if "degraded" in status_values:
            return "degraded"
        return "healthy"


# 模块级单例
health_service = HealthService()
