"""

统一路由注册模块（manifest 驱动装配版 / I04）

所有路由通过此模块统一注册，支持 API 版本控制。

I04（2026-09-26）：装配源从"import 扫描硬编码表"切到"读 manifest 真扫描"。
  - 主路径 register_routers → 读 apps/*/app.yaml（I01–I03 已证 diff=0 的真 manifest）。
  - manifest 缺失/解析失败 → 回退 import-scan（旧 _DDD_ROUTER_MODULES 等表）并打印 WARNING，
    保证中断安全（manifest 丢了也不至于路由全空）。
  - 两条路径共用 _discover_routers_in_module，注册结果逐一对等（见 i04 对拍脚本）。

使用方式：

    from backend.src.bootstrap.router_registry import register_routers

    register_routers(app)


# 为什么用 manifest 驱动而非纯 import-scan？
# (1) 27 个 app 的路由装配有了单一可见真相源（app.yaml），改路由改 manifest 即可审计；
# (2) 新模块只需放文件 + 导出 APIRouter + 在 app.yaml 登记，符合开闭原则；
# (3) __router_meta__ 与 manifest overrides[] 提供声明式配置（prefix/tags/权限）。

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

  Legacy 路由（backend/routers/）—— [WARN] 冻结（ADR-002/028）
    - 禁止新增端点或模块，仅允许 Bug 修复
    - Legacy 路由子域已全部迁移至 DDD apps（gateway/monitoring/performance/quant/system/market/sktime/beef），
      backend/routers/ 空占位已移除（2026-09-22 归档至桌面备份）
    - 薄路由 + Service 层
    - 注：shipping_freight 已并入 crawler/cattle_global（DDD），非独立 Legacy 域

  DDD 路由（backend/src/apps/）—— [OK] 活跃开发
    - Beef 域于 2026-09-22 迁入 market_data/api/beef（sktime 同款 ADR-032 路径），Beef 路由/前缀/行为零改动，爬虫逻辑未动
    - Sktime 域于 2026-09 迁入 market_data/api/sktime_controller
    - 18 个域全部激活并注册
    - 四层架构 + CQRS 模式
    - 所有新功能必须在此实现

_LEGACY_FROZEN = True  # ADR-002: 所有新功能必须在 DDD 应用中实现

────────────────────────────────────────────────────────────────────────────

"""

import importlib
import logging
import os
from typing import Any

from fastapi import APIRouter, FastAPI

from backend.src.shared.core.paths import BACKEND_SRC_DIR

logger = logging.getLogger(__name__)


# ── API 版本配置 ───────────────────────────────────────────────────────────────

API_VERSION = "v1"

# 统一 API 前缀格式
API_PREFIX = f"/api/{API_VERSION}"


# ── 扫描路径配置 ─────────────────────────────────────────────────────────────

_BACKEND_DIR = BACKEND_SRC_DIR
_LEGACY_ROUTERS_DIR = _BACKEND_DIR / "routers"
_DDD_APPS_DIR = _BACKEND_DIR / "src" / "apps"


# ── 排除模块（不扫描、不注册）───────────────────────────────────────────────

_SKIP_MODULES: set[str] = {
    # __init__.py 不含路由
    "backend.routers",
    # 辅助模块（非路由，无 APIRouter 实例）
    "backend.src.apps.backtest.api.backtrader_schemas",
    "backend.src.apps.backtest.api.backtrader_execution",
    "backend.src.apps.strategies.api.factor_schemas",
    "backend.src.apps.workflow.api.node_registry_router",
    "backend.src.apps.system.api.easyxt.helpers",
    "backend.src.apps.system.api.easyxt.analysis",
    "backend.src.apps.system.api.easyxt.financial",
    "backend.src.apps.system.api.easyxt.derivatives",
    "backend.src.apps.system.api.easyxt.paper",
    "backend.src.apps.system.api.easyxt.trade",
    "backend.src.apps.system.api.easyxt.market",
    # DDD apps root
    "backend.src.apps",
    # ── I03 裁决（2026-09-26）：真未注册路由模块，**有意**不进装配（运行时不受影响）──
    # 裁决依据：verify_manifest 导入闭包分析 + 前端引用扫描（详见该脚本 docstring）。
    # 这些模块都定义了 APIRouter 但不在任何 registry 模块的导入闭包内，即端点当前
    # **并未被服务**；加 skip 是把"沉默的未接线"变成"显式的有据不注册"。
    # 要启用任何一个：从本清单移到 _DDD_ROUTER_MODULES 并确认前端/调用方契约。
    "backend.src.apps.backtest.api.advanced_router",  # WIP：/api/v1/backtest-advanced，前端零引用
    "backend.src.apps.data.api.controllers",  # worker 型 app 的空聚合 router，无端点
    "backend.src.apps.gateway.api.controllers",  # 与已注册 gateway_router 同前缀的旧聚合，防路由冲突
    "backend.src.apps.monitoring.api.controllers",  # 空聚合；alert_router 已单独注册
    "backend.src.apps.performance.api.controllers",  # 空聚合；三个域路由已单独注册
    "backend.src.apps.system.api.controllers",  # 空聚合；system 域 11 个路由已单独注册
}

# 条件注册模块（register_routers 内按 env 懒加载，如 ENABLE_MOCK_REALTIME）。
# 不进 _DDD_ROUTER_MODULES（静态清单），verify_manifest 对它们豁免 diff。
_CONDITIONAL_ROUTER_MODULES: set[str] = {
    "backend.src.apps.market_data.api.realtime_controller",  # ENABLE_MOCK_REALTIME=1 时注册
}

# ── Legacy 路由模块（明确列出，确保注册顺序和完整性）────────────────────────

_LEGACY_ROUTER_MODULES: list[str] = [
    # Beef 域（2026-09-22 迁入 DDD market_data/api/beef，见 _DDD_ROUTER_MODULES）
    # Gateway 域
    # Monitoring 域
    # Performance 域
    # Quant 域
    # Sktime 域（ADR-032 迁入 DDD market_data.api.sktime_controller，见 _DDD_ROUTER_MODULES）
    # System 域
]

# ── DDD 路由模块 ──────────────────────────────────────────────────────────────

_DDD_ROUTER_MODULES: list[str] = [
    "backend.src.apps.backtest.api.controllers",
    "backend.src.apps.business.api.controllers",
    "backend.src.apps.code_generator.api.controllers",
    "backend.src.apps.crawler.api.controllers",
    "backend.src.apps.crawler.cattle_global.api.router",  # DDD 独立挂载，避免父 router include 造成的双层 prefix 嵌套
    "backend.src.apps.crm.api.controllers",
    "backend.src.apps.dashboard.api.controllers",
    "backend.src.apps.dashboard.api.console_controller",
    "backend.src.apps.datacenter.api.controllers",
    "backend.src.apps.iam.api.controllers",
    "backend.src.apps.market_data.api.controllers",
    "backend.src.apps.market_data.api.market_price_controller",
    "backend.src.apps.market_data.api.macro_data_controller",
    # 产品目录子域（ADR-029 第二步试点：legacy market_data_v2_router 迁入，11 端点路径不变）
    "backend.src.apps.market_data.api.product_catalog_controller",
    # Minerva 价格指数子域（ADR-029A 定域：legacy minerva_router 迁入，prefix 已内联）
    "backend.src.apps.market_data.api.minerva_index_controller",
    # market-insight DDD api 层（ADR-029 第一步：路由自 legacy 物理迁入，路径前缀不变）
    "backend.src.apps.market_insight.api.routers.market_insight_router",
    "backend.src.apps.market_insight.api.routers.market_insight_ws_router",
    "backend.src.apps.monitor.api.controllers",
    "backend.src.apps.monitor.api.ip_whitelist_controller",
    "backend.src.apps.strategies.api.controllers",
    "backend.src.apps.trading.api.controllers",
    "backend.src.apps.macro_analysis.api.controllers",
    "backend.src.apps.futures_discount.api.controllers",
    "backend.src.apps.ollama.api.controllers",
    "backend.src.apps.llm_settings.api.controllers",
    "backend.src.apps.gateway.api.gateway_router",
    "backend.src.apps.gateway.api.gateway_ws",
    "backend.src.apps.monitoring.api.alert_router",
    "backend.src.apps.performance.api.break_even_router",
    "backend.src.apps.performance.api.performance_router",
    "backend.src.apps.performance.api.report_router",
    "backend.src.apps.backtest.api.backtrader_router",
    "backend.src.apps.backtest.api.comparison_router",
    "backend.src.apps.datacenter.api.data_center_router",
    "backend.src.apps.trading.api.exchange_router",
    "backend.src.apps.backtest.api.experiment_router",
    "backend.src.apps.strategies.api.factor_router",
    "backend.src.apps.monitor.api.notification_router",
    "backend.src.apps.trading.api.paper_trade_router",
    "backend.src.apps.backtest.api.performance_router",
    "backend.src.apps.backtest.api.regime_router",
    "backend.src.apps.trading.api.risk_manager_router",
    "backend.src.apps.strategies.api.scoring_router",
    "backend.src.apps.strategies.api.strategy_router",
    "backend.src.apps.strategies.api.strategy_template_router",
    "backend.src.apps.strategies.api.strategy_version_router",
    "backend.src.apps.workflow.api.workflow_router",
    "backend.src.apps.system.api.base_data_router",
    "backend.src.apps.system.api.cache",
    "backend.src.apps.system.api.dict_router",
    "backend.src.apps.system.api.easyxt",
    "backend.src.apps.system.api.health",
    "backend.src.apps.system.api.log_viewer",
    "backend.src.apps.system.api.logs_router",
    "backend.src.apps.system.api.metrics_router",
    "backend.src.apps.system.api.quant_bridge_router",
    "backend.src.apps.system.api.upload_router",
    "backend.src.apps.system.api.jobs_router",  # C8：失败作业只读查询端点
    # Sktime 子域（ADR-032：legacy routers/sktime/market_sktime_router 物理迁入，prefix /api/v1/market-sktime 不变）
    "backend.src.apps.market_data.api.sktime_controller",
    # Beef 子域（2026-09-22：legacy routers/beef 物理迁入，模块名 + prefix + 行为零改动，爬虫逻辑未动）
    "backend.src.apps.market_data.api.beef.article_crawler",
    "backend.src.apps.market_data.api.beef.articles",
    "backend.src.apps.market_data.api.beef.cifer_monitor",
    "backend.src.apps.market_data.api.beef.filter",
    "backend.src.apps.market_data.api.beef.meat_import",
    "backend.src.apps.market_data.api.beef.system_router",
    "backend.src.apps.market_data.api.beef.translate",
    "backend.src.apps.market_data.api.beef.wechat",
]


# ── 路由注册覆盖配置 ─────────────────────────────────────────────────────────
# 对于 router 自身没有 prefix 的，需要指定外部注入的 prefix 和 domain
# 格式: {(module_name, router_var_name): {"prefix": ..., "domain": ...}}

_ROUTER_OVERRIDES: dict[tuple[str, str], dict[str, str]] = {
    # gateway_router.gateway_protected_router: router 没有 prefix，需注入 /api/v1/gateway
    ("backend.src.apps.gateway.api.gateway_router", "gateway_protected_router"): {
        "prefix": "/api/v1/gateway",
        "domain": "Gateway",
    },
    # gateway_ws: router 没有 prefix，需注入 /ws/gateway
    ("backend.src.apps.gateway.api.gateway_ws", "router"): {
        "prefix": "/ws/gateway",
        "domain": "Gateway",
    },
    # cache.public_router: 已有 prefix /health
    ("backend.src.apps.system.api.cache", "public_router"): {
        "domain": "Health",
    },
    # cache.protected_router (renamed from `router` in cache.py): 无 prefix
    ("backend.src.apps.system.api.cache", "protected_router"): {
        "prefix": "/api/v1/cache",
        "domain": "System",
    },
    # log_viewer: 无 prefix
    ("backend.src.apps.system.api.log_viewer", "router"): {
        "prefix": "/api/v1/log-viewer",
        "domain": "System",
    },
    # health: 无 prefix
    ("backend.src.apps.system.api.health", "router"): {
        "domain": "Health",
    },
    # metrics: 无 prefix
    ("backend.src.apps.system.api.metrics_router", "router"): {
        "domain": "System",
    },
    # logs_router.logs_protected_router: 已有 prefix /api/v1
    ("backend.src.apps.system.api.logs_router", "logs_protected_router"): {
        "domain": "System",
    },
    # strategy_version_router.strategy_version_protected_router
    ("backend.src.apps.strategies.api.strategy_version_router", "strategy_version_protected_router"): {
        "domain": "Quant",
    },
    # ── DDD 应用的 domain 声明已全部迁移到各控制器的 __router_meta__ ──
    # (code_generator, iam, market_data 等 3 个域共 12 个 router)
    # ADR-007: business break_even_router 已移除
}

# 不注册的 (module, var_name) 组合（已通过其他路由注册，避免重复）
_SKIP_ROUTERS: set[tuple[str, str]] = {
    # cache.router 是 protected_router 的向后兼容别名，跳过以避免重复注册
    ("backend.src.apps.system.api.cache", "router"),
    # easyxt 子路由已通过 easyxt.__init__.router.include_router 注册，不要重复注册
    ("backend.src.apps.system.api.easyxt", "analysis_router"),
    ("backend.src.apps.system.api.easyxt", "derivatives_router"),
    ("backend.src.apps.system.api.easyxt", "financial_router"),
    ("backend.src.apps.system.api.easyxt", "market_router"),
    ("backend.src.apps.system.api.easyxt", "paper_router"),
    ("backend.src.apps.system.api.easyxt", "trade_router"),
    # cattle_global 子 router 已通过主 router.include_router 注册，避免重复注册到 /
    ("backend.src.apps.crawler.cattle_global.api.router", "cold_storage_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "ers_feed_grains_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "ers_livestock_outlook_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "nass_cattle_inventory_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "us_drought_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "usda_market_price_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "cost_benefit_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "mars_market_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "wasde_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "ams_lmr_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "shipping_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "shipping_excel_router"),
    # 有 prefix 的子 router 也被重复注册，一并跳过（它们不会抢 /，但会造成路由重复）
    ("backend.src.apps.crawler.cattle_global.api.router", "balance_sheet_admin_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "balance_sheet_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "china_beef_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "climate_extra_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "sample_usa_nass_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "sample_europe_meat_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "sample_australia_mla_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "sample_uruguay_dressing_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "usa_inventory_clean_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "fao_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "grace_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "secex_router"),
    ("backend.src.apps.crawler.cattle_global.api.router", "agridata_extra_router"),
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
    "backtest": "Quant",
    "business": "Business",
    "code_generator": "CodeGen",
    "crawler": "Crawler",
    "crm": "CRM",
    "dashboard": "Dashboard",
    "datacenter": "Datacenter",
    "iam": "IAM",
    "market_data": "MarketData",
    "market_insight": "Market",  # 迁入 DDD api 层后保持原 Market 域标签不变
    "monitor": "Monitor",
    "strategies": "Strategies",
    "trading": "Trading",
    "macro_analysis": "MacroAnalysis",
    "futures_discount": "FuturesDiscount",
    "ollama": "Ollama",
    "llm_settings": "LLMSettings",
    "workflow": "Workflow",
    "shipping": "Shipping",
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

# 装配期统计（ADR-042 / F01-F02）：让"静默降级"变成可查询的状态。
# 进程内累加即可 —— 装配只发生在启动时一次。
_ASSEMBLY_STATS: dict = {"imported": [], "failed": [], "stale": [], "source": None}
# 本次装配的 router 来源：'manifest'（I04 主路径）或 'import-scan(fallback)'（manifest 不可用）。
_ASSEMBLY_SOURCE: str | None = None


def strict_boot_enabled() -> bool:
    """装配失败时是否中止启动（ADR-042 / F03）。

    默认 **False**（保持现状行为，避免突然让本项目起不来）。

    在什么情况下应该翻成 True：跨 app 引用的 manifest 化（ADR-043）落地后 ——
    那时"期望挂载哪些 app"有了权威清单，装配失败就是真故障。

    ⚠️ 现状为什么危险：「路由导入失败 → 只记一行 warning → 进程照起 → /health 仍 200」
    意味着**某个功能整体消失**与**一切正常**在探针层面完全等价，用户会先于监控发现。
    翻默认值前先确认：① /ready 的 routers 统计已在被观察（F02 已就绪）；
    ② 连续 ≥7 天 `router_import_failures_total` = 0（F04 的观察期）。
    """
    return os.environ.get("STRICT_BOOT", "").strip().lower() in ("1", "true", "yes")


def _record_import_failure(module_name: str, kind: str, detail: str | None = None) -> None:
    bucket = "stale" if kind == "stale" else "failed"
    _ASSEMBLY_STATS[bucket].append({"module": module_name, "kind": kind, "detail": detail})
    try:
        from backend.src.shared.core.metrics import record_router_import_failure

        record_router_import_failure(module_name, kind)
    except Exception:  # pragma: no cover - 指标不可用不得影响装配
        logger.debug("[RouterRegistry] 指标记录失败: %s", module_name)


def _mark_imported(module_name: str) -> None:
    _ASSEMBLY_STATS["imported"].append(module_name)


def get_assembly_stats() -> dict:
    """返回本次装配的导入统计，供 /ready 与自检脚本使用。

    ``expected`` = 声明清单中的模块总数；``imported`` 为实际导入成功数。
    当 ``failed`` 非空（即真异常，非"模块已不存在"的历史残留）时，
    说明有路由静默消失了。
    """
    failed = _ASSEMBLY_STATS["failed"]
    stale = _ASSEMBLY_STATS["stale"]
    imported = _ASSEMBLY_STATS["imported"]
    return {
        "imported": len(imported),
        "failed": len(failed),
        "stale": len(stale),
        "expected": len(imported) + len(failed),
        "failed_modules": [f["module"] for f in failed][:20],
        "stale_modules": [s["module"] for s in stale][:20],
        "source": _ASSEMBLY_SOURCE,
    }


def _discover_routers_in_module(
    module_name: str, override_map: dict | None = None
) -> list[tuple[str, APIRouter, dict | None]]:
    """从模块中发现所有 APIRouter 实例。

    优先级：
      1. 模块级 __router_meta__ dict（声明式配置，推荐）
      2. override_map（manifest 驱动或 _ROUTER_OVERRIDES 硬编码回退，逐步淘汰）

    Args:
        module_name: 模块 dotted 名
        override_map: {(module, router_var): {"prefix","domain"}} 覆盖表。
            不传则用 _ROUTER_OVERRIDES（import-scan 兜底路径），以兼容既有测试。

    Returns:
        list of (router_var_name, router_instance, meta_or_None)
        meta dict 格式: {"domain": str, "prefix": str | None, "tags": list[str] | None}
    """
    if override_map is None:
        override_map = _ROUTER_OVERRIDES
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError:
        # 显式声明的模块已不存在（应用被移除后残留配置）：降级为 WARNING，
        # 避免每次启动刷 ERROR 堆栈；其余 import 异常仍按 ERROR 处理。
        #
        # ADR-042（F01）：静默降级必须**可见**。此前只写一行 warning，/health 仍 200，
        # 于是"功能消失"看起来跟"一切正常"一样。现在同时计数 + 记进装配统计，
        # 由 /ready 与 /metrics 暴露。行为不变（仍然不阻断启动）——阻断是 F03/F04。
        logger.warning("[RouterRegistry] Module not found (stale registration?): %s", module_name)
        _record_import_failure(module_name, "stale")
        return []
    except Exception as exc:
        logger.error("[RouterRegistry] Failed to import %s: %s", module_name, exc, exc_info=True)
        _record_import_failure(module_name, "error", str(exc))
        # ADR-042（F03）：STRICT_BOOT=1 时真导入失败即中止启动。
        # 默认关闭，因为当前"期望挂载哪些 app"还没有权威清单（manifest 化见 ADR-043），
        # 贸然阻断会让一个无关 app 的异常拖垮全站。
        if strict_boot_enabled():
            raise RuntimeError(f"[RouterRegistry] STRICT_BOOT=1：路由模块 {module_name} 导入失败，装配中止") from exc
        return []

    _mark_imported(module_name)

    # 读取模块级 __router_meta__（优先级最高）
    _meta: dict[str, dict] = getattr(module, "__router_meta__", None) or {}

    routers: list[tuple[str, APIRouter, dict | None]] = []
    for attr_name in dir(module):
        if attr_name.startswith("_"):
            continue
        obj = getattr(module, attr_name, None)
        if not isinstance(obj, APIRouter):
            continue

        # 检查是否跳过
        if (module_name, attr_name) in _SKIP_ROUTERS:
            continue

        # 元信息优先级: __router_meta__ > override_map（manifest 或 _ROUTER_OVERRIDES）
        meta = _meta.get(attr_name) or override_map.get((module_name, attr_name))
        routers.append((attr_name, obj, meta))

    return routers


# ── 可选 Realtime 路由 ───────────────────────────────────────────────────────

_ENABLES_MOCK_REALTIME = os.getenv("ENABLE_MOCK_REALTIME", "false").lower() == "true"


# ── 路由注册 ─────────────────────────────────────────────────────────────────


# ── Manifest 驱动装配（I04，2026-09-26）────────────────────────────────────────
#
# 前置（I01–I03 已验证 diff=0）：每个 app 的 app.yaml 为"反向生成自旧 import-scan 表"的
# 真 manifest。I04 把装配器从"import 扫描硬编码表"切到"读 manifest 真扫描"——
# 优先 manifest；manifest 缺失/解析失败 → 回退 import-scan（保证中断安全）。
#
# 薄适配层：manifest 的 routers[].module 决定扫哪些模块、routers[].overrides[] 决定每个
# router var 的 prefix/domain；_SKIP_ROUTERS（模块内子 router 去重）不在 manifest 里，
# 仍由本模块内部保留（不改 generate/verify 产物格式）。


class ManifestUnavailable(Exception):
    """manifest 不可用（缺失/解析失败/空）→ register_routers 应回退 import-scan。"""


def load_manifest_assembly() -> tuple[list[str], dict[tuple[str, str], dict[str, str]]]:
    """读取所有 app.yaml，返回装配所需的 (有序 module 列表, 覆盖表)。

    只读磁盘、不 import 任何业务模块（零副作用、毫秒级）。任一 app.yaml 缺失或
    解析失败 → 抛 ManifestUnavailable，由 register_routers 回退 import-scan。
    _root.yaml 的 skip_global 与本装配无关（那些模块本就不扫），忽略。

    Returns:
        modules: 按 app.yaml 字母序排好的 router 模块 dotted 名列表（manifest 真扫描顺序）
        override_map: {(module, router_var): {"prefix": str, "domain": str}}
    """
    apps_dir = BACKEND_SRC_DIR / "apps"
    yaml_files = sorted(apps_dir.glob("*/app.yaml"))
    if not yaml_files:
        raise ManifestUnavailable(f"未找到任何 app.yaml（扫描目录：{apps_dir}）")

    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - 依赖缺失极罕见
        raise ManifestUnavailable(f"PyYAML 不可用：{exc}") from exc

    modules: list[str] = []
    seen: set[str] = set()
    override_map: dict[tuple[str, str], dict[str, str]] = {}
    bad: list[str] = []

    for p in yaml_files:
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            bad.append(f"{p.name}: {exc}")
            continue
        for r in data.get("routers") or []:
            if isinstance(r, dict):
                module = r.get("module")
            elif isinstance(r, str):
                module = r
            else:
                module = None
            if not module or not isinstance(module, str):
                continue
            if module not in seen:
                modules.append(module)
                seen.add(module)
            if isinstance(r, dict):
                for ov in r.get("overrides") or []:
                    if not isinstance(ov, dict) or not ov.get("router"):
                        continue
                    cfg: dict[str, str] = {}
                    if ov.get("prefix"):
                        cfg["prefix"] = ov["prefix"]
                    if ov.get("domain"):
                        cfg["domain"] = ov["domain"]
                    override_map[(module, ov["router"])] = cfg

    if bad:
        raise ManifestUnavailable(f"{len(bad)} 个 app.yaml 解析失败：" + "; ".join(bad[:5]))
    if not modules:
        raise ManifestUnavailable("所有 app.yaml 均未声明任何 router 模块")

    return modules, override_map


def _register_modules(
    app: FastAPI, modules: list[str], override_map: dict
) -> tuple[int, dict[str, list[tuple[str, Any]]]]:
    """注册给定 module 列表中的 router（manifest 与 import-scan 共用核心）。

    与旧 register_routers 的发现/去重/覆盖逻辑逐字一致：_discover_routers_in_module
    负责发现 + _SKIP_ROUTERS 去重 + meta/override 优先级；本函数只负责 include + 计数 + 日志。
    """
    registered_count = 0
    domain_groups: dict[str, list[tuple[str, Any]]] = {}  # domain -> [(var_name, router)]

    for module_name in modules:
        discovered = _discover_routers_in_module(module_name, override_map)
        for var_name, router_obj, meta in discovered:
            # 确定 domain（__router_meta__ 或 override_map 中的声明 > 路径推断）
            domain = meta.get("domain") if meta else None
            if not domain:
                domain = _infer_domain(module_name)

            # 注册路由
            external_prefix = meta.get("prefix") if meta else None
            router_has_prefix = bool(getattr(router_obj, "prefix", "") or "")
            if not router_has_prefix and external_prefix:
                app.include_router(router_obj, prefix=external_prefix)
            else:
                app.include_router(router_obj)

            # 记录
            domain_groups.setdefault(domain, []).append((var_name, router_obj))
            registered_count += 1

            actual_prefix = getattr(router_obj, "prefix", "") or external_prefix or ""
            logger.debug(
                "[RouterRegistry] Registered %s.%s → %s (prefix=%s, meta=%s)",
                module_name.split(".")[-1],
                var_name,
                domain,
                actual_prefix,
                "declarative" if meta and meta.get("domain") else "inferred",
            )

    return registered_count, domain_groups


def _register_via_import_scan(app: FastAPI) -> tuple[int, dict[str, list[tuple[str, Any]]], int]:
    """import-scan 兜底路径：扫旧硬编码表 _DDD_ROUTER_MODULES + _LEGACY_ROUTER_MODULES。"""
    global _ASSEMBLY_SOURCE
    modules = list(_LEGACY_ROUTER_MODULES) + list(_DDD_ROUTER_MODULES)
    registered_count, domain_groups = _register_modules(app, modules, dict(_ROUTER_OVERRIDES))
    _ASSEMBLY_SOURCE = "import-scan(fallback)"
    _ASSEMBLY_STATS["source"] = _ASSEMBLY_SOURCE
    return registered_count, domain_groups, len(modules)


def _register_via_manifest(app: FastAPI) -> tuple[int, dict[str, list[tuple[str, Any]]], int]:
    """manifest 主路径：读 apps/*/app.yaml 真扫描装配。"""
    global _ASSEMBLY_SOURCE
    modules, override_map = load_manifest_assembly()
    registered_count, domain_groups = _register_modules(app, modules, override_map)
    _ASSEMBLY_SOURCE = "manifest"
    _ASSEMBLY_STATS["source"] = _ASSEMBLY_SOURCE
    return registered_count, domain_groups, len(modules)


def register_routers(app: FastAPI) -> None:
    """注册所有路由到 FastAPI 应用。

    I04（2026-09-26）：优先从 manifest（apps/*/app.yaml）装配；manifest 缺失/解析失败时
    回退 import-scan（旧硬编码表）并打印明确 WARNING —— 保证中断安全
    （manifest 丢了也不至于路由全空）。两条路径共用 _discover_routers_in_module，
    注册结果逐一对等（verify_manifest 已证 diff=0；i04 对拍脚本复验）。
    """

    try:
        registered_count, domain_groups, n_modules = _register_via_manifest(app)
        source = "manifest"
    except ManifestUnavailable as exc:
        logger.warning("[RouterRegistry] manifest 不可用（%s），回退 import-scan 装配（中断安全）", exc)
        registered_count, domain_groups, n_modules = _register_via_import_scan(app)
        source = "import-scan(fallback)"

    # 注册可选的 Realtime 路由（env 条件，与装配源无关，仍按旧逻辑懒加载）
    if _ENABLES_MOCK_REALTIME:
        try:
            from backend.src.apps.market_data.api.realtime_controller import (
                router as realtime_router,
            )

            app.include_router(realtime_router)
            registered_count += 1
            domain_groups.setdefault("MarketData", []).append(("realtime_router", realtime_router))
            _mark_imported("backend.src.apps.market_data.api.realtime_controller")
        except Exception as exc:
            logger.warning("[RouterRegistry] Failed to register realtime_router: %s", exc)

    logger.info(
        "[RouterRegistry] Registered %d routers from %d modules (%d domains) with API version %s [source=%s]",
        registered_count,
        n_modules,
        len(domain_groups),
        API_VERSION,
        source,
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
