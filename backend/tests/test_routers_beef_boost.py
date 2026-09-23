"""
Tests for backend/src/apps/market_data/api/beef/* and backend/routers/market/mooket_data_router.py
================================================================================

All beef routers had beef_crawler dependency removed on 2026-05-17.
Tests mock SQLite connections and internal dependencies.

For filter.py, system_router.py, wechat.py which use lazy `from beef_crawler import ...`
inside endpoint functions, we inject mock modules into sys.modules.
"""

import json
import sqlite3
import sys
import types
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ─── Shared fixtures ───────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user-123", "email": "test@example.com", "role": "user"}


def _make_app(router, mock_user=None, cache_manager=None, prefix=""):
    """Build a FastAPI TestClient wrapping a single router."""
    from backend.src.shared.core.auth import get_current_user

    app = FastAPI()
    if prefix:
        app.include_router(router, prefix=prefix)
    else:
        app.include_router(router)
    if mock_user is not None:
        app.dependency_overrides[get_current_user] = lambda: mock_user
    if cache_manager is not None:
        from backend.src.shared.core.app_state import get_cache_manager

        app.dependency_overrides[get_cache_manager] = lambda r=None: cache_manager
    return TestClient(app)


def _row_dict(**kwargs):
    """Create a sqlite3.Row-like dict (supports both key and int indexing)."""

    class RowDict(dict):
        def __getitem__(self, key):
            try:
                return super().__getitem__(key)
            except (KeyError, ValueError):
                return None

    return RowDict(kwargs)


def _make_mock_conn(cursor=None):
    """Create a mock sqlite3 connection."""
    conn = MagicMock(spec=sqlite3.Connection)
    cur = cursor or MagicMock(spec=sqlite3.Cursor)
    conn.cursor.return_value = cur
    conn.execute.return_value = cur
    conn.commit.return_value = None
    conn.close.return_value = None
    # contextlib.closing support
    conn.__enter__ = MagicMock(return_value=conn)
    conn.__exit__ = MagicMock(return_value=False)
    # Ensure cursor().execute() chains work
    cur.execute.return_value = cur
    return conn, cur


# ─── beef_crawler sys.modules mock fixture ─────────────────────────────────────


@pytest.fixture
def mock_beef_crawler_modules():
    """Inject mock beef_crawler modules into sys.modules for lazy-import routers."""
    saved = {}
    modules_to_mock = {
        "beef_crawler": types.ModuleType("beef_crawler"),
        "backend.src.apps.beef_crawler.database": types.ModuleType("backend.src.apps.beef_crawler.database"),
        "backend.src.apps.beef_crawler.db_modules": types.ModuleType("backend.src.apps.beef_crawler.db_modules"),
        "backend.src.apps.beef_crawler.db_modules.filter_db": types.ModuleType(
            "backend.src.apps.beef_crawler.db_modules.filter_db"
        ),
        "backend.src.apps.beef_crawler.processors": types.ModuleType("backend.src.apps.beef_crawler.processors"),
        "backend.src.apps.beef_crawler.processors.content_filter": types.ModuleType(
            "backend.src.apps.beef_crawler.processors.content_filter"
        ),
        "backend.src.apps.beef_crawler.ai_classifier": types.ModuleType("backend.src.apps.beef_crawler.ai_classifier"),
        "backend.src.apps.beef_crawler.schedulers": types.ModuleType("backend.src.apps.beef_crawler.schedulers"),
        "backend.src.apps.beef_crawler.schedulers.article_scheduler": types.ModuleType(
            "backend.src.apps.beef_crawler.schedulers.article_scheduler"
        ),
        "backend.src.apps.beef_crawler.spider_registry": types.ModuleType(
            "backend.src.apps.beef_crawler.spider_registry"
        ),
        "backend.src.apps.beef_crawler.translator": types.ModuleType("backend.src.apps.beef_crawler.translator"),
    }
    # Set up default attributes on modules
    db_mod = modules_to_mock["backend.src.apps.beef_crawler.database"]
    db_mod.get_scheduler_config = MagicMock(return_value={"enabled": True, "interval_hours": 6})
    db_mod.save_scheduler_config = MagicMock()
    db_mod.get_spider_schedules = MagicMock(return_value=[])
    db_mod.init_spider_schedules = MagicMock()
    db_mod.update_spider_schedule = MagicMock()
    db_mod.get_wechat_config = MagicMock(return_value={"configured": False, "cookie": "", "token": ""})
    db_mod.save_wechat_config = MagicMock()
    db_mod.get_wechat_accounts = MagicMock(return_value=[])
    db_mod.add_wechat_account = MagicMock(return_value={"id": 1, "name": "test"})
    db_mod.delete_wechat_account = MagicMock(return_value=True)
    db_mod.update_wechat_account_enabled = MagicMock(return_value=True)

    sched_mod = modules_to_mock["backend.src.apps.beef_crawler.schedulers.article_scheduler"]
    sched_mod.start_scheduler = MagicMock()
    sched_mod.trigger_manual = MagicMock(return_value={"triggered": True})
    sched_mod.stop_crawl = MagicMock(return_value={"stopped": True})
    sched_mod.get_status = MagicMock(return_value={"running": False})

    filter_db_mod = modules_to_mock["backend.src.apps.beef_crawler.db_modules.filter_db"]
    filter_db_mod.get_all_groups = MagicMock(return_value=[])
    filter_db_mod.create_group = MagicMock(return_value={"id": 1})
    filter_db_mod.get_all_spider_configs = MagicMock(return_value=[])
    filter_db_mod.update_group = MagicMock(return_value={"id": 1})
    filter_db_mod.delete_group = MagicMock(return_value=True)
    filter_db_mod.update_spider_config = MagicMock(return_value={"spider_name": "s1"})

    cf_mod = modules_to_mock["backend.src.apps.beef_crawler.processors.content_filter"]
    cf_mod.filter_article = MagicMock(return_value=(True, "ok"))
    cf_mod.calc_relevance_for_spider = MagicMock(return_value=(5, []))

    ai_mod = modules_to_mock["backend.src.apps.beef_crawler.ai_classifier"]
    ai_mod.get_engine_status = MagicMock(return_value={"any_configured": True})
    ai_mod.classify_title = MagicMock(return_value={"label": "relevant", "score": 0.9})

    spider_reg = modules_to_mock["backend.src.apps.beef_crawler.spider_registry"]
    spider_reg.ARTICLE_SPIDER_NAMES = ["spider_a"]

    translator_mod = modules_to_mock["backend.src.apps.beef_crawler.translator"]
    translator_mod.get_engine_status = MagicMock(return_value={"any_configured": True})
    translator_mod.translate_to_zh = MagicMock(return_value="牛肉")

    # Wire submodules
    modules_to_mock["beef_crawler"].database = db_mod
    modules_to_mock["beef_crawler"].schedulers = modules_to_mock["backend.src.apps.beef_crawler.schedulers"]
    modules_to_mock["beef_crawler"].spider_registry = spider_reg
    modules_to_mock["beef_crawler"].translator = translator_mod
    modules_to_mock["beef_crawler"].ai_classifier = ai_mod
    modules_to_mock["beef_crawler"].db_modules = modules_to_mock["backend.src.apps.beef_crawler.db_modules"]
    modules_to_mock["backend.src.apps.beef_crawler.schedulers"].article_scheduler = sched_mod
    modules_to_mock["beef_crawler"].db_modules.filter_db = filter_db_mod
    modules_to_mock["backend.src.apps.beef_crawler.processors"].content_filter = cf_mod

    for name, mod in modules_to_mock.items():
        if name in sys.modules:
            saved[name] = sys.modules[name]
        sys.modules[name] = mod
    yield modules_to_mock
    for name in modules_to_mock:
        if name in saved:
            sys.modules[name] = saved[name]
        else:
            sys.modules.pop(name, None)


# ═══════════════════════════════════════════════════════════════════════════════
# 1. beef/cifer_monitor.py — CIFER 监控 (独立路由)
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestCiferMonitorRouter:
    """Tests for backend.src.apps.market_data.api.beef.cifer_monitor"""

    @pytest.fixture
    def app(self, mock_user):
        from backend.src.apps.market_data.api.beef.cifer_monitor import router

        return _make_app(router, mock_user)

    def test_crawl_no_db(self, app):
        r = app.post("/api/v1/cifer-monitor/crawl")
        assert r.status_code == 200
        # 无真实 DB 连接时会报错
        assert r.json()["code"] in (0, -1)

    def test_cancel_not_running(self, app):
        r = app.post("/api/v1/cifer-monitor/cancel")
        assert r.status_code == 200
        assert r.json()["code"] == -1

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_progress")
    def test_status(self, mock_fn, app):
        mock_fn.return_value = {"running": False, "progress": 0, "current_page": 0, "total_pages": 0}
        r = app.get("/api/v1/cifer-monitor/status")
        assert r.status_code == 200
        assert r.json()["code"] == 0

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_enterprises")
    def test_enterprises_empty(self, mock_fn, app):
        mock_fn.return_value = []
        r = app.get("/api/v1/cifer-monitor/enterprises")
        assert r.json()["data"]["stats"]["total_enterprises"] == 0

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_enterprises")
    def test_enterprises_with_data(self, mock_fn, app):
        mock_fn.return_value = [
            _row_dict(source="海关总署CIFER查询", enterprise_name="A", status="正常", crawl_time="2026-05-01"),
        ]
        d = app.get("/api/v1/cifer-monitor/enterprises").json()["data"]
        assert d["stats"]["total_enterprises"] == 1

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_filter_options")
    def test_filter_options(self, mock_fn, app):
        mock_fn.return_value = {"country": ["Brazil"], "product_category": [], "status": []}
        r = app.get("/api/v1/cifer-monitor/filter-options")
        assert r.json()["code"] == 0

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_clear_monitor_change_records")
    def test_clear_records(self, mock_fn, app):
        mock_fn.return_value = 5
        r = app.post("/api/v1/cifer-monitor/change-records/clear")
        assert r.json()["data"]["deleted"] == 5

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_schedule_config")
    def test_get_schedule_config(self, mock_fn, app):
        mock_fn.return_value = {
            "enabled": True,
            "interval_hours": 24,
            "cifer_enabled": True,
            "cifer_interval_hours": 24,
        }
        r = app.get("/api/v1/cifer-monitor/schedule/config")
        assert r.json()["data"]["enabled"] is True

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_save_monitor_schedule_config")
    def test_save_schedule_config(self, mock_fn, app):
        r = app.post(
            "/api/v1/cifer-monitor/schedule/config",
            json={
                "enabled": True,
                "interval_hours": 24,
                "cifer_enabled": True,
                "cifer_interval_hours": 24,
            },
        )
        assert r.json()["code"] == 0

    def test_save_schedule_config_invalid_interval(self, app):
        r = app.post(
            "/api/v1/cifer-monitor/schedule/config",
            json={
                "interval_hours": 99,
                "cifer_interval_hours": 24,
            },
        )
        assert r.json()["code"] == -1

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_batch_delete_monitor_enterprises")
    def test_batch_delete(self, mock_fn, app):
        mock_fn.return_value = 3
        r = app.post("/api/v1/cifer-monitor/enterprises/batch-delete", json={"ids": [1, 2, 3]})
        assert r.json()["data"]["deleted"] == 3

    def test_batch_delete_no_ids(self, app):
        r = app.post("/api/v1/cifer-monitor/enterprises/batch-delete", json={"ids": []})
        assert r.json()["code"] == -1


# ═══════════════════════════════════════════════════════════════════════════════
# 2. beef/articles.py — 12 endpoints
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestArticlesRouter:
    """Tests for backend.src.apps.market_data.api.beef.articles"""

    @pytest.fixture
    def cache(self):
        return MagicMock()

    @pytest.fixture
    def app(self, mock_user, cache):
        from backend.src.apps.market_data.api.beef.articles import router

        return _make_app(router, mock_user, cache)

    @patch("backend.src.apps.market_data.api.beef.articles.db_query_articles")
    def test_list_articles(self, mock_fn, app):
        mock_fn.return_value = {"total": 0, "page": 1, "page_size": 20, "items": []}
        r = app.get("/api/v1/beef/articles/")
        assert r.json()["code"] == 0
        mock_fn.assert_called_once()

    @patch("backend.src.apps.market_data.api.beef.articles.db_query_articles")
    def test_list_articles_with_keyword(self, mock_fn, app):
        mock_fn.return_value = {"total": 1, "page": 1, "page_size": 20, "items": []}
        r = app.get("/api/v1/beef/articles/?keyword=beef&page=2")
        assert r.status_code == 200

    @patch("backend.src.apps.market_data.api.beef.articles.db_get_all_sources")
    def test_get_sources(self, mock_fn, app):
        mock_fn.return_value = ["source_a", "source_b"]
        r = app.get("/api/v1/beef/articles/sources")
        assert r.json()["data"] == ["source_a", "source_b"]

    @patch("backend.src.apps.market_data.api.beef.articles.db_get_filter_options")
    def test_get_filter_options(self, mock_fn, app):
        mock_fn.return_value = {"source": [], "category": [], "product_type": []}
        r = app.get("/api/v1/beef/articles/filter-options")
        assert r.json()["code"] == 0

    @patch("backend.src.apps.market_data.api.beef.articles.db_get_stats")
    def test_get_stats(self, mock_fn, app, cache):
        mock_fn.return_value = {"total": 10, "today_new": 2}
        r = app.get("/api/v1/beef/articles/stats")
        assert r.json()["data"]["total"] == 10
        mock_fn.assert_called_once_with(cache_manager=cache)

    @patch("backend.src.apps.market_data.api.beef.articles.db_batch_delete_articles")
    def test_batch_delete_articles(self, mock_fn, app, cache):
        mock_fn.return_value = 2
        r = app.post("/api/v1/beef/articles/batch-delete", json={"ids": [1, 2]})
        assert r.json()["data"]["deleted"] == 2

    def test_batch_delete_articles_empty_ids(self, app):
        r = app.post("/api/v1/beef/articles/batch-delete", json={"ids": []})
        assert r.json()["code"] == -1

    @patch("backend.src.apps.market_data.api.beef.articles._get_conn")
    def test_get_categories(self, mock_conn, app):
        conn, cur = _make_mock_conn()
        cur.fetchall.return_value = [_row_dict(name="cat1"), _row_dict(name="cat2")]
        mock_conn.return_value = conn
        r = app.get("/api/v1/beef/articles/categories")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 2

    @patch("backend.src.apps.market_data.api.beef.articles.db_delete_article")
    def test_delete_article(self, mock_fn, app, cache):
        mock_fn.return_value = True
        r = app.delete("/api/v1/beef/articles/1")
        assert r.json()["data"]["deleted"] is True

    @patch("backend.src.apps.market_data.api.beef.articles.db_delete_article")
    def test_delete_article_not_found(self, mock_fn, app, cache):
        mock_fn.return_value = False
        r = app.delete("/api/v1/beef/articles/999")
        assert r.json()["code"] == -1

    @patch("backend.src.apps.market_data.api.beef.articles._get_conn")
    def test_get_tags(self, mock_conn, app):
        conn, cur = _make_mock_conn()
        cur.fetchall.return_value = [_row_dict(name="tag1")]
        mock_conn.return_value = conn
        r = app.get("/api/v1/beef/articles/tags")
        assert r.json()["code"] == 0

    def test_get_trash(self, app):
        r = app.get("/api/v1/beef/articles/trash")
        assert r.json()["data"] == []

    # DELETE /trash is shadowed by DELETE /{article_id} — test the function directly
    def test_clear_trash_function(self):
        from backend.src.apps.market_data.api.beef.articles import clear_trash

        result = clear_trash()
        assert result["code"] == 0
        assert result["data"]["deleted"] == 0

    def test_restore_article(self, app):
        r = app.post("/api/v1/beef/articles/trash/42/restore")
        assert r.json()["data"]["restored"] is True

    @patch("backend.src.apps.market_data.api.beef.articles.db_delete_article")
    def test_permanent_delete(self, mock_fn, app, cache):
        mock_fn.return_value = True
        r = app.delete("/api/v1/beef/articles/trash/1")
        assert r.json()["code"] == 0

    @patch("backend.src.apps.market_data.api.beef.articles.db_delete_article")
    def test_permanent_delete_not_found(self, mock_fn, app, cache):
        mock_fn.return_value = False
        r = app.delete("/api/v1/beef/articles/trash/999")
        assert r.json()["code"] == -1


# ═══════════════════════════════════════════════════════════════════════════════
# 3. beef/filter.py — 10 endpoints
# ═══════════════════════════════════════════════════════════════════════════════


class TestFilterRouter:
    """Tests for backend.src.apps.market_data.api.beef.filter (uses lazy beef_crawler imports)."""

    @pytest.fixture
    def app(self, mock_user, mock_beef_crawler_modules):
        from backend.src.apps.market_data.api.beef.filter import router

        return _make_app(router, mock_user)

    def test_list_groups(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.db_modules.filter_db"].get_all_groups.return_value = [
            {"id": 1, "name": "g1"}
        ]
        r = app.get("/api/v1/filter/groups")
        assert r.json()["data"] == [{"id": 1, "name": "g1"}]

    def test_add_group(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.db_modules.filter_db"].create_group.return_value = {
            "id": 1,
            "name": "g1",
        }
        r = app.post("/api/v1/filter/groups", json={"name": "test_group", "keywords": ["beef"]})
        assert r.json()["code"] == 200

    def test_add_group_empty_name(self, app):
        r = app.post("/api/v1/filter/groups", json={"name": "  ", "keywords": []})
        assert r.json()["code"] == 400

    def test_add_group_duplicate(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.db_modules.filter_db"
        ].create_group.side_effect = Exception("UNIQUE constraint")
        r = app.post("/api/v1/filter/groups", json={"name": "dup", "keywords": []})
        assert r.json()["code"] == 400
        assert "已存在" in r.json()["message"]

    def test_list_spider_configs(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.db_modules.filter_db"
        ].get_all_spider_configs.return_value = [{"spider_name": "s1", "group_ids": [1]}]
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.db_modules.filter_db"].get_all_groups.return_value = [
            {"id": 1, "name": "g1"}
        ]
        r = app.get("/api/v1/filter/spiders")
        assert r.json()["code"] == 200

    def test_preview_filter(self, app, mock_beef_crawler_modules):
        cf = mock_beef_crawler_modules["backend.src.apps.beef_crawler.processors.content_filter"]
        cf.filter_article.return_value = (True, "score ok")
        cf.calc_relevance_for_spider.return_value = (5, [{"keyword": "beef"}])
        r = app.post("/api/v1/filter/preview", json={"title": "beef import news", "spider_name": "s1"})
        assert r.json()["code"] == 200
        assert r.json()["data"]["keep"] is True

    def test_preview_filter_empty_title(self, app):
        r = app.post("/api/v1/filter/preview", json={"title": "  "})
        assert r.json()["code"] == 400

    def test_ai_status(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.ai_classifier"].get_engine_status.return_value = {
            "any_configured": False
        }
        r = app.get("/api/v1/filter/ai/status")
        assert r.json()["data"]["any_configured"] is False

    def test_save_ai_config(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.ai_classifier"].get_engine_status.return_value = {
            "any_configured": True
        }
        with patch("pathlib.Path") as mock_path_cls, patch("os.environ", {}):
            env_file = MagicMock()
            env_file.exists.return_value = True
            env_file.read_text.return_value = "EXISTING=1\n"
            mock_path_cls.return_value = env_file
            r = app.post("/api/v1/filter/ai/config", json={"enabled": True, "engine": "gemini"})
            assert r.json()["code"] == 200

    def test_ai_test(self, app, mock_beef_crawler_modules):
        ai = mock_beef_crawler_modules["backend.src.apps.beef_crawler.ai_classifier"]
        ai.get_engine_status.return_value = {"any_configured": True}
        ai.classify_title.return_value = {"label": "relevant", "score": 0.9}
        r = app.post("/api/v1/filter/ai/test", json={"title": "beef market update"})
        assert r.json()["code"] == 200

    def test_ai_test_no_key(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.ai_classifier"].get_engine_status.return_value = {
            "any_configured": False
        }
        r = app.post("/api/v1/filter/ai/test", json={"title": "test"})
        assert r.json()["code"] == 400

    def test_ai_test_empty_title(self, app):
        r = app.post("/api/v1/filter/ai/test", json={"title": ""})
        assert r.json()["code"] == 400

    def test_edit_group(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.db_modules.filter_db"].update_group.return_value = {
            "id": 1,
            "name": "updated",
        }
        r = app.put("/api/v1/filter/groups/1", json={"name": "updated"})
        assert r.json()["code"] == 200

    def test_edit_group_not_found(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.db_modules.filter_db"].update_group.return_value = None
        r = app.put("/api/v1/filter/groups/999", json={"name": "x"})
        assert r.json()["code"] == 400

    def test_remove_group(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.db_modules.filter_db"].delete_group.return_value = True
        r = app.delete("/api/v1/filter/groups/1")
        assert r.json()["data"]["deleted"] is True

    def test_remove_group_not_found(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.db_modules.filter_db"
        ].delete_group.return_value = False
        r = app.delete("/api/v1/filter/groups/999")
        assert r.json()["code"] == 400

    def test_edit_spider_config(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.db_modules.filter_db"
        ].update_spider_config.return_value = {"spider_name": "s1"}
        r = app.put("/api/v1/filter/spiders/s1", json={"enabled": True, "min_score": 2, "group_ids": [1]})
        assert r.json()["code"] == 200

    def test_edit_spider_config_not_found(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.db_modules.filter_db"
        ].update_spider_config.return_value = None
        r = app.put("/api/v1/filter/spiders/missing", json={"enabled": True})
        assert r.json()["code"] == 400


# ═══════════════════════════════════════════════════════════════════════════════
# 4. beef/crawl.py — 5 endpoints
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestCrawlRouter:
    """Tests for backend.src.apps.market_data.api.beef.article_crawler"""

    @pytest.fixture
    def app(self, mock_user):
        from backend.src.apps.market_data.api.beef.article_crawler import router

        return _make_app(router, mock_user)

    def test_manual_crawl_migration_notice(self, app):
        r = app.post("/api/v1/article-crawler/ddd/manual")
        assert r.json()["code"] in (0, -1)

    def test_stop_migration_notice(self, app):
        r = app.post("/api/v1/article-crawler/ddd/stop")
        assert r.json()["code"] in (0, -1)

    def test_crawl_status_idle(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.schedulers.article_scheduler"
        ].get_status.return_value = {"running": False}
        r = app.get("/api/v1/article-crawler/status")
        assert r.json()["data"]["running"] is False

    def test_crawl_status_with_data(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.schedulers.article_scheduler"
        ].get_status.return_value = {
            "running": True,
            "state": "running",
            "current_spider": "s1",
            "total_spiders": 5,
            "completed_spiders": 2,
        }
        r = app.get("/api/v1/article-crawler/status")
        assert r.json()["data"]["running"] is True
        assert r.json()["data"]["state"] == "running"

    @patch("backend.src.apps.market_data.api.beef.article_crawler._get_conn")
    def test_progress_empty(self, mock_conn, app):
        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = None
        mock_conn.return_value = conn
        r = app.get("/api/v1/article-crawler/progress")
        assert r.json()["data"]["running"] is False

    @patch("backend.src.apps.market_data.api.beef.article_crawler._get_conn")
    def test_progress_with_data(self, mock_conn, app):
        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = _row_dict(
            running=0,
            total_spiders=5,
            completed_spiders=3,
            progress_percent=60,
            current_spider="s2",
            spider_progress='{"s1": {"done": true}}',
        )
        mock_conn.return_value = conn
        r = app.get("/api/v1/article-crawler/progress")
        assert r.json()["data"]["spider_progress"]["s1"]["done"] is True

    @patch("backend.src.apps.market_data.api.beef.article_crawler._get_conn")
    def test_crawl_logs(self, mock_conn, app):
        conn, cur = _make_mock_conn()
        cur.fetchall.return_value = [
            _row_dict(id=1, started_at="2026-05-01", ended_at="2026-05-01", status="done", total_new=10, detail="ok"),
        ]
        mock_conn.return_value = conn
        r = app.get("/api/v1/article-crawler/logs?limit=5")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 1


# ═══════════════════════════════════════════════════════════════════════════════
# 5. beef/system_router.py — 1 endpoint (/metrics, 其他端点已迁出)
# ═══════════════════════════════════════════════════════════════════════════════


class TestSystemRouter:
    """Tests for backend.src.apps.market_data.api.beef.system_router (只剩 /metrics)."""

    @pytest.fixture
    def app(self, mock_user):
        from backend.src.apps.market_data.api.beef.system_router import router

        return _make_app(router, mock_user)

    def test_metrics(self, app):
        r = app.get("/api/v1/system/metrics")
        # If psutil is installed, it returns 200; otherwise -1
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 5a. beef/article_crawler.py — schedule 端点 (来自 system_router)
# ═══════════════════════════════════════════════════════════════════════════════


class TestArticleCrawlerScheduleRouter:
    """Tests for article_crawler schedule endpoints (lazy beef_crawler imports)."""

    @pytest.fixture
    def app(self, mock_user, mock_beef_crawler_modules):
        from backend.src.apps.market_data.api.beef.article_crawler import router

        return _make_app(router, mock_user)

    def test_get_scheduler_config(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].get_scheduler_config.return_value = {
            "enabled": True,
            "interval_hours": 6,
        }
        r = app.get("/api/v1/article-crawler/schedule/config")
        assert r.json()["data"]["enabled"] is True

    def test_save_scheduler_config(self, app, mock_beef_crawler_modules):
        r = app.post("/api/v1/article-crawler/schedule/config", json={"enabled": True, "interval_hours": 6})
        assert r.json()["code"] == 200
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].save_scheduler_config.assert_called_once()

    def test_save_scheduler_config_invalid_interval(self, app):
        r = app.post("/api/v1/article-crawler/schedule/config", json={"interval_hours": 99})
        assert r.json()["code"] == 400

    def test_save_scheduler_config_invalid_global_limit(self, app):
        r = app.post("/api/v1/article-crawler/schedule/config", json={"global_limit": 0})
        assert r.json()["code"] == 400

    def test_save_scheduler_config_proxy_no_url(self, app):
        r = app.post("/api/v1/article-crawler/schedule/config", json={"proxy_enabled": True, "proxy_url": ""})
        assert r.json()["code"] == 400

    def test_save_scheduler_config_bad_proxy_url(self, app):
        r = app.post("/api/v1/article-crawler/schedule/config", json={"proxy_enabled": True, "proxy_url": "ftp://bad"})
        assert r.json()["code"] == 400

    def test_get_spider_schedules(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].get_spider_schedules.return_value = [
            {"spider_name": "spider_a", "enabled": True}
        ]
        r = app.get("/api/v1/article-crawler/schedule/spiders")
        assert len(r.json()["data"]) == 1

    def test_init_spider_schedules(self, app, mock_beef_crawler_modules):
        r = app.post("/api/v1/article-crawler/schedule/spiders/init", json={"default_interval_hours": 12})
        assert r.json()["code"] == 200
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.database"
        ].init_spider_schedules.assert_called_once_with(12)

    def test_update_spider_schedule(self, app, mock_beef_crawler_modules):
        r = app.post("/api/v1/article-crawler/schedule/spiders/spider_a", json={"enabled": True, "interval_hours": 12})
        assert r.json()["code"] == 200

    def test_update_spider_schedule_not_article(self, app):
        r = app.post("/api/v1/article-crawler/schedule/spiders/unknown", json={"enabled": True})
        assert r.json()["code"] == 400

    def test_update_spider_schedule_bad_interval(self, app):
        r = app.post("/api/v1/article-crawler/schedule/spiders/spider_a", json={"interval_hours": 99})
        assert r.json()["code"] == 400


# ═══════════════════════════════════════════════════════════════════════════════
# 5b. beef/translate.py — 翻译端点 (来自 system_router)
# ═══════════════════════════════════════════════════════════════════════════════


class TestTranslateRouter:
    """Tests for backend.src.apps.market_data.api.beef.translate (lazy beef_crawler imports)."""

    @pytest.fixture
    def app(self, mock_user, mock_beef_crawler_modules):
        from backend.src.apps.market_data.api.beef.translate import router

        return _make_app(router, mock_user)

    def test_translate_status(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.translator"].get_engine_status.return_value = {
            "any_configured": True,
            "baidu": True,
        }
        r = app.get("/api/v1/translate/status")
        assert r.json()["data"]["any_configured"] is True

    def test_translate_test(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.translator"].translate_to_zh.return_value = "牛肉"
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.translator"].get_engine_status.return_value = {
            "engine": "baidu"
        }
        r = app.post("/api/v1/translate/test", json={"text": "beef"})
        assert r.json()["data"]["translated"] == "牛肉"


# ═══════════════════════════════════════════════════════════════════════════════
# 6. beef/wechat.py — 7 endpoints
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestWechatRouter:
    """Tests for backend.src.apps.market_data.api.beef.wechat (lazy beef_crawler imports)."""

    @pytest.fixture
    def app(self, mock_user, mock_beef_crawler_modules):
        from backend.src.apps.market_data.api.beef.wechat import router

        return _make_app(router, mock_user)

    def test_get_config(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].get_wechat_config.return_value = {
            "configured": True,
            "token": "tok123",
            "cookie": "a" * 100,
            "updated_at": "2026-05-01",
        }
        r = app.get("/api/v1/wechat/config")
        assert r.json()["data"]["configured"] is True
        assert "..." in r.json()["data"]["cookie_preview"]

    def test_save_config(self, app, mock_beef_crawler_modules):
        r = app.post("/api/v1/wechat/config", json={"cookie": "ck=abc", "token": "tok"})
        assert r.json()["data"]["saved"] is True

    def test_save_config_missing_fields(self, app):
        r = app.post("/api/v1/wechat/config", json={"cookie": "", "token": ""})
        assert r.json()["code"] == -1

    def test_test_config_no_credentials(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].get_wechat_config.return_value = {
            "configured": False,
            "cookie": "",
            "token": "",
        }
        r = app.post("/api/v1/wechat/test", json={"cookie": "", "token": ""})
        assert r.json()["code"] == -1

    def test_get_accounts(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].get_wechat_accounts.return_value = [
            {"id": 1, "name": "acc1"}
        ]
        r = app.get("/api/v1/wechat/accounts")
        assert len(r.json()["data"]) == 1

    def test_add_account(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].add_wechat_account.return_value = {
            "id": 1,
            "name": "new_acc",
        }
        r = app.post("/api/v1/wechat/accounts", json={"name": "new_acc", "gh_id": "gh_123"})
        assert r.json()["code"] == 0

    def test_add_account_missing_fields(self, app):
        r = app.post("/api/v1/wechat/accounts", json={"name": "", "gh_id": ""})
        assert r.json()["code"] == -1

    def test_add_account_duplicate(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].add_wechat_account.side_effect = ValueError(
            "已存在"
        )
        r = app.post("/api/v1/wechat/accounts", json={"name": "dup", "gh_id": "gh_1"})
        assert r.json()["code"] == -1

    def test_delete_account(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].delete_wechat_account.return_value = True
        r = app.delete("/api/v1/wechat/accounts/1")
        assert r.json()["data"]["deleted"] is True

    def test_delete_account_not_found(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules["backend.src.apps.beef_crawler.database"].delete_wechat_account.return_value = False
        r = app.delete("/api/v1/wechat/accounts/999")
        assert r.json()["code"] == -1

    def test_toggle_account(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.database"
        ].update_wechat_account_enabled.return_value = True
        r = app.post("/api/v1/wechat/accounts/1/toggle", json={"enabled": True})
        assert r.json()["data"]["enabled"] is True

    def test_toggle_account_not_found(self, app, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.database"
        ].update_wechat_account_enabled.return_value = False
        r = app.post("/api/v1/wechat/accounts/999/toggle", json={"enabled": False})
        assert r.json()["code"] == -1


# ═══════════════════════════════════════════════════════════════════════════════
# 7. market/mooket_data_router.py — 18 endpoints [REMOVED: 模块已删除]
#    完整备份见 _backup/tests/test_routers_beef_boost.py
# ═══════════════════════════════════════════════════════════════════════════════


_MOOKET_PREFIX = "/api/v1/mooket-data"


class _RemovedTestMooketDataRouter:
    """Tests for backend.routers.market.mooket_data_router [REMOVED]"""

    @pytest.fixture
    def app(self, mock_user):
        from backend.routers.market.mooket_data_router import router

        return _make_app(router, mock_user, prefix=_MOOKET_PREFIX)

    @pytest.mark.skip(
        reason="mooket_data_router 已重构，_get_conn/_has_column/build_multi_value_condition 已移至 service 层"
    )
    def test_get_prices(self):
        mock_bmv.return_value = (None, [])
        mock_hc.return_value = True
        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = (0,)
        cur.fetchall.return_value = []
        mock_conn.return_value = conn
        r = app.get(f"{_MOOKET_PREFIX}/prices")
        assert r.status_code == 200

    @patch("backend.routers.market.mooket_data_router.safe_api_call")
    @patch("backend.routers.market.mooket_data_router.MooketMacroSyncService")
    def test_sync_macro_data(self, mock_svc_cls, mock_safe, app):
        mock_safe.return_value = {"synced": 10}
        r = app.post(f"{_MOOKET_PREFIX}/macro-data/sync?keyword=beef&limit=10")
        assert r.status_code == 200

    def test_sync_macro_data_auth_error(self, app):
        from backend.routers.market.mooket_data_router import MooketMacroAuthError

        with patch(
            "backend.routers.market.mooket_data_router.MooketMacroSyncService", side_effect=MooketMacroAuthError("auth")
        ):
            r = app.post(f"{_MOOKET_PREFIX}/macro-data/sync")
            assert r.status_code == 401

    def test_delete_all_macro_no_confirm(self, app):
        r = app.delete(f"{_MOOKET_PREFIX}/macro-data?confirm=NO")
        assert r.status_code == 400

    @pytest.mark.skip(
        reason="mooket_data_router 已重构，_get_conn/build_multi_value_condition/ensure_macro_table 已移至 service 层"
    )
    def test_get_macro_data(self):
        mock_bmv.return_value = (None, [])
        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = (0,)
        cur.fetchall.return_value = []
        mock_conn.return_value = conn
        r = app.get(f"{_MOOKET_PREFIX}/macro-data")
        assert r.status_code == 200
        assert r.json()["total"] == 0

    @pytest.mark.skip(
        reason="mooket_data_router 已重构，_get_conn/build_multi_value_condition/ensure_macro_table 已移至 service 层"
    )
    def test_get_macro_data_with_keyword(self):
        mock_bmv.return_value = (None, [])
        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = (1,)
        cur.fetchall.return_value = [
            _row_dict(
                id=1, factor_name="beef", category_path="path", product_category="meat", metric_value=100, source="api"
            )
        ]
        mock_conn.return_value = conn
        r = app.get(f"{_MOOKET_PREFIX}/macro-data?keyword=beef")
        assert r.json()["total"] == 1

    @patch("backend.routers.market.mooket_data_router.safe_api_call")
    def test_sms_login(self, mock_safe, app):
        mock_safe.return_value = {"success": True}
        r = app.post(f"{_MOOKET_PREFIX}/login/sms", json={"phone": "13800138000", "sms_code": "1234"})
        assert r.status_code == 200

    @patch("backend.routers.market.mooket_data_router.safe_api_call")
    def test_request_sms(self, mock_safe, app):
        mock_safe.return_value = {"message": "已发送", "session_id": "sess_1"}
        r = app.post(f"{_MOOKET_PREFIX}/login/request-sms?phone=13800138000")
        assert r.status_code == 200

    def test_request_sms_no_phone(self, app):
        r = app.post(f"{_MOOKET_PREFIX}/login/request-sms?phone=")
        assert r.status_code == 400

    @patch("backend.routers.market.mooket_data_router.safe_api_call")
    def test_complete_sms(self, mock_safe, app):
        mock_safe.return_value = {"success": True}
        r = app.post(f"{_MOOKET_PREFIX}/login/complete-sms", json={"session_id": "s1", "sms_code": "1234"})
        assert r.status_code == 200

    @patch("backend.routers.market.mooket_data_router.safe_api_call")
    def test_qrcode_login(self, mock_safe, app):
        mock_safe.return_value = {"session_id": "s1", "scan_url": "https://x.com/qr", "uuid": "u1"}
        r = app.post(f"{_MOOKET_PREFIX}/login/qrcode")
        assert r.status_code == 200

    @patch("backend.routers.market.mooket_data_router.safe_api_call")
    def test_qrcode_poll(self, mock_safe, app):
        mock_safe.return_value = {"status": 0, "logged_in": False}
        r = app.get(f"{_MOOKET_PREFIX}/login/qrcode/poll?session_id=s1")
        assert r.status_code == 200

    @patch("backend.routers.market.mooket_data_router.get_db_path")
    def test_login_status_no_auth(self, mock_db_path, app):
        mock_db_path.return_value = "/nonexistent/mooket_auth.json"
        r = app.get(f"{_MOOKET_PREFIX}/login/status")
        assert r.json()["logged_in"] is False

    @patch("backend.routers.market.mooket_data_router.get_db_path")
    def test_login_status_with_auth(self, mock_db_path, app, tmp_path):
        auth_file = tmp_path / "mooket_auth.json"
        auth_file.write_text(json.dumps({"captured_at": "2026-05-01", "cookies": ["c1"], "localStorage": {}}))
        mock_db_path.return_value = str(auth_file)
        r = app.get(f"{_MOOKET_PREFIX}/login/status")
        assert r.json()["logged_in"] is True

    @patch("backend.src.apps.business_crawler.mooket_crawler.MooketCrawler")
    def test_qrcode_close(self, mock_cls, app):
        r = app.delete(f"{_MOOKET_PREFIX}/login/qrcode/sess_1")
        assert r.json()["message"] == "会话已关闭"

    @patch("backend.routers.market.mooket_data_router.get_db_path")
    def test_delete_auth(self, mock_db_path, app, tmp_path):
        auth_file = tmp_path / "mooket_auth.json"
        auth_file.write_text('{"test": 1}')
        mock_db_path.return_value = str(auth_file)
        r = app.delete(f"{_MOOKET_PREFIX}/login/auth")
        assert r.json()["message"] == "认证数据已删除"
        assert not auth_file.exists()

    @patch("backend.routers.market.mooket_data_router.get_db_path")
    def test_delete_auth_no_file(self, mock_db_path, app):
        mock_db_path.return_value = "/nonexistent/mooket_auth.json"
        r = app.delete(f"{_MOOKET_PREFIX}/login/auth")
        assert r.json()["message"] == "认证数据已删除"


# ═══════════════════════════════════════════════════════════════════════════════
# 9. Monitor DB function unit tests
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestMonitorDBFunctions:
    """Unit tests for monitor.py db helper functions."""

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._get_conn")
    def test__db_get_monitor_schedule_config_with_row(self, mock_conn):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_get_monitor_schedule_config

        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = _row_dict(
            id=1,
            enabled=1,
            interval_hours=12,
            cifer_enabled=0,
            cifer_interval_hours=24,
            meat_enabled=1,
            meat_interval_hours=6,
            suspended_enabled=0,
            suspended_interval_hours=24,
            updated_at="2026-05-01",
        )
        mock_conn.return_value = conn
        result = _db_get_monitor_schedule_config()
        assert result["enabled"] is True
        assert result["cifer_enabled"] is False

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._get_conn")
    def test__db_get_monitor_schedule_config_no_row(self, mock_conn):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_get_monitor_schedule_config

        conn, cur = _make_mock_conn()
        cur.fetchone.return_value = None
        mock_conn.return_value = conn
        result = _db_get_monitor_schedule_config()
        assert result["enabled"] is True
        assert result["interval_hours"] == 24

    def test__db_get_monitor_progress(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_get_monitor_progress

        result = _db_get_monitor_progress()
        assert result["running"] is False

    def test_parse_product_types(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _parse_product_types

        assert _parse_product_types(None) == {}
        assert _parse_product_types("") == {}
        assert _parse_product_types('{"key": "val"}') == {"key": "val"}
        assert _parse_product_types("not json") == {}

    def test_normalize_monitor_value(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _normalize_monitor_value

        assert _normalize_monitor_value(None) == ""
        assert _normalize_monitor_value("  test  ") == "test"


# ═══════════════════════════════════════════════════════════════════════════════
# 10. Articles DB function unit tests
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestArticlesDBFunctions:
    """Unit tests for articles.py db helper functions."""

    def test_url_hash(self):
        from backend.src.apps.market_data.api.beef.articles import _get_url_hash

        assert len(_get_url_hash("https://example.com")) == 32

    def test_is_chinese(self):
        from backend.src.apps.market_data.api.beef.articles import _is_chinese

        assert _is_chinese("这是中文测试") is True
        assert _is_chinese("this is english") is False
        assert _is_chinese("") is False

    @patch("backend.src.apps.market_data.api.beef.articles._get_conn")
    def test_db_get_all_sources(self, mock_conn):
        from backend.src.apps.market_data.api.beef.articles import db_get_all_sources

        conn, cur = _make_mock_conn()
        cur.fetchall.return_value = [_row_dict(source="a"), _row_dict(source="b")]
        mock_conn.return_value = conn
        assert db_get_all_sources() == ["a", "b"]

    @patch("backend.src.apps.market_data.api.beef.articles._get_conn")
    def test_db_get_stats_with_cache_hit(self, mock_conn):
        from backend.src.apps.market_data.api.beef.articles import db_get_stats

        cache = MagicMock()
        cache.get.return_value = {"total": 42}
        assert db_get_stats(cache_manager=cache)["total"] == 42
        mock_conn.assert_not_called()

    @patch("backend.src.apps.market_data.api.beef.articles._get_conn")
    def test_db_delete_article(self, mock_conn):
        from backend.src.apps.market_data.api.beef.articles import db_delete_article

        conn, cur = _make_mock_conn()
        cur.rowcount = 1
        mock_conn.return_value = conn
        cache = MagicMock()
        assert db_delete_article(1, cache_manager=cache) is True
        cache.delete.assert_called_once_with("articles_stats")

    def test_db_batch_delete_articles_empty(self):
        from backend.src.apps.market_data.api.beef.articles import db_batch_delete_articles

        assert db_batch_delete_articles([], cache_manager=None) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# 11. Monitor db_clear and db_batch_delete unit tests
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，DB函数和私有属性移至服务层")
class TestMonitorClearAndDelete:
    """Tests for clear records and batch delete functions."""

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._get_conn")
    def test__db_clear_monitor_change_records_all(self, mock_conn):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_clear_monitor_change_records

        conn, cur = _make_mock_conn()
        cur.rowcount = 10
        mock_conn.return_value = conn
        assert _db_clear_monitor_change_records() == 10

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._get_conn")
    def test__db_clear_monitor_change_records_by_source(self, mock_conn):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_clear_monitor_change_records

        conn, cur = _make_mock_conn()
        cur.rowcount = 3
        mock_conn.return_value = conn
        assert _db_clear_monitor_change_records() == 3

    @patch("backend.src.apps.market_data.api.beef.cifer_monitor._get_conn")
    def test__db_batch_delete_monitor_enterprises(self, mock_conn):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_batch_delete_monitor_enterprises

        conn, cur = _make_mock_conn()
        cur.rowcount = 2
        mock_conn.return_value = conn
        assert _db_batch_delete_monitor_enterprises([1, 2, 3]) == 2

    def test_db_batch_delete_empty_ids(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_batch_delete_monitor_enterprises

        assert _db_batch_delete_monitor_enterprises([]) == 0
