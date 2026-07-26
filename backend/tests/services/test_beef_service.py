"""beef_service 服务扩展测试

覆盖 backend/services/beef_service.py 中的 BeefService 方法。
使用内存 SQLite 数据库替代真实 beef_cattle.db，确保测试独立运行。
"""

import sqlite3
from datetime import datetime
from unittest.mock import MagicMock

import pytest

from backend.src.apps.market_data.infrastructure.beef_service import BeefService


@pytest.fixture
def db_path(tmp_path):
    """创建带表结构的临时 SQLite 数据库"""
    db_file = str(tmp_path / "test_beef.db")
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # articles 表
    c.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            url TEXT,
            source TEXT,
            category TEXT,
            summary TEXT,
            publish_time TEXT,
            crawl_time TEXT,
            product_type TEXT,
            created_at TEXT,
            is_junk INTEGER DEFAULT 0
        )
    """)

    # articles_fts 虚拟表（全文搜索）
    # NOTE: contentless_delete 是 SQLite 3.43+ 特性，测试环境可能为 3.39，
    #       所以降级为标准 content-less FTS5 表（功能等价，不影响查询）
    c.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts
        USING fts5(title, content='')
    """)

    # crawl_progress 表
    c.execute("""
        CREATE TABLE IF NOT EXISTS crawl_progress (
            id INTEGER PRIMARY KEY,
            running INTEGER,
            current_spider TEXT,
            total_spiders INTEGER,
            completed_spiders INTEGER,
            spider_progress TEXT,
            start_time TEXT,
            updated_at TEXT
        )
    """)

    # crawl_logs 表
    c.execute("""
        CREATE TABLE IF NOT EXISTS crawl_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT,
            ended_at TEXT,
            status TEXT,
            total_new INTEGER DEFAULT 0,
            detail TEXT
        )
    """)

    # monitor_enterprises 表
    c.execute("""
        CREATE TABLE IF NOT EXISTS monitor_enterprises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            enterprise_name TEXT,
            country TEXT,
            product_category TEXT,
            product_types TEXT,
            status TEXT,
            register_no TEXT,
            note TEXT
        )
    """)

    # monitor_schedule_config 表
    c.execute("""
        CREATE TABLE IF NOT EXISTS monitor_schedule_config (
            id INTEGER PRIMARY KEY,
            enabled INTEGER DEFAULT 1,
            interval_hours INTEGER DEFAULT 24,
            cifer_enabled INTEGER DEFAULT 1,
            cifer_interval_hours INTEGER DEFAULT 24,
            meat_enabled INTEGER DEFAULT 1,
            meat_interval_hours INTEGER DEFAULT 24,
            suspended_enabled INTEGER DEFAULT 1,
            suspended_interval_hours REAL DEFAULT 24,
            cifer_categories TEXT DEFAULT '["0101"]',
            updated_at TEXT
        )
    """)

    # monitor_change_records 表
    c.execute("""
        CREATE TABLE IF NOT EXISTS monitor_change_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            enterprise_name TEXT,
            register_no TEXT,
            status TEXT
        )
    """)

    conn.commit()
    conn.close()
    return db_file


@pytest.fixture
def svc(db_path):
    """使用临时数据库的 BeefService 实例"""
    return BeefService(db_path=db_path)


@pytest.fixture
def seeded_svc(svc, db_path):
    """预填充测试数据的 BeefService"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    articles = [
        ("牛肉价格走势分析", "http://a.com/1", "必孚", "市场", "摘要1", now, now, "牛肉", now),
        ("进口牛肉数据月报", "http://a.com/2", "肉交所", "数据", "摘要2", now, now, "进口", now),
        ("巴西牛肉出口增长", "http://a.com/3", "必孚", "市场", "摘要3", now, now, "牛肉", now),
    ]
    c.executemany(
        "INSERT INTO articles (title, url, source, category, summary, publish_time, crawl_time, product_type, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        articles,
    )

    # monitor_enterprises
    enterprises = [
        ("海关总署CIFER查询", "企业A", "巴西", "牛肉", "", "有效", "REG001", ""),
        ("输华肉类产品名单", "企业B", "阿根廷", "猪肉", "", "有效", "REG002", "备注1"),
    ]
    c.executemany(
        "INSERT INTO monitor_enterprises (source, enterprise_name, country, product_category, product_types, status, register_no, note) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        enterprises,
    )

    # monitor_schedule_config
    c.execute(
        "INSERT INTO monitor_schedule_config (id, enabled, interval_hours, cifer_enabled, cifer_interval_hours, meat_enabled, meat_interval_hours, updated_at) "
        "VALUES (1, 1, 24, 1, 24, 1, 24, ?)",
        (now,),
    )

    conn.commit()
    conn.close()
    return svc


# ── 工具方法测试 ──────────────────────────────────────────


class TestGetUrlHash:
    def test_deterministic(self):
        result1 = BeefService.get_url_hash("http://example.com")
        result2 = BeefService.get_url_hash("http://example.com")
        assert result1 == result2

    def test_length_32(self):
        result = BeefService.get_url_hash("http://example.com")
        assert len(result) == 32

    def test_different_urls_different_hashes(self):
        h1 = BeefService.get_url_hash("http://a.com")
        h2 = BeefService.get_url_hash("http://b.com")
        assert h1 != h2


class TestIsChinese:
    def test_chinese_text(self):
        assert BeefService.is_chinese("牛肉价格走势分析") is True

    def test_english_text(self):
        assert BeefService.is_chinese("beef price analysis") is False

    def test_mixed_text_mostly_chinese(self):
        """中文占比超过阈值的混合文本"""
        assert BeefService.is_chinese("牛肉价格走势分析报告") is True

    def test_mixed_text_mostly_english(self):
        """中文占比低于阈值的混合文本"""
        assert BeefService.is_chinese("牛肉beef price analysis") is False

    def test_empty_string(self):
        assert BeefService.is_chinese("") is False

    def test_custom_threshold(self):
        assert BeefService.is_chinese("牛肉beef", threshold=0.8) is False


# ── Articles 查询 ─────────────────────────────────────────


class TestQueryArticles:
    def test_empty_db(self, svc):
        result = svc.query_articles()
        assert result["total"] == 0
        assert result["items"] == []

    def test_query_with_data(self, seeded_svc):
        result = seeded_svc.query_articles()
        assert result["total"] == 3

    def test_filter_by_source(self, seeded_svc):
        result = seeded_svc.query_articles(source="必孚")
        assert result["total"] == 2

    def test_filter_by_category(self, seeded_svc):
        result = seeded_svc.query_articles(category="市场")
        assert result["total"] == 2

    def test_filter_by_product_type(self, seeded_svc):
        result = seeded_svc.query_articles(product_type="牛肉")
        assert result["total"] == 2

    def test_pagination(self, seeded_svc):
        result = seeded_svc.query_articles(page=1, page_size=2)
        assert result["total"] == 3
        assert len(result["items"]) == 2

    def test_sort_by_title(self, seeded_svc):
        result = seeded_svc.query_articles(sort_by="title", order="asc")
        assert result["total"] == 3

    def test_invalid_sort_defaults(self, seeded_svc):
        result = seeded_svc.query_articles(sort_by="invalid_col", order="invalid")
        assert result["total"] == 3


class TestGetAllSources:
    def test_empty(self, svc):
        result = svc.get_all_sources()
        assert result == []

    def test_with_data(self, seeded_svc):
        result = seeded_svc.get_all_sources()
        assert len(result) > 0


class TestGetFilterOptions:
    def test_returns_dict(self, seeded_svc):
        result = seeded_svc.get_filter_options()
        assert "source" in result
        assert "category" in result
        assert "product_type" in result


class TestGetArticlesStats:
    def test_basic_stats(self, seeded_svc):
        result = seeded_svc.get_articles_stats()
        assert result["total"] == 3
        assert "today_new" in result
        assert "sources" in result
        assert "categories" in result

    def test_with_cache_manager(self, seeded_svc):
        cache = MagicMock()
        cache.get.return_value = None
        result = seeded_svc.get_articles_stats(cache_manager=cache)
        assert result["total"] == 3
        cache.set.assert_called_once()

    def test_cache_hit(self, svc):
        cache = MagicMock()
        cache.get.return_value = {"total": 999}
        result = svc.get_articles_stats(cache_manager=cache)
        assert result["total"] == 999


class TestDeleteArticle:
    def test_delete_existing(self, seeded_svc, db_path):
        result = seeded_svc.delete_article(1)
        assert result is True

    def test_delete_nonexistent(self, svc):
        result = svc.delete_article(9999)
        assert result is False

    def test_cache_cleared_on_delete(self, seeded_svc):
        cache = MagicMock()
        seeded_svc.delete_article(1, cache_manager=cache)
        cache.delete.assert_called_with("articles_stats")


class TestBatchDeleteArticles:
    def test_batch_delete(self, seeded_svc):
        result = seeded_svc.batch_delete_articles([1, 2])
        assert result == 2

    def test_empty_ids(self, svc):
        result = svc.batch_delete_articles([])
        assert result == 0


class TestGetCategories:
    def test_with_data(self, seeded_svc):
        result = seeded_svc.get_categories()
        assert len(result) > 0
        assert "name" in result[0]


class TestGetTags:
    def test_with_data(self, seeded_svc):
        result = seeded_svc.get_tags()
        assert len(result) > 0
        assert "name" in result[0]


# ── Crawler 进度/日志 ─────────────────────────────────────


class TestCrawlProgress:
    def test_insert_and_get(self, svc):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        svc.insert_crawl_progress(True, "spider1", 3, 1, "33%", now, now)
        result = svc.get_crawl_progress()
        assert result is not None
        assert result["running"] == 1

    def test_get_empty(self, svc):
        result = svc.get_crawl_progress()
        assert result is None

    def test_update_stopped(self, svc):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        svc.insert_crawl_progress(True, "spider1", 3, 1, "33%", now, now)
        svc.update_crawl_progress_stopped(now)
        result = svc.get_crawl_progress()
        assert result["running"] == 0


class TestCrawlLogs:
    def test_insert_and_get(self, svc):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        svc.insert_crawl_log(started_at=now, status="running", total_new=5)
        svc.insert_crawl_log(started_at=now, status="completed", detail="ok", ended_at=now)
        result = svc.get_crawl_logs()
        assert len(result) == 2

    def test_limit(self, svc):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for i in range(15):
            svc.insert_crawl_log(started_at=now, status="ok", total_new=i)
        result = svc.get_crawl_logs(limit=5)
        assert len(result) == 5


# ── CIFER Monitor ────────────────────────────────────────


class TestCiferMonitor:
    def test_get_schedule_config_with_data(self, seeded_svc):
        result = seeded_svc.get_cifer_schedule_config()
        assert result["enabled"] is True
        assert result["cifer_enabled"] is True

    def test_save_schedule_config(self, seeded_svc):
        seeded_svc.save_cifer_schedule_config(False, 12, True, 48)
        result = seeded_svc.get_cifer_schedule_config()
        assert result["enabled"] is False
        assert result["interval_hours"] == 12

    def test_get_cifer_filter_options(self, seeded_svc):
        result = seeded_svc.get_cifer_filter_options()
        assert "country" in result
        assert "product_category" in result

    def test_get_cifer_enterprises(self, seeded_svc):
        result = seeded_svc.get_cifer_enterprises()
        assert len(result) == 1
        assert result[0]["source"] == "海关总署CIFER查询"

    def test_get_cifer_enterprises_with_change_records(self, seeded_svc):
        changes = [
            {
                "source": "海关总署CIFER查询",
                "enterprise_name": "企业A",
                "register_no": "REG001",
                "product_category": "牛肉",
                "status": "旧状态",
            }
        ]
        result = seeded_svc.get_cifer_enterprises(change_records=changes)
        assert result[0]["old_status"] == "旧状态"

    def test_batch_delete_cifer(self, seeded_svc, db_path):
        result = seeded_svc.batch_delete_cifer_enterprises([1])
        assert result == 1

    def test_clear_cifer_change_records(self, seeded_svc, db_path):
        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO monitor_change_records (source, enterprise_name, register_no, status) VALUES ('海关总署CIFER查询', 'x', 'y', 'z')"
        )
        conn.commit()
        conn.close()
        result = seeded_svc.clear_cifer_change_records()
        assert result >= 1


# ── Meat Import ──────────────────────────────────────────


class TestMeatMonitor:
    def test_get_meat_schedule_config(self, seeded_svc):
        result = seeded_svc.get_meat_schedule_config()
        assert result["meat_enabled"] is True

    def test_save_meat_schedule_config(self, seeded_svc):
        seeded_svc.save_meat_schedule_config(True, 12, False, 48)
        result = seeded_svc.get_meat_schedule_config()
        assert result["meat_enabled"] is False

    def test_get_meat_filter_options(self, seeded_svc):
        result = seeded_svc.get_meat_filter_options()
        assert "country" in result
        assert "note" in result

    def test_get_meat_enterprises(self, seeded_svc):
        result = seeded_svc.get_meat_enterprises()
        assert len(result) == 1

    def test_batch_delete_meat(self, seeded_svc, db_path):
        # 企业B 的 id 需要查询
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT id FROM monitor_enterprises WHERE source='输华肉类产品名单'").fetchone()
        conn.close()
        if row:
            result = seeded_svc.batch_delete_meat_enterprises([row["id"]])
            assert result == 1

    def test_clear_meat_change_records(self, seeded_svc, db_path):
        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO monitor_change_records (source, enterprise_name, register_no, status) VALUES ('输华肉类产品名单', 'x', 'y', 'z')"
        )
        conn.commit()
        conn.close()
        result = seeded_svc.clear_meat_change_records()
        assert result >= 1
