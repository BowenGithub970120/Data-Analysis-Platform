"""
数据库初始化模块
统一管理所有数据库的初始化逻辑
"""

import logging

logger = logging.getLogger(__name__)


def init_all_databases() -> None:
    """
    初始化所有数据库（SQLAlchemy ORM + 旧 SQLite）

    调用顺序：
    1. SQLAlchemy ORM 模型表
    2. 独立业务数据库
    3. 牛肉爬虫数据库
    """
    # SQLAlchemy ORM 模型表（统一在 unified.db）
    from backend.db import init_db as init_orm_db

    init_orm_db()

    # 独立业务数据库
    from backend.src.apps.backtest.infrastructure.break_even_service import init_db as init_break_even_db
    from backend.src.apps.market_data.infrastructure.dict_service import init_dict_db
    from backend.src.apps.monitor.infrastructure.logs_service import init_logs_db
    from backend.src.apps.backtest.infrastructure.profit_service import init_profit_db

    init_logs_db()
    init_dict_db()
    init_profit_db()
    init_break_even_db()

    # 牛肉爬虫数据库
    _init_beef_database()

    logger.warning("[OK] 数据库表初始化完成")


def _init_beef_database() -> None:
    """初始化牛肉爬虫数据库（可选，失败不影响主流程）"""
    try:
        import beef_crawler.database as beef_db

        beef_db.init_db()
        beef_db.init_spider_schedules()
        beef_db.finish_crawl_progress()
        logger.warning("[OK] 牛肉爬虫数据库初始化完成")
    except Exception as e:
        logger.warning(f"牛肉爬虫数据库初始化失败（可跳过）: {e}")
