"""
SQLite 数据库管理 - 统一入口（向后兼容）

本文件已重构为模块化结构：
- backend/db_modules/article_db.py  - 文章数据
- backend/db_modules/wechat_db.py  - 微信公众号
- backend/db_modules/monitor_db.py - 海关监听数据
- backend/db_modules/system_db.py   - 系统配置

建议使用新的模块化方式导入：
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules import article_db, wechat_db, monitor_db, system_db
或者直接导入具体函数：
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.article_db import query_articles
"""

# ─────────────────────────────────────────────
# 导入各模块函数（统一导出，保持向后兼容）
# _stats_cache 只在 db_modules/__init__.py 中维护，此处不重复定义。
# ─────────────────────────────────────────────
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules import (
    _STATS_CACHE_TTL,  # noqa: F401
    # 暴露缓存变量供 article_scheduler 使用（清缓存用）
    _stats_cache,  # noqa: F401  — 实际是 db_modules.__init__ 中的对象
    _stats_cache_time,  # noqa: F401
    get_conn,
    get_url_hash,
    init_db,
    invalidate_stats_cache,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.article_db import (
    archive_old_articles,
    batch_delete_articles,
    delete_article,
    get_all_sources,
    get_filter_options,
    get_stats,
    insert_article,
    query_articles,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db import (
    create_group,
    delete_group,
    get_all_groups,
    get_all_spider_configs,
    get_group,
    get_spider_config,
    load_filter_rules,
    update_group,
    update_spider_config,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
    add_monitor_change_record,
    clear_monitor_enterprises_by_source,
    detect_monitor_changes,
    get_all_monitor_enterprises,
    get_monitor_change_records,
    get_monitor_enterprises,
    get_monitor_filter_options,
    get_monitor_progress,
    get_monitor_schedule_config,
    init_monitor_db,
    insert_monitor_enterprise,
    reset_monitor_progress,
    save_monitor_schedule_config,
    update_monitor_progress,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.system_db import (
    add_crawl_log,
    finish_crawl_progress,
    get_all_spider_crawl_states,
    get_crawl_logs,
    get_crawl_progress,
    get_spider_crawl_state,
    get_spider_schedule,
    get_spider_schedules,
    init_crawl_progress,
    init_spider_schedules,
    reset_crawl_progress,
    update_crawl_progress_finish_spider,
    update_crawl_progress_start_spider,
    update_spider_crawl_state,
    update_spider_run_time,
    update_spider_schedule,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.system_db import (
    get_scheduler_config as _get_scheduler_config,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.system_db import (
    save_scheduler_config as _save_scheduler_config,
)
from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.wechat_db import (
    add_wechat_account,
    delete_wechat_account,
    get_enabled_wechat_accounts,
    get_wechat_accounts,
    get_wechat_config,
    save_wechat_config,
    update_wechat_account_enabled,
)

# ─────────────────────────────────────────────
# 向后兼容包装函数
# ─────────────────────────────────────────────


def get_scheduler_config() -> dict:
    """获取定时配置（兼容旧版本返回格式）"""
    result = _get_scheduler_config()
    result.setdefault("global_limit", 10)
    result.setdefault("per_spider_limits", {})
    return result


def save_scheduler_config(
    enabled: bool,
    interval_hours: int,
    global_limit: int = 10,
    per_spider_limits: dict = None,
    show_limit_settings: bool = False,
    show_spider_schedules: bool = False,
    proxy_enabled: bool = False,
    proxy_url: str = "",
):
    """保存定时配置"""
    if per_spider_limits is None:
        per_spider_limits = {}
    return _save_scheduler_config(
        enabled,
        interval_hours,
        global_limit,
        per_spider_limits,
        show_limit_settings,
        show_spider_schedules,
        proxy_enabled,
        proxy_url,
    )


# 兼容旧的导入方式
__all__ = [
    # 基础
    "get_conn",
    "get_url_hash",
    "init_db",
    "invalidate_stats_cache",
    # 文章
    "insert_article",
    "query_articles",
    "get_all_sources",
    "get_filter_options",
    "get_stats",
    "archive_old_articles",
    "delete_article",
    "batch_delete_articles",
    # 微信
    "get_wechat_config",
    "save_wechat_config",
    "get_wechat_accounts",
    "add_wechat_account",
    "delete_wechat_account",
    "update_wechat_account_enabled",
    "get_enabled_wechat_accounts",
    # 监听
    "init_monitor_db",
    "get_monitor_schedule_config",
    "save_monitor_schedule_config",
    "insert_monitor_enterprise",
    "get_monitor_enterprises",
    "get_all_monitor_enterprises",
    "get_monitor_filter_options",
    "clear_monitor_enterprises_by_source",
    "detect_monitor_changes",
    "add_monitor_change_record",
    "get_monitor_change_records",
    "get_monitor_progress",
    "update_monitor_progress",
    "reset_monitor_progress",
    # 系统
    "get_scheduler_config",
    "save_scheduler_config",
    "add_crawl_log",
    "get_crawl_logs",
    "get_spider_schedules",
    "get_spider_schedule",
    "update_spider_schedule",
    "update_spider_run_time",
    "init_spider_schedules",
    "init_crawl_progress",
    "update_crawl_progress_start_spider",
    "update_crawl_progress_finish_spider",
    "finish_crawl_progress",
    "get_crawl_progress",
    "reset_crawl_progress",
    "get_spider_crawl_state",
    "update_spider_crawl_state",
    "get_all_spider_crawl_states",
    # 过滤
    "get_all_groups",
    "get_group",
    "create_group",
    "update_group",
    "delete_group",
    "get_all_spider_configs",
    "get_spider_config",
    "update_spider_config",
    "load_filter_rules",
]
