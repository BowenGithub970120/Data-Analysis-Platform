"""

统一路由注册模块（自动发现版）

所有路由通过此模块统一注册，支持 API 版本控制

使用方式：

    from backend.core.router_registry import register_routers

    register_routers(app)


# 为什么用自动发现而非手动注册？
# (1) 87 个路由手动维护极易遗漏，自动扫描零遗漏；
# (2) 新模块只需放文件+导出 APIRouter，无需改注册代码，符合开闭原则；
# (3) __router_meta__ 提供声明式配置（prefix/tags/权限），替代分散的 include_router 调用。

架构说明：

  - 自动扫描 backend/routers/ 和 backend/src/apps/ 下的路由模块
  - 每个路由模块可导出 __router_meta__ dict 配置注册元信息
  - 路由模块中所有 APIRouter 实例会被自动发现并注册
  - 排除列表 _SKIP_MODULES 控制不注册的模块
  - _ROUTER_OVERRIDES 为无 prefix 的路由提供外部 prefix


────────────────────────────────────────────────────────────────────────────

路由架构概览（2026-05 已稳定）

────────────────────────────────────────────────────────────────────────────

本系统采用双轨制路由架构：

  Legacy 路由（backend/routers/）—— [WARN] 已冻结（ADR-002）
    - 禁止新增端点或模块，仅允许 Bug 修复
    - backtrader / performance / sktime / beef 等域
    - 薄路由 + Service 层

  DDD 路由（backend/src/apps/）—— [OK] 活跃开发
    - 12 个域全部激活并注册
    - 四层架构 + CQRS 模式
    - 所有新功能必须在此实现

  永久保留（不迁移 DDD）：
    - Beef 域（业务特殊，59端点）
    - Sktime 域（领域特殊，21端点）

_LEGACY_FROZEN = True  # ADR-002: 所有新功能必须在 DDD 应用中实现

────────────────────────────────────────────────────────────────────────────

"""

import importlib
import logging
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI

logger = logging.getLogger(__name__)


# ── API 版本配置 ───────────────────────────────────────────────────────────────

API_VERSION = "v1"

# 统一 API 前缀格式
API_PREFIX = f"/api/{API_VERSION}"


# ── 扫描路径配置 ─────────────────────────────────────────────────────────────

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_LEGACY_ROUTERS_DIR = _BACKEND_DIR / "routers"
_DDD_APPS_DIR = _BACKEND_DIR / "src" / "apps"


# ── 排除模块（不扫描、不注册）───────────────────────────────────────────────

_SKIP_MODULES: set[str] = {
    # __init__.py 不含路由
    "backend.routers",
    "backend.routers.beef",
    "backend.routers.gateway",
    "backend.routers.market",
    "backend.routers.monitoring",
    "backend.routers.performance",
    "backend.routers.quant",
    "backend.routers.sktime",
    "backend.routers.system",
    # 辅助模块（非路由，无 APIRouter 实例）
    "backend.routers.quant.backtrader_schemas",
    "backend.routers.quant.backtrader_execution",
    "backend.routers.quant.factor_schemas",
    "backend.routers.quant.node_registry_router",
    "backend.routers.sktime.sktime_schema",
    "backend.routers.system.easyxt.helpers",
    "backend.routers.system.easyxt.analysis",
    "backend.routers.system.easyxt.financial",
    "backend.routers.system.easyxt.derivatives",
    "backend.routers.system.easyxt.paper",
    "backend.routers.system.easyxt.trade",
    "backend.routers.system.easyxt.market",
    "backend.routers.system.base_data",
    # DDD apps root
    "backend.src.apps",
}

# ── Legacy 路由模块（明确列出，确保注册顺序和完整性）────────────────────────

_LEGACY_ROUTER_MODULES: list[str] = [
    # Beef 域
    "backend.routers.beef.article_crawler",
    "backend.routers.beef.articles",
    "backend.routers.beef.cifer_monitor",
    "backend.routers.beef.filter",
    "backend.routers.beef.meat_import",
    "backend.routers.beef.system_router",
    "backend.routers.beef.translate",
    "backend.routers.beef.wechat",
    # Gateway 域
    "backend.routers.gateway.gateway_router",
    "backend.routers.gateway.gateway_ws",
    # Market 域
    "backend.routers.market.market_data_v2_router",
    "backend.routers.market.market_insight_router",
    "backend.routers.market.minerva_router",
    # Monitoring 域
    "backend.routers.monitoring.alert_router",
    # Performance 域
    "backend.routers.performance.break_even_router",
    "backend.routers.performance.performance_router",
    "backend.routers.performance.report_router",
    # Quant 域
    "backend.routers.quant.backtrader_router",
    "backend.routers.quant.comparison_router",
    "backend.routers.quant.exchange_router",
    "backend.routers.quant.experiment_router",
    "backend.routers.quant.factor_router",
    "backend.routers.quant.notification_router",
    "backend.routers.quant.paper_trade_router",
    "backend.routers.quant.regime_router",
    "backend.routers.quant.scoring_router",
    "backend.routers.quant.strategy_router",
    "backend.routers.quant.strategy_version_router",
    "backend.routers.quant.workflow_router",
    # Sktime 域
    "backend.routers.sktime.market_sktime_router",
    # System 域
    "backend.routers.system.base_data_router",
    "backend.routers.system.cache",
    "backend.routers.system.dict_router",
    "backend.routers.system.drill_down",
    "backend.routers.system.easyxt",
    "backend.routers.system.health",
    "backend.routers.system.log_viewer",
    "backend.routers.system.logs_router",
    "backend.routers.system.metrics_router",
    "backend.routers.system.quant_bridge_router",
    "backend.routers.system.upload_router",
]

# ── DDD 路由模块 ──────────────────────────────────────────────────────────────

_DDD_ROUTER_MODULES: list[str] = [
    "backend.src.apps.article.api.controllers",
    "backend.src.apps.backtest.api.controllers",
    "backend.src.apps.business.api.controllers",
    "backend.src.apps.code_generator.api.controllers",
    "backend.src.apps.crawler.api.controllers",
    "backend.src.apps.crm.api.controllers",
    "backend.src.apps.datacenter.api.controllers",
    "backend.src.apps.iam.api.controllers",
    "backend.src.apps.inventory.api.controllers",
    "backend.src.apps.market_data.api.controllers",
    "backend.src.apps.market_data.api.market_price_controller",
    "backend.src.apps.market_data.api.macro_data_controller",
    "backend.src.apps.market_data.api.overseas_live_cattle_controller",
    "backend.src.apps.monitor.api.controllers",
    "backend.src.apps.scheduler.api.controllers",
    "backend.src.apps.strategies.api.controllers",
    "backend.src.apps.trading.api.controllers",
    "backend.src.apps.macro_analysis.api.controllers",
    "backend.src.apps.futures_discount.api.controllers",
    "backend.src.apps.ollama.api.controllers",
    "backend.src.apps.llm_settings.api.controllers",
]


# ── 路由注册覆盖配置 ─────────────────────────────────────────────────────────
# 对于 router 自身没有 prefix 的，需要指定外部注入的 prefix 和 domain
# 格式: {(module_name, router_var_name): {"prefix": ..., "domain": ...}}

_ROUTER_OVERRIDES: dict[tuple[str, str], dict[str, str]] = {
    # gateway_router.gateway_protected_router: router 没有 prefix，需注入 /api/v1/gateway
    ("backend.routers.gateway.gateway_router", "gateway_protected_router"): {
        "prefix": "/api/v1/gateway",
        "domain": "Gateway",
    },
    # gateway_ws: router 没有 prefix，需注入 /ws/gateway
    ("backend.routers.gateway.gateway_ws", "router"): {
        "prefix": "/ws/gateway",
        "domain": "Gateway",
    },
    # cache.public_router: 已有 prefix /health
    ("backend.routers.system.cache", "public_router"): {
        "domain": "Health",
    },
    # cache.protected_router (renamed from `router` in cache.py): 无 prefix
    ("backend.routers.system.cache", "protected_router"): {
        "prefix": "/api/v1/cache",
        "domain": "System",
    },
    # drill_down: 无 prefix
    ("backend.routers.system.drill_down", "router"): {
        "prefix": "/api/v1/drill-down",
        "domain": "System",
    },
    # log_viewer: 无 prefix
    ("backend.routers.system.log_viewer", "router"): {
        "prefix": "/api/v1/log-viewer",
        "domain": "System",
    },
    # health: 无 prefix
    ("backend.routers.system.health", "router"): {
        "domain": "Health",
    },
    # metrics: 无 prefix
    ("backend.routers.system.metrics_router", "router"): {
        "domain": "System",
    },
    # beeftochina_data: 无 prefix (inline paths)
    ("backend.routers.market.beeftochina_data_router", "router"): {
        "prefix": "/api/v1/beeftochina-data",
        "domain": "Market",
    },
    # minerva_price: 无 prefix (inline paths)
    ("backend.routers.market.minerva_router", "router"): {
        "prefix": "/api/v1/minerva-price",
        "domain": "Market",
    },
    # mooket_data: 无 prefix (inline paths)
    ("backend.routers.market.mooket_data_router", "router"): {
        "prefix": "/api/v1/mooket-data",
        "domain": "Market",
    },
    # logs_router.logs_protected_router: 已有 prefix /api/v1
    ("backend.routers.system.logs_router", "logs_protected_router"): {
        "domain": "System",
    },
    # strategy_version_router.strategy_version_protected_router
    ("backend.routers.quant.strategy_version_router", "strategy_version_protected_router"): {
        "domain": "Quant",
    },
    # article controllers
    ("backend.src.apps.article.api.controllers", "article_crud_router"): {
        "domain": "Article",
    },
    ("backend.src.apps.article.api.controllers", "category_router"): {
        "domain": "Article",
    },
    # code_generator
    ("backend.src.apps.code_generator.api.controllers", "code_gen_router"): {
        "domain": "CodeGen",
    },
    # IAM
    ("backend.src.apps.iam.api.controllers", "auth_router"): {
        "domain": "IAM",
    },
    ("backend.src.apps.iam.api.controllers", "user_router"): {
        "domain": "IAM",
    },
    ("backend.src.apps.iam.api.controllers", "role_router"): {
        "domain": "IAM",
    },
    ("backend.src.apps.iam.api.controllers", "permission_router"): {
        "domain": "IAM",
    },
    ("backend.src.apps.iam.api.controllers", "field_perm_router"): {
        "domain": "IAM",
    },
    # market_data
    ("backend.src.apps.market_data.api.controllers", "market_data_router"): {
        "domain": "MarketData",
    },
    ("backend.src.apps.market_data.api.market_price_controller", "market_price_router"): {
        "domain": "MarketData",
    },
    ("backend.src.apps.market_data.api.macro_data_controller", "macro_data_router"): {
        "domain": "MarketData",
    },
    # ADR-007: business break_even_router 已移除（与 performance.break_even_router 完全重叠）
    # 原 _SKIP_ROUTERS 补丁已随 DDD 路由定义移除而清理
}

# 不注册的 (module, var_name) 组合（已通过其他路由注册，避免重复）
_SKIP_ROUTERS: set[tuple[str, str]] = {
    # cache.router 是 protected_router 的向后兼容别名，跳过以避免重复注册
    ("backend.routers.system.cache", "router"),
    # easyxt 子路由已通过 easyxt.__init__.router.include_router 注册，不要重复注册
    ("backend.routers.system.easyxt", "analysis_router"),
    ("backend.routers.system.easyxt", "derivatives_router"),
    ("backend.routers.system.easyxt", "financial_router"),
    ("backend.routers.system.easyxt", "market_router"),
    ("backend.routers.system.easyxt", "paper_router"),
    ("backend.routers.system.easyxt", "trade_router"),
}


# ── 域名推断（从模块路径提取）───────────────────────────────────────────────

_DOMAIN_FROM_PATH: dict[str, str] = {
    "beef": "Beef",
    "gateway": "Gateway",
    "market": "Market",
    "monitoring": "Monitoring",
    "performance": "Performance",
    "quant": "Quant",
    "sktime": "Sktime",
    "system": "System",
    "article": "Article",
    "backtest": "Quant",
    "business": "Business",
    "code_generator": "CodeGen",
    "crawler": "Crawler",
    "crm": "CRM",
    "datacenter": "Datacenter",
    "iam": "IAM",
    "inventory": "Inventory",
    "market_data": "MarketData",
    "monitor": "Monitor",
    "scheduler": "Scheduler",
    "strategies": "Strategies",
    "trading": "Trading",
    "macro_analysis": "MacroAnalysis",
    "futures_discount": "FuturesDiscount",
    "ollama": "Ollama",
    "llm_settings": "LLMSettings",
}


def _infer_domain(module_name: str) -> str:
    """从模块路径推断域名"""
    parts = module_name.split(".")
    # 对于 backend.routers.xxx.yyy, 取 xxx
    # 对于 backend.src.apps.xxx.api.controllers, 取 xxx
    if "routers" in parts:
        idx = parts.index("routers")
        if idx + 1 < len(parts):
            key = parts[idx + 1]
            return _DOMAIN_FROM_PATH.get(key, key.capitalize())
    if "apps" in parts:
        idx = parts.index("apps")
        if idx + 1 < len(parts):
            key = parts[idx + 1]
            return _DOMAIN_FROM_PATH.get(key, key.capitalize())
    return "Default"


# ── 自动发现路由 ─────────────────────────────────────────────────────────────


def _discover_routers_in_module(module_name: str) -> list[tuple[str, APIRouter, str | None]]:
    """从模块中发现所有 APIRouter 实例。

    Returns:
        list of (router_var_name, router_instance, override_prefix_or_None)
    """
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        logger.error("[RouterRegistry] Failed to import %s: %s", module_name, exc, exc_info=True)
        return []

    routers: list[tuple[str, APIRouter, str | None]] = []
    for attr_name in dir(module):
        if attr_name.startswith("_"):
            continue
        obj = getattr(module, attr_name, None)
        if not isinstance(obj, APIRouter):
            continue

        # 检查是否跳过
        if (module_name, attr_name) in _SKIP_ROUTERS:
            continue

        # 确定外部注入 prefix
        override = _ROUTER_OVERRIDES.get((module_name, attr_name))
        override_prefix = override.get("prefix") if override else None
        routers.append((attr_name, obj, override_prefix))

    return routers


# ── 可选 Realtime 路由 ───────────────────────────────────────────────────────

_ENABLES_MOCK_REALTIME = os.getenv("ENABLE_MOCK_REALTIME", "false").lower() == "true"


# ── 路由注册 ─────────────────────────────────────────────────────────────────


def register_routers(app: FastAPI) -> None:
    """注册所有路由到 FastAPI 应用

    自动扫描 legacy 和 DDD 路由模块，发现 APIRouter 实例并注册。
    """

    # 收集所有需要扫描的模块
    all_modules = _LEGACY_ROUTER_MODULES + _DDD_ROUTER_MODULES

    # 发现并注册
    registered_count = 0
    domain_groups: dict[str, list[tuple[str, Any]]] = {}  # domain -> [(var_name, router)]

    for module_name in all_modules:
        discovered = _discover_routers_in_module(module_name)
        for var_name, router_obj, override_prefix in discovered:
            # 确定 domain
            override = _ROUTER_OVERRIDES.get((module_name, var_name))
            domain = override.get("domain") if override else None
            if not domain:
                domain = _infer_domain(module_name)

            # 注册路由
            router_has_prefix = bool(getattr(router_obj, "prefix", "") or "")
            if not router_has_prefix and override_prefix:
                app.include_router(router_obj, prefix=override_prefix)
            else:
                app.include_router(router_obj)

            # 记录
            domain_groups.setdefault(domain, []).append((var_name, router_obj))
            registered_count += 1

            actual_prefix = getattr(router_obj, "prefix", "") or override_prefix or ""
            logger.debug(
                "[RouterRegistry] Registered %s.%s → %s (prefix=%s)",
                module_name.split(".")[-1],
                var_name,
                domain,
                actual_prefix,
            )

    # 注册可选的 Realtime 路由
    if _ENABLES_MOCK_REALTIME:
        try:
            from backend.routers.market.realtime_router import router as realtime_router

            app.include_router(realtime_router)
            registered_count += 1
            domain_groups.setdefault("Market", []).append(("realtime_router", realtime_router))
        except Exception as exc:
            logger.warning("[RouterRegistry] Failed to register realtime_router: %s", exc)

    logger.info(
        "[RouterRegistry] Registered %d routers from %d modules (%d domains) with API version %s",
        registered_count,
        len(all_modules),
        len(domain_groups),
        API_VERSION,
    )


def get_api_version() -> str:
    """获取当前 API 版本"""
    return API_VERSION


def get_api_prefix() -> str:
    """获取当前 API 前缀（仅用于信息展示）"""
    return API_PREFIX


def get_registered_routes(app: FastAPI) -> list[tuple[str, str]]:
    """获取所有已注册的路由信息（用于调试）"""
    routes = []
    for route in app.routes:
        if hasattr(route, "path") and hasattr(route, "methods"):
            methods = ",".join(sorted(route.methods or set())) if route.methods else ""
            routes.append((route.path, methods))
    return sorted(routes)
