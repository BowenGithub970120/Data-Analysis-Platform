"""业务爬虫能力门面（ADR-016「Service 聚合层」豁免）。

crawler 域需要编排/消费 business_crawler（独立 engine app，牛小号/肉交所/必孚/
小程序等）的调度器、配置、统计与登录能力。按 ADR-016 将这类 *跨 app* 聚合收敛到
backend/services/ 聚合层，crawler 只依赖本门面、不再静态 import business_crawler，
从而消除 crawler ↔ business_crawler 循环依赖（依赖方向单向化：business_crawler → crawler）。

惰性加载说明：各能力符号经 PEP 562 ``__getattr__`` 按需解析，与 crawler 原函数内
延迟 import 语义一致——避免启动时强制 playwright/selenium/qrcode 等外部/可选依赖。
仅 miniapp 的 eager import 保留在顶层，用于触发所有小程序爬虫注册（副作用）。
"""

from backend.src.apps.business_crawler.infrastructure.crawlers import (
    miniapp,  # noqa: F401 - eager import 触发所有小程序爬虫注册（副作用）
)

# 符号 -> 所在子模块（惰性解析，保持与原延迟 import 一致的按需加载）
_LAZY_SYMBOLS = {
    # 调度器
    "crawler_scheduler": "backend.src.apps.business_crawler.application.scheduler",
    # 配置
    "load_config": "backend.src.apps.business_crawler.infrastructure.config",
    "save_config": "backend.src.apps.business_crawler.infrastructure.config",
    "MARKET_PRICES_DB": "backend.src.apps.business_crawler.infrastructure.config",
    "ROUJIAOSUO_DB": "backend.src.apps.business_crawler.infrastructure.config",
    "WECHAT_OA_DB": "backend.src.apps.business_crawler.infrastructure.config",
    # 具体爬虫类
    "BeefToChinaCrawler": "backend.src.apps.business_crawler.infrastructure.crawlers.beeftochina.crawler",
    "RoujiaosuoCrawler": "backend.src.apps.business_crawler.infrastructure.crawlers.roujiaosuo.crawler",
    # 小程序注册表
    "snapshot_registry": "backend.src.apps.business_crawler.infrastructure.crawlers.miniapp.base_crawler",
    "snapshot_registry_items": "backend.src.apps.business_crawler.infrastructure.crawlers.miniapp.base_crawler",
    # 登录能力
    "MooketMacroAuthError": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_macro_data",
    "start_qrcode_background": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_login",
    # 认证统一出口（2026-10-19：所有登录路径经 save_auth 落盘 + 完整集校验）
    "save_auth": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth",
    "load_auth": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth",
    "inject_auth": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth",
    # 扫码登录的 stealth 上下文初始化（2026-10-19 修复断链：此前 facade 无此符号，
    # services.py 的 DOM 监听/扫码路径 import 即 AttributeError，主路径全瘫）
    "init_stealth_browser_context": "backend.src.apps.business_crawler.infrastructure.stealth_utils",
    "init_stealth_browser_context_sync": "backend.src.apps.business_crawler.infrastructure.stealth_utils",
    # SMS 验证码登录 session 机制（2026-10-19 接线：create→complete 闭环）
    "MooketCrawler": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_crawler",
    "mooket_login_session_manager": "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_login_session",
}

# 可用属性名来源单一化（_LAZY_SYMBOLS）：惰性符号经 PEP 562 __getattr__ 解析，
# 不以字面 __all__ 罗列，避免 ruff F822（未被访问的惰性符号在模块层无定义）。
__all__ = list(_LAZY_SYMBOLS)


def __getattr__(name):
    """惰性解析。

    刻意**不**把结果写回 ``globals()``：一旦缓存，测试用 monkeypatch 替换源模块
    属性后，经由本门面取到的仍是缓存里的旧对象，补丁静默失效
    （2026-09-23 在 industry_news_facade 上已实际踩到，8 条用例挂红）。
    每次重新 import_module 的成本可忽略（sys.modules 命中）。
    """
    mod_path = _LAZY_SYMBOLS.get(name)
    if mod_path is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    mod = importlib.import_module(mod_path)
    return getattr(mod, name)


def __dir__():
    return sorted(set(globals()) | set(_LAZY_SYMBOLS))
