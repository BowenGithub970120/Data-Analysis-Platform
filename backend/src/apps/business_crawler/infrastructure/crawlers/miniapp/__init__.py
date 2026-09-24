"""微信小程序爬虫模块 — 插件化架构

BaseMiniProgramCrawler 为抽象基类，每个小程序（酷快、XXX）为独立实现。
爬虫统一通过 CRAWLER_REGISTRY 注册，支持前端按 id 启停。
"""

from .base_crawler import CRAWLER_REGISTRY, BaseMiniProgramCrawler

__all__ = ["BaseMiniProgramCrawler", "CRAWLER_REGISTRY"]

# ── 启动期 eager import：自动发现并导入包内所有 *_crawler 模块 ──
# 子类在模块导入时通过 __init_subclass__ 自动注册到 CRAWLER_REGISTRY，
# 消除上层模块硬编码逐个 import 的脆弱性。
import importlib
import pkgutil

import backend.src.apps.business_crawler.infrastructure.crawlers.miniapp as _pkg

for _, _modname, _ in pkgutil.iter_modules(_pkg.__path__, prefix=_pkg.__name__ + "."):
    if _modname.endswith("_crawler") or "_crawler" in _modname:
        importlib.import_module(_modname)
