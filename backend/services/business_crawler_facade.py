"""业务爬虫能力门面（ADR-016「Service 聚合层」豁免）。

crawler 域需要编排/消费 business_crawler（独立 engine app，牛小号/肉交所/必孚/
小程序等）的调度器、配置、统计与登录能力。按 ADR-016 将这类 *跨 app* 聚合收敛到
backend/services/ 聚合层，crawler 只依赖本门面、不再静态 import business_crawler，
从而消除 crawler ↔ business_crawler 循环依赖（依赖方向单向化：business_crawler → crawler）。

惰性加载说明：各能力符号经 PEP 562 ``__getattr__`` 按需解析，与 crawler 原函数内
延迟 import 语义一致——避免启动时强制 playwright/selenium/qrcode 等外部/可选依赖。
仅 miniapp 的 eager import 保留在顶层，用于触发所有小程序爬虫注册（副作用）。
"""

from backend.src.apps.business_crawler import miniapp  # noqa: F401 - eager import 触发所有爬虫注册

# 符号 -> 所在子模块（惰性解析，保持与原延迟 import 一致的按需加载）
_LAZY_SYMBOLS = {
    # 调度器
    "crawler_scheduler": "backend.src.apps.business_crawler.scheduler",
    # 配置
    "load_config": "backend.src.apps.business_crawler.config",
    "save_config": "backend.src.apps.business_crawler.config",
    "MARKET_PRICES_DB": "backend.src.apps.business_crawler.config",
    "ROUJIAOSUO_DB": "backend.src.apps.business_crawler.config",
    "WECHAT_OA_DB": "backend.src.apps.business_crawler.config",
    # 具体爬虫类
    "BeefToChinaCrawler": "backend.src.apps.business_crawler.beeftochina.crawler",
    "RoujiaosuoCrawler": "backend.src.apps.business_crawler.roujiaosuo.crawler",
    # 小程序注册表
    "snapshot_registry": "backend.src.apps.business_crawler.miniapp.base_crawler",
    "snapshot_registry_items": "backend.src.apps.business_crawler.miniapp.base_crawler",
    # 登录能力
    "MooketMacroAuthError": "backend.src.apps.business_crawler.mooket_macro_data",
    "start_qrcode_background": "backend.src.apps.business_crawler.mooket_login",
}

# 可用属性名来源单一化（_LAZY_SYMBOLS）：惰性符号经 PEP 562 __getattr__ 解析，
# 不以字面 __all__ 罗列，避免 ruff F822（未被访问的惰性符号在模块层无定义）。
__all__ = list(_LAZY_SYMBOLS)


def __getattr__(name):
    mod_path = _LAZY_SYMBOLS.get(name)
    if mod_path is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    mod = importlib.import_module(mod_path)
    value = getattr(mod, name)
    globals()[name] = value  # 解析后缓存，避免重复 import_module
    return value


def __dir__():
    return sorted(set(globals()) | set(_LAZY_SYMBOLS))
