"""
industry_news_crawler SQLAlchemy ORM 模型定义
=====================================

ADR-001: 将 industry_news_crawler 从裸 sqlite3 迁移到 SQLAlchemy ORM。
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
    """微信公众号账号（列名与 migrations/crawler/beef_cattle_articles/0001_init.sql 对齐）"""

    __tablename__ = "wechat_accounts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    gh_id = Column(String, nullable=False)
    enabled = Column(Integer, default=1)
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class WechatConfig(Base):
    """微信抓取配置（单行表，id=1）"""

    __tablename__ = "wechat_config"

    id = Column(Integer, primary_key=True)
    cookie = Column(Text, default="")
    token = Column(String, default="")
    appmsg_token = Column(String, default="")
    fakeid = Column(String, default="")
    note = Column(Text, default="")
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════
# 监控域
# ═══════════════════════════════════════════════════════════════


class MonitorEnterprise(Base):
    """监控企业"""

    __tablename__ = "monitor_enterprises"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String, nullable=False)
    enterprise_name = Column(String, nullable=False)
    register_no = Column(String, default="")
    country = Column(String, default="")
    region = Column(String, default="")
    product_category = Column(String, default="")
    product_types = Column(Text, default="")
    status = Column(String, default="")
    note = Column(Text, default="")
    url = Column(String, default="")
    publish_time = Column(String, default="")
    crawl_time = Column(String, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorEnterpriseNew(Base):
    """监控企业（新版，init_monitor_db 迁移旧表时用此结构）"""

    __tablename__ = "monitor_enterprises_new"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String, nullable=False)
    enterprise_name = Column(String, nullable=False)
    register_no = Column(String, default="")
    country = Column(String, default="")
    region = Column(String, default="")
    product_category = Column(String, default="")
    product_types = Column(Text, default="")
    status = Column(String, default="")
    note = Column(Text, default="")
    url = Column(String, default="")
    publish_time = Column(String, default="")
    crawl_time = Column(String, default="")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorChangeRecord(Base):
    """监控变更记录"""

    __tablename__ = "monitor_change_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String, nullable=False)
    enterprise_name = Column(String, nullable=False)
    register_no = Column(String, default="")
    change_type = Column(String, nullable=False)
    old_status = Column(String, default="")
    new_status = Column(String, default="")
    detected_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorScheduleConfig(Base):
    """监控定时配置（单行表，id=1）

    支持 3 个独立数据源的独立调度配置：cifer / meat / suspended
    """

    __tablename__ = "monitor_schedule_config"

    id = Column(Integer, primary_key=True)
    enabled = Column(Integer, default=1)
    interval_hours = Column(String, default="24")  # REAL in SQL, stored as string
    cifer_interval_hours = Column(String, default="24")
    meat_interval_hours = Column(String, default="24")
    suspended_interval_hours = Column(String, default="24")
    cifer_enabled = Column(Integer, default=1)
    meat_enabled = Column(Integer, default=1)
    suspended_enabled = Column(Integer, default=1)
    cifer_categories = Column(Text, default='["0101"]')
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class MonitorProgress(Base):
    """监控进度（单行表，id=1）

    支持 3 个独立爬虫的进度追踪：cifer / meat / suspended
    """

    __tablename__ = "monitor_progress"

    id = Column(Integer, primary_key=True)
    # ── cifer 爬虫进度 ──
    cifer_running = Column(Integer, default=0)
    cifer_progress = Column(String, default="0")  # REAL in SQLite, but SQLAlchemy Float maps oddly
    cifer_current_page = Column(Integer, default=0)
    cifer_total_pages = Column(Integer, default=0)
    # ── meat 爬虫进度 ──
    meat_running = Column(Integer, default=0)
    meat_progress = Column(String, default="0")
    meat_current_page = Column(Integer, default=0)
    meat_total_pages = Column(Integer, default=0)
    # ── suspended 爬虫进度 ──
    suspended_running = Column(Integer, default=0)
    suspended_progress = Column(String, default="0")
    suspended_current_page = Column(Integer, default=0)
    suspended_total_pages = Column(Integer, default=0)
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════
# 过滤器域
# ═══════════════════════════════════════════════════════════════


class SpiderFilterConfig(Base):
    """爬虫过滤器配置"""

    __tablename__ = "spider_filter_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    spider_name = Column(String, unique=True, nullable=False)
    spider_title = Column(String, default="")
    enabled = Column(Integer, default=1)
    min_score = Column(Integer, default=1)
    group_ids = Column(Text, default="[]")
    created_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class KeywordGroup(Base):
    """关键词分组"""

    __tablename__ = "keyword_groups"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    keywords = Column(Text, default="")
    weight = Column(Integer, default=1)
    is_exclude = Column(Integer, default=0)
    enabled = Column(Integer, default=1)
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
