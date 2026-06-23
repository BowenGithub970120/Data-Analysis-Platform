"""
beef_crawler SQLAlchemy ORM 模型定义
=====================================

ADR-001: 将 beef_crawler 从裸 sqlite3 迁移到 SQLAlchemy ORM。
所有表模型在此定义，由 Alembic 统一管理迁移。

原有裸 sqlite3.connect() 调用由 session.py 的 get_session() 替换。
"""

from datetime import datetime

from sqlalchemy import Column, Index, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


# ═══════════════════════════════════════════════════════════════
# 文章域
# ═══════════════════════════════════════════════════════════════


class Article(Base):
    """文章主表"""

    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String, nullable=False)
    url = Column(String, unique=True, nullable=False)
    url_hash = Column(String, unique=True, nullable=False)
    source = Column(String, default="")
    category = Column(String, default="新闻")
    summary = Column(Text, default="")
    publish_time = Column(String, default="")
    crawl_time = Column(String, default="")
    product_type = Column(String, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    images_dir = Column(String, default="")
    pdf_urls = Column(Text, nullable=True)
    pdf_count = Column(Integer, default=0)
    file_urls = Column(Text, nullable=True)
    file_info = Column(Text, nullable=True)
    content = Column(Text, default="")
    content_fetched_at = Column(String, default="")

    __table_args__ = (
        Index("idx_source", "source"),
        Index("idx_category", "category"),
        Index("idx_publish_time", "publish_time"),
        Index("idx_crawl_time", "crawl_time"),
        Index("idx_cat_pub", "category", "publish_time"),
        Index("idx_src_pub", "source", "publish_time"),
    )


class ArticleArchive(Base):
    """文章归档表"""

    __tablename__ = "articles_archive"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    url = Column(String, unique=True, nullable=False)
    url_hash = Column(String, unique=True, nullable=False)
    source = Column(String, default="")
    category = Column(String, default="")
    summary = Column(Text, default="")
    publish_time = Column(String, default="")
    crawl_time = Column(String, default="")
    product_type = Column(String, default="")
    created_at = Column(String, default="")
    archived_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    __table_args__ = (
        Index("idx_arc_source", "source"),
        Index("idx_arc_pub", "publish_time"),
    )


# ═══════════════════════════════════════════════════════════════
# 系统配置域
# ═══════════════════════════════════════════════════════════════


class DBMeta(Base):
    """数据库元数据版本表（替代 system_db 的手动版本管理）"""

    __tablename__ = "db_meta"

    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)


class SchedulerConfig(Base):
    """爬虫调度配置（单行表，id=1）"""

    __tablename__ = "scheduler_config"

    id = Column(Integer, primary_key=True)
    enabled = Column(Integer, default=0)
    interval_hours = Column(Integer, default=6)
    global_limit = Column(Integer, default=30)
    per_spider_limits = Column(Text, default="{}")
    show_limit_settings = Column(Integer, default=0)
    show_spider_schedules = Column(Integer, default=0)
    proxy_enabled = Column(Integer, default=0)
    proxy_url = Column(String, default="")
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class CrawlLog(Base):
    """爬虫执行日志"""

    __tablename__ = "crawl_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    started_at = Column(String, default="")
    ended_at = Column(String, default="")
    status = Column(String, default="")
    total_new = Column(Integer, default=0)
    detail = Column(Text, default="")


class SpiderSchedule(Base):
    """爬虫定时配置"""

    __tablename__ = "spider_schedule"

    id = Column(Integer, primary_key=True, autoincrement=True)
    spider_name = Column(String, unique=True, nullable=False)
    spider_title = Column(String, nullable=False)
    enabled = Column(Integer, default=1)
    interval_hours = Column(Integer, default=6)
    last_run_time = Column(String, default="")
    next_run_time = Column(String, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class CrawlProgress(Base):
    """爬取进度（单行表，id=1）"""

    __tablename__ = "crawl_progress"

    id = Column(Integer, primary_key=True)
    running = Column(Integer, default=0)
    current_spider = Column(String, default="")
    total_spiders = Column(Integer, default=0)
    completed_spiders = Column(Integer, default=0)
    spider_progress = Column(Text, default="{}")
    start_time = Column(String, default="")
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class SpiderCrawlState(Base):
    """爬虫增量抓取状态"""

    __tablename__ = "spider_crawl_state"

    spider_name = Column(String, primary_key=True)
    last_crawl_time = Column(String, default="")
    last_article_date = Column(String, default="")
    total_articles = Column(Integer, default=0)
    new_articles = Column(Integer, default=0)
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════
# 微信域
# ═══════════════════════════════════════════════════════════════


class WechatAccount(Base):
    """微信公众号账号"""

    __tablename__ = "wechat_accounts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_name = Column(String, nullable=False)
    account_id = Column(String, default="")
    enabled = Column(Integer, default=1)
    last_crawl_time = Column(String, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class WechatConfig(Base):
    """微信抓取配置（单行表，id=1）"""

    __tablename__ = "wechat_config"

    id = Column(Integer, primary_key=True)
    cookie = Column(Text, default="")
    token = Column(String, default="")
    appmsg_token = Column(String, default="")
    fakeid = Column(String, default="")
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════
# 监控域
# ═══════════════════════════════════════════════════════════════


class MonitorEnterprise(Base):
    """监控企业"""

    __tablename__ = "monitor_enterprises"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    status = Column(String, default="active")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorEnterpriseNew(Base):
    """监控企业（新版）"""

    __tablename__ = "monitor_enterprises_new"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    url = Column(String, default="")
    status = Column(String, default="active")
    last_checked = Column(String, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorChangeRecord(Base):
    """监控变更记录"""

    __tablename__ = "monitor_change_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    enterprise_id = Column(Integer, nullable=False)
    change_type = Column(String, default="")
    old_value = Column(Text, default="")
    new_value = Column(Text, default="")
    detected_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorScheduleConfig(Base):
    """监控定时配置（单行表，id=1）"""

    __tablename__ = "monitor_schedule_config"

    id = Column(Integer, primary_key=True)
    enabled = Column(Integer, default=0)
    interval_hours = Column(Integer, default=24)
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorProgress(Base):
    """监控进度（单行表，id=1）"""

    __tablename__ = "monitor_progress"

    id = Column(Integer, primary_key=True)
    running = Column(Integer, default=0)
    current_enterprise = Column(String, default="")
    total_enterprises = Column(Integer, default=0)
    completed_enterprises = Column(Integer, default=0)
    progress_data = Column(Text, default="{}")
    start_time = Column(String, default="")
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════
# 过滤器域
# ═══════════════════════════════════════════════════════════════


class SpiderFilterConfig(Base):
    """爬虫过滤器配置"""

    __tablename__ = "spider_filter_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    spider_name = Column(String, unique=True, nullable=False)
    keywords_include = Column(Text, default="")
    keywords_exclude = Column(Text, default="")
    enabled = Column(Integer, default=1)
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class KeywordGroup(Base):
    """关键词分组"""

    __tablename__ = "keyword_groups"

    id = Column(Integer, primary_key=True, autoincrement=True)
    group_name = Column(String, nullable=False)
    keywords = Column(Text, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════
# 统一导出
# ═══════════════════════════════════════════════════════════════

__all__ = [
    "Base",
    "Article",
    "ArticleArchive",
    "DBMeta",
    "SchedulerConfig",
    "CrawlLog",
    "SpiderSchedule",
    "CrawlProgress",
    "SpiderCrawlState",
    "WechatAccount",
    "WechatConfig",
    "MonitorEnterprise",
    "MonitorEnterpriseNew",
    "MonitorChangeRecord",
    "MonitorScheduleConfig",
    "MonitorProgress",
    "SpiderFilterConfig",
    "KeywordGroup",
]
