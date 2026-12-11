"""行业新闻爬虫能力门面 —— 与 business_crawler_facade 同款（ADR-016 聚合层）。

目标模块：``backend.src.apps.industry_news_crawler``（历史名 ``beef_crawler``，
2026-12 因命名歧义与 beeftochina 彻底分离后改为现名）。

注意：industry_news_crawler 是 Scrapy 框架下 25 个 ``*ScrapySpider`` 组成的**行业新闻爬虫**，
与 business_crawler 下的 beeftochina（必孚爬虫，目标站 beeftochina.com.cn）是两个
完全独立的采集子系统。后者由 business_crawler 负责，本门面只管 industry_news_crawler。

背景（2026-09-23 修复，2026-12 改名）
---------------------------------------
Beef 域的 HTTP 层在 2026-09-22 迁入 ``market_data/api/beef/``（ADR-032 路径），
但实现仍留在 ``industry_news_crawler``，于是 ``market_data`` 出现了 **37 条直插
``industry_news_crawler.db_modules.*`` / ``schedulers`` / ``spider_registry`` 的导入**，
一度成为全系统规模最大、性质最差的耦合边：一个业务上下文直接读写另一个业务
上下文的持久层——industry_news_crawler 改任何表结构，market_data 就炸。

决策
----
沿用仓库既有、已被验证的 ADR-016「Service 聚合层」模式（见
``backend/services/business_crawler_facade.py``），把跨 app 调用收敛到本门面：

* market_data / crawler 只依赖本门面，不再静态 import industry_news_crawler 内部模块
* 依赖方向单向化：``market_data → services``（聚合层），``industry_news_crawler`` 保持独立
* 各符号经 PEP 562 ``__getattr__`` 惰性解析，**与原函数内延迟 import 语义完全一致**，
  不会在启动时强制拉起 sqlite/scrapy/LLM 分类器等重依赖

**不做什么**：不引入新抽象层、不改 industry_news_crawler 内部结构、不改任何业务行为。
本门面只是把已有的深层 import 换成一个明确的发布接口（Published Language）。

用法
----
    from backend.services.industry_news_facade import get_all_groups, create_group
    from backend.services.industry_news_facade import industry_config as cfg
"""

from typing import Any

# 符号 -> 所在子模块（惰性解析，保持与原延迟 import 一致的按需加载）
_LAZY_SYMBOLS: dict[str, str] = {
    # ── 过滤规则持久层
    "get_all_groups": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db",
    "create_group": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db",
    "update_group": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db",
    "delete_group": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db",
    "get_all_spider_configs": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db",
    "update_spider_config": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db",
    # ── 监听进度持久层
    "get_monitor_progress": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db",
    "update_monitor_progress": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db",
    "reset_monitor_progress": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db",
    # ── 微信配置持久层
    "get_wechat_config": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db",
    "save_wechat_config": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db",
    "get_wechat_accounts": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db",
    "add_wechat_account": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db",
    "delete_wechat_account": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db",
    "update_wechat_account_enabled": "backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db",
    # ── AI 分类能力
    "get_engine_status": "backend.src.apps.industry_news_crawler.domain.services.ai_classifier",
    "classify_title": "backend.src.apps.industry_news_crawler.domain.services.ai_classifier",
    # ── 内容过滤（领域服务）
    "calc_relevance_for_spider": "backend.src.apps.industry_news_crawler.domain.services.processors.content_filter",
    "filter_article": "backend.src.apps.industry_news_crawler.domain.services.processors.content_filter",
    # ── 爬虫注册表 / 子进程运行器
    "ARTICLE_SPIDER_NAMES": "backend.src.apps.industry_news_crawler.application.spider_registry",
    "SPIDER_CLASS_PATHS": "backend.src.apps.industry_news_crawler.application.spider_registry",
    "_PROJECT_ROOT": "backend.src.apps.industry_news_crawler.infrastructure.spiders.runner",
    "_SINGLE_SPIDER_SCRIPT": "backend.src.apps.industry_news_crawler.infrastructure.spiders.runner",
    # ── 调度器
    "article_scheduler": "backend.src.apps.industry_news_crawler.application.scheduling",
}

# 需要以“模块整体”暴露的（调用方原本 import 的是模块而非符号）
_LAZY_MODULES: dict[str, str] = {
    "industry_config": "backend.src.apps.industry_news_crawler.infrastructure.config",
    "industry_database": "backend.src.apps.industry_news_crawler.infrastructure.persistence.database",
    "industry_translator": "backend.src.apps.industry_news_crawler.domain.services.translator",
}

__all__ = sorted(set(_LAZY_SYMBOLS) | set(_LAZY_MODULES))


def __getattr__(name: str) -> Any:
    if name in _LAZY_SYMBOLS:
        import importlib

        mod = importlib.import_module(_LAZY_SYMBOLS[name])
        value = getattr(mod, name)
    elif name in _LAZY_MODULES:
        import importlib

        value = importlib.import_module(_LAZY_MODULES[name])
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    # 刻意不做 globals() 缓存：原代码是「函数内延迟 import」，每次调用都取当前属性。
    # 缓存会让 monkeypatch（测试替身/运行期替换）在首次解析后失效——test_routers_beef_boost
    # 曾因此 8 条用例失败。importlib.import_module 命中 sys.modules，开销可忽略。
    return value


def __dir__():
    return sorted(set(globals()) | set(_LAZY_SYMBOLS) | set(_LAZY_MODULES))
