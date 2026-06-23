"""
Tests for backend/routers/beef/* — FastAPI router unit tests
============================================================

使用 unittest.mock.patch 隔离 beef_crawler 依赖。
通过直接调用路由函数 + 模拟 Request 对象来规避 request.json() coroutine 问题。

NOTE: beef_crawler 已从 backend/beef_crawler/ 删除（2026-05-17 死代码清理），
此模块的测试全部跳过。
"""

from __future__ import annotations

import asyncio
import types
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

pytest.skip("beef_crawler 已删除（2026-05-17 死代码清理），beef 路由测试已不适用", allow_module_level=True)

# ─── Helper: build a test client for a router module ────────────────────────


def make_client(router_module):
    """构建测试客户端。"""
    app = FastAPI()
    router = getattr(router_module, "router", router_module)
    app.include_router(router)
    return TestClient(app)


# ─── Mock objects ─────────────────────────────────────────────────────────────


class MockBeefDB:
    """模拟 beef_crawler.database 模块行为。"""

    @staticmethod
    def query_articles(*args, **kwargs):
        return {"items": [], "total": 0, "page": 1}

    @staticmethod
    def get_all_sources():
        return [{"name": "海关总署"}, {"name": "商务部"}]

    @staticmethod
    def get_filter_options():
        return {"sources": [], "categories": [], "product_types": []}

    @staticmethod
    def get_stats():
        return {"total": 0, "today": 0}

    @staticmethod
    def delete_article(article_id):
        return article_id == 999

    @staticmethod
    def batch_delete_articles(ids):
        return len(ids)

    @staticmethod
    def get_crawl_progress():
        return {"running": False, "completed_spiders": 5, "total_spiders": 5}

    @staticmethod
    def get_crawl_logs(limit=10):
        return []


class MockSched:
    """模拟 beef_crawler.schedulers.article_scheduler。"""

    @staticmethod
    def get_status():
        return {"running": False}

    @staticmethod
    def trigger_manual():
        return {"triggered": True}

    @staticmethod
    def stop_crawl():
        return {"stopped": True}

    @staticmethod
    def start_scheduler(enabled, interval_hours):
        pass


class MockFilterDB:
    @staticmethod
    def get_all_groups():
        return []

    @staticmethod
    def create_group(name, description, keywords, weight, is_exclude):
        return {"id": 1, "name": name}

    @staticmethod
    def update_group(group_id, **kwargs):
        return {"id": group_id, **kwargs}

    @staticmethod
    def delete_group(group_id):
        return group_id == 1

    @staticmethod
    def get_all_spider_configs():
        return []


class MockContentFilter:
    @staticmethod
    def filter_article(article, spider_name=None):
        return True, "测试原因"

    @staticmethod
    def calc_relevance_for_spider(title, spider_name):
        return 10, {"keyword_matches": 2}


class MockAI:
    @staticmethod
    def get_engine_status():
        return {"any_configured": False}

    @staticmethod
    def classify_title(title):
        return {"category": "测试分类"}


# ─── tests/routers/beef/articles.py ────────────────────────────────────────


@pytest.fixture
def articles_client():
    from backend.routers.beef import articles

    return make_client(articles)


class TestBeefArticles:
    """backend.routers.beef.articles 路由测试。"""

    def test_get_articles_default_params(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.get("/api/articles")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_get_articles_with_keyword(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.get("/api/articles?keyword=牛肉&page=2&page_size=10")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_get_sources(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.get("/api/sources")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_get_filter_options(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.get("/api/articles/filter-options")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_get_stats(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.get("/api/stats")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_delete_article_exists(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.delete("/api/articles/999")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_delete_article_not_found(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.delete("/api/articles/1")
            assert response.status_code == 200
            assert response.json()["code"] == -1

    def test_batch_delete_valid(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.post("/api/articles/batch-delete", json={"ids": [1, 2, 3]})
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_batch_delete_empty_ids(self, articles_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = articles_client.post("/api/articles/batch-delete", json={"ids": []})
            assert response.status_code == 200
            assert response.json()["code"] == -1


# ─── tests/routers/beef/crawl.py ─────────────────────────────────────────────


@pytest.fixture
def crawl_client():
    from backend.routers.beef import crawl

    return make_client(crawl)


class TestBeefCrawl:
    """backend.routers.beef.crawl 路由测试。"""

    def test_manual_crawl_success(self, crawl_client):
        with patch("beef_crawler.schedulers.article_scheduler", MockSched):
            response = crawl_client.post("/api/v1/crawl/manual")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_manual_crawl_already_running(self, crawl_client):
        with patch(
            "beef_crawler.schedulers.article_scheduler", types.SimpleNamespace(get_status=lambda: {"running": True})
        ):
            response = crawl_client.post("/api/v1/crawl/manual")
            assert response.status_code == 200
            assert response.json()["code"] == -1

    def test_stop_crawl(self, crawl_client):
        with patch("beef_crawler.schedulers.article_scheduler", MockSched):
            response = crawl_client.post("/api/v1/crawl/stop")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_crawl_status(self, crawl_client):
        with patch("beef_crawler.schedulers.article_scheduler", MockSched), patch("beef_crawler.database", MockBeefDB):
            response = crawl_client.get("/api/v1/crawl/status")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_crawl_logs(self, crawl_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = crawl_client.get("/api/v1/crawl/logs?limit=5")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_crawl_progress(self, crawl_client):
        with patch("beef_crawler.database", MockBeefDB):
            response = crawl_client.get("/api/v1/crawl/progress")
            assert response.status_code == 200
            assert response.json()["code"] == 0


# ─── tests/routers/beef/filter.py ───────────────────────────────────────────


@pytest.fixture
def filter_client():
    from backend.routers.beef import filter

    return make_client(filter)


class TestBeefFilter:
    """backend.routers.beef.filter 路由测试。"""

    def test_list_groups(self, filter_client):
        with patch("beef_crawler.db_modules.filter_db.get_all_groups", MockFilterDB.get_all_groups):
            response = filter_client.get("/api/v1/filter/groups")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_add_group_success(self, filter_client):
        with patch("beef_crawler.db_modules.filter_db.create_group", MockFilterDB.create_group):
            response = filter_client.post("/api/v1/filter/groups", json={"name": "牛肉", "keywords": ["进口"]})
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_add_group_empty_name(self, filter_client):
        response = filter_client.post("/api/v1/filter/groups", json={"name": ""})
        assert response.status_code == 200
        assert response.json()["code"] == -1

    def test_edit_group(self, filter_client):
        with patch("beef_crawler.db_modules.filter_db.update_group", MockFilterDB.update_group):
            response = filter_client.put("/api/v1/filter/groups/1", json={"name": "新名称"})
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_remove_group(self, filter_client):
        with patch("beef_crawler.db_modules.filter_db.delete_group", MockFilterDB.delete_group):
            response = filter_client.delete("/api/v1/filter/groups/1")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_list_spider_configs(self, filter_client):
        with (
            patch("beef_crawler.db_modules.filter_db.get_all_groups", MockFilterDB.get_all_groups),
            patch("beef_crawler.db_modules.filter_db.get_all_spider_configs", MockFilterDB.get_all_spider_configs),
        ):
            response = filter_client.get("/api/v1/filter/spiders")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_preview_filter(self, filter_client):
        with (
            patch("beef_crawler.processors.content_filter.filter_article", MockContentFilter.filter_article),
            patch(
                "beef_crawler.processors.content_filter.calc_relevance_for_spider",
                MockContentFilter.calc_relevance_for_spider,
            ),
        ):
            response = filter_client.post(
                "/api/v1/filter/preview",
                json={"title": "进口牛肉价格上涨", "spider_name": "test"},
            )
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_preview_filter_empty_title(self, filter_client):
        response = filter_client.post("/api/v1/filter/preview", json={"title": ""})
        assert response.status_code == 200
        assert response.json()["code"] == -1

    def test_ai_status(self, filter_client):
        with patch("beef_crawler.ai_classifier.get_engine_status", MockAI.get_engine_status):
            response = filter_client.get("/api/v1/filter/ai/status")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_ai_test_not_configured(self, filter_client):
        with patch("beef_crawler.ai_classifier.get_engine_status", MockAI.get_engine_status):
            response = filter_client.post("/api/v1/filter/ai/test", json={"title": "测试标题"})
            assert response.status_code == 200
            assert response.json()["code"] == -1


# ─── tests/routers/beef/monitor.py ──────────────────────────────────────────


@pytest.fixture
def monitor_client():
    from backend.routers.beef import monitor

    return make_client(monitor)


class MockMonitorSched:
    @staticmethod
    def get_status():
        return {"cifer": {"running": False}, "meat": {"running": False}, "suspended": {"running": False}}

    @staticmethod
    def trigger_manual(spider=None):
        return {}

    @staticmethod
    def restart_scheduler(config):
        return {}

    @staticmethod
    def cancel_crawl(spider):
        return {"cancelled": True, "message": "ok"}


class TestBeefMonitor:
    """backend.routers.beef.monitor 路由测试。"""

    def test_trigger_monitor_crawl(self, monitor_client):
        with patch("beef_crawler.schedulers.monitor_scheduler", MockMonitorSched):
            response = monitor_client.post("/api/v1/monitor/crawl", json={"spider": "cifer_query"})
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_trigger_monitor_crawl_running(self, monitor_client):
        with patch(
            "beef_crawler.schedulers.monitor_scheduler",
            types.SimpleNamespace(get_status=lambda: {"cifer": {"running": True}}),
        ):
            response = monitor_client.post("/api/v1/monitor/crawl", json={})
            assert response.status_code == 200
            assert response.json()["code"] == -1

    def test_get_monitor_status(self, monitor_client):
        with patch("beef_crawler.schedulers.monitor_scheduler", MockMonitorSched):
            response = monitor_client.get("/api/v1/monitor/status")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_cancel_monitor_crawl(self, monitor_client):
        with patch("beef_crawler.schedulers.monitor_scheduler", MockMonitorSched):
            response = monitor_client.post("/api/v1/monitor/cancel", json={"spider": "cifer_query"})
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_cancel_monitor_crawl_missing_spider(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(json=AsyncMock(return_value={}))
        result = asyncio.run(monitor_mod.cancel_monitor_crawl(req))
        assert result["code"] == -1

    def test_get_monitor_enterprises(self, monitor_client):
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                get_all_monitor_enterprises=lambda records: [],
                get_monitor_change_records=lambda: [],
            ),
        ):
            response = monitor_client.get("/api/v1/monitor/enterprises")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_clear_change_records_valid(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(json=AsyncMock(return_value={"source": "海关总署CIFER查询"}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                clear_monitor_change_records=lambda source=None: 5,
            ),
        ):
            result = asyncio.run(monitor_mod.clear_monitor_change_records(req))
            assert result["code"] == 0

    def test_clear_change_records_all(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(json=AsyncMock(return_value={"source": "all"}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                clear_monitor_change_records=lambda source=None: 10,
            ),
        ):
            result = asyncio.run(monitor_mod.clear_monitor_change_records(req))
            assert result["code"] == 0

    def test_clear_change_records_invalid_source(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(json=AsyncMock(return_value={"source": "invalid"}))
        result = asyncio.run(monitor_mod.clear_monitor_change_records(req))
        assert result["code"] == -1

    def test_get_schedule_config(self, monitor_client):
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                get_monitor_schedule_config=lambda: {"enabled": True},
            ),
        ):
            response = monitor_client.get("/api/v1/monitor/schedule/config")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_save_schedule_config(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(
            json=AsyncMock(
                return_value={
                    "enabled": True,
                    "interval_hours": 12,
                    "cifer_enabled": True,
                    "cifer_interval_hours": 12,
                    "meat_enabled": True,
                    "meat_interval_hours": 12,
                    "suspended_enabled": True,
                    "suspended_interval_hours": 12,
                }
            )
        )
        mock_db = types.SimpleNamespace(save_monitor_schedule_config=lambda *a, **k: None)
        with (
            patch("beef_crawler.database", mock_db),
            patch("beef_crawler.schedulers.monitor_scheduler", MockMonitorSched),
        ):
            result = asyncio.run(monitor_mod.save_monitor_schedule_config(req))
            assert result["code"] == 0

    def test_save_schedule_config_invalid_interval(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(
            json=AsyncMock(
                return_value={
                    "enabled": True,
                    "interval_hours": 7,
                    "cifer_interval_hours": 7,
                    "meat_interval_hours": 7,
                    "suspended_interval_hours": 7,
                }
            )
        )
        result = asyncio.run(monitor_mod.save_monitor_schedule_config(req))
        assert result["code"] == -1

    def test_batch_delete_enterprises(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(json=AsyncMock(return_value={"ids": [1, 2, 3]}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                batch_delete_monitor_enterprises=lambda ids: len(ids),
            ),
        ):
            result = asyncio.run(monitor_mod.batch_delete_monitor_enterprises(req))
            assert result["code"] == 0

    def test_batch_delete_enterprises_empty(self):
        """直接调用以规避 request.json() coroutine。"""
        from backend.routers.beef import monitor as monitor_mod

        req = types.SimpleNamespace(json=AsyncMock(return_value={"ids": []}))
        result = asyncio.run(monitor_mod.batch_delete_monitor_enterprises(req))
        assert result["code"] == -1


# ─── tests/routers/beef/system_router.py ────────────────────────────────────


@pytest.fixture
def system_router_client():
    from backend.routers.beef import system_router

    return make_client(system_router)


class TestBeefSystemRouter:
    """backend.routers.beef.system_router 路由测试。

    POST 路由使用 request.json()，FastAPI 0.135+ 中是 async。
    注意：system_router 是 APIRouter 对象在 __init__.py 中，需要通过 sys.modules 访问模块。
    """

    def _get_mod(self):
        import sys

        return sys.modules["backend.routers.beef.system_router"]

    def test_get_scheduler_config(self, system_router_client):
        with patch("beef_crawler.database", types.SimpleNamespace(get_scheduler_config=lambda: {"enabled": True})):
            response = system_router_client.get("/api/scheduler/config")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_save_scheduler_config_invalid_interval(self):
        """参数校验失败：interval_hours 无效。"""
        mod = self._get_mod()
        req = types.SimpleNamespace(json=AsyncMock(return_value={"enabled": True, "interval_hours": 5}))
        result = asyncio.run(mod.save_scheduler_config(req))
        assert result["code"] == -1

    def test_save_scheduler_config_proxy_no_url(self):
        """启用代理但未填写 URL。"""
        mod = self._get_mod()
        req = types.SimpleNamespace(
            json=AsyncMock(return_value={"enabled": True, "interval_hours": 6, "proxy_enabled": True, "proxy_url": ""})
        )
        result = asyncio.run(mod.save_scheduler_config(req))
        assert result["code"] == -1

    def test_save_scheduler_config_bad_proxy_url(self):
        """代理地址格式错误。"""
        mod = self._get_mod()
        req = types.SimpleNamespace(
            json=AsyncMock(
                return_value={"enabled": True, "interval_hours": 6, "proxy_enabled": True, "proxy_url": "ftp://bad"}
            )
        )
        result = asyncio.run(mod.save_scheduler_config(req))
        assert result["code"] == -1

    def test_get_spider_schedules(self, system_router_client):
        with (
            patch("beef_crawler.database", types.SimpleNamespace(get_spider_schedules=lambda: [])),
            patch("beef_crawler.spider_registry.ARTICLE_SPIDER_NAMES", ["spider_a"]),
        ):
            response = system_router_client.get("/api/spiders/schedules")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_update_spider_schedule_invalid_spider(self, system_router_client):
        with patch("beef_crawler.spider_registry.ARTICLE_SPIDER_NAMES", []):
            response = system_router_client.post(
                "/api/spiders/schedule/unknown", json={"enabled": True, "interval_hours": 6}
            )
            assert response.status_code == 200
            assert response.json()["code"] == -1

    def test_init_spider_schedules(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        mod = self._get_mod()
        req = types.SimpleNamespace(json=AsyncMock(return_value={"default_interval_hours": 6}))
        with patch("beef_crawler.database", types.SimpleNamespace(init_spider_schedules=lambda *a, **k: None)):
            result = asyncio.run(mod.init_spider_schedules(req))
            assert result["code"] == 0

    def test_translate_status(self, system_router_client):
        import sys as _sys

        mock_trans = types.SimpleNamespace(get_engine_status=lambda: {})
        orig = _sys.modules.get("beef_crawler.translator")
        _sys.modules["beef_crawler.translator"] = mock_trans
        try:
            response = system_router_client.get("/api/translate/status")
            assert response.status_code == 200
            assert response.json()["code"] == 0
        finally:
            if orig:
                _sys.modules["beef_crawler.translator"] = orig
            else:
                _sys.modules.pop("beef_crawler.translator", None)

    def test_translate_test(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        import importlib

        mod = importlib.import_module("backend.routers.beef.system_router")
        import sys as _sys

        req = types.SimpleNamespace(json=AsyncMock(return_value={"text": "Beef price"}))
        mock_trans = types.SimpleNamespace(
            translate_to_zh=lambda text: f"[翻译] {text}",
            get_engine_status=lambda: {},
        )
        orig = _sys.modules.get("beef_crawler.translator")
        _sys.modules["beef_crawler.translator"] = mock_trans
        try:
            result = asyncio.run(mod.translate_test(req))
            assert result["code"] == 0
        finally:
            if orig:
                _sys.modules["beef_crawler.translator"] = orig
            else:
                _sys.modules.pop("beef_crawler.translator", None)


# ─── tests/routers/beef/wechat.py ────────────────────────────────────────────


@pytest.fixture
def wechat_client():
    from backend.routers.beef import wechat

    return make_client(wechat)


class TestBeefWechat:
    """backend.routers.beef.wechat 路由测试。"""

    def test_get_wechat_config(self, wechat_client):
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(get_wechat_config=lambda: {"configured": True, "cookie": "xxx", "token": "yyy"}),
        ):
            response = wechat_client.get("/api/v1/wechat/config")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_save_wechat_config_missing_cookie(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        from backend.routers.beef import wechat

        req = types.SimpleNamespace(json=AsyncMock(return_value={"cookie": "c"}))
        result = asyncio.run(wechat.save_wechat_config(req))
        assert result["code"] == -1

    def test_test_wechat_not_configured(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        from backend.routers.beef import wechat

        req = types.SimpleNamespace(json=AsyncMock(return_value={}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                get_wechat_config=lambda: {"configured": False, "cookie": "", "token": ""},
            ),
        ):
            result = asyncio.run(wechat.test_wechat_config(req))
            assert result["code"] == -1

    def test_get_wechat_accounts(self, wechat_client):
        with patch("beef_crawler.database", types.SimpleNamespace(get_wechat_accounts=lambda: [])):
            response = wechat_client.get("/api/v1/wechat/accounts")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_add_wechat_account(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        from backend.routers.beef import wechat

        req = types.SimpleNamespace(json=AsyncMock(return_value={"name": "测试", "gh_id": "gh_1"}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                add_wechat_account=lambda name, gh_id: {"id": 1},
            ),
        ):
            result = asyncio.run(wechat.add_wechat_account(req))
            assert result["code"] == 0

    def test_add_wechat_account_missing(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        from backend.routers.beef import wechat

        req = types.SimpleNamespace(json=AsyncMock(return_value={"name": "测试"}))
        result = asyncio.run(wechat.add_wechat_account(req))
        assert result["code"] == -1

    def test_delete_wechat_account(self, wechat_client):
        with patch("beef_crawler.database", types.SimpleNamespace(delete_wechat_account=lambda id: True)):
            response = wechat_client.delete("/api/v1/wechat/accounts/1")
            assert response.status_code == 200
            assert response.json()["code"] == 0

    def test_delete_wechat_account_not_found(self, wechat_client):
        with patch("beef_crawler.database", types.SimpleNamespace(delete_wechat_account=lambda id: False)):
            response = wechat_client.delete("/api/v1/wechat/accounts/999")
            assert response.status_code == 200
            assert response.json()["code"] == -1

    def test_toggle_wechat_account(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        from backend.routers.beef import wechat

        req = types.SimpleNamespace(json=AsyncMock(return_value={"enabled": True}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                update_wechat_account_enabled=lambda id, e: True,
            ),
        ):
            result = asyncio.run(wechat.toggle_wechat_account(1, req))
            assert result["code"] == 0

    def test_toggle_wechat_account_not_found(self):
        """直接调用函数以规避 request.json() coroutine 问题。"""
        from backend.routers.beef import wechat

        req = types.SimpleNamespace(json=AsyncMock(return_value={"enabled": True}))
        with patch(
            "beef_crawler.database",
            types.SimpleNamespace(
                update_wechat_account_enabled=lambda id, e: False,
            ),
        ):
            result = asyncio.run(wechat.toggle_wechat_account(999, req))
            assert result["code"] == -1
