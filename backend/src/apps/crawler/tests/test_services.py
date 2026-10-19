"""Crawler 领域 - 服务测试"""

import asyncio
import json
import sys
import types
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from backend.src.apps.crawler.domain import services as crawler_services
from backend.src.apps.crawler.domain.entities import Article, CrawlTask, DataSource
from backend.src.apps.crawler.domain.services import (
    ArticleFilterService,
    CrawlTaskService,
    DataSourceService,
    MooketAuthService,
)
from backend.src.apps.crawler.domain.value_objects import FilterCriteria


class TestArticleFilterService(unittest.TestCase):
    """文章过滤服务测试"""

    def test_filter_articles_by_keyword(self):
        """测试根据关键词过滤文章"""
        articles = [
            Article(id=1, title="Python 教程", content="Python 是一门编程语言"),
            Article(id=2, title="Java 教程", content="Java 是一门编程语言"),
            Article(id=3, title="测试文档", content="这是测试内容"),
        ]

        criteria = FilterCriteria(keywords=["Python"])
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, 1)

    def test_deduplicate_articles(self):
        """测试去重文章"""
        articles = [
            Article(id=1, title="文章1", url="http://example.com/1"),
            Article(id=2, title="文章2", url="http://example.com/2"),
            Article(id=3, title="文章3", url="http://example.com/1"),  # 重复URL
        ]

        unique = ArticleFilterService.deduplicate_articles(articles)
        self.assertEqual(len(unique), 2)

    def test_filter_by_date_range(self):
        """测试根据日期范围过滤"""
        articles = [
            Article(id=1, title="文章1", publish_time=datetime(2024, 1, 1)),
            Article(id=2, title="文章2", publish_time=datetime(2024, 6, 15)),
            Article(id=3, title="文章3", publish_time=datetime(2024, 12, 31)),
        ]

        criteria = FilterCriteria(
            date_from=datetime(2024, 6, 1),
            date_to=datetime(2024, 6, 30),
        )
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, 2)

    def test_filter_by_category(self):
        """测试根据分类过滤"""
        articles = [
            Article(id=1, title="文章1", category="技术"),
            Article(id=2, title="文章2", category="生活"),
            Article(id=3, title="文章3", category="技术"),
        ]

        criteria = FilterCriteria(categories=["技术"])
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 2)

    def test_filter_by_min_length(self):
        """测试根据最小长度过滤"""
        articles = [
            Article(id=1, title="文章1", content="短"),
            Article(id=2, title="文章2", content="这是一篇长文章"),
        ]

        criteria = FilterCriteria(min_length=5)
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, 2)


class TestCrawlTaskService(unittest.TestCase):
    """爬取任务服务测试"""

    def test_validate_valid_task(self):
        """测试验证有效任务"""
        task = CrawlTask(name="测试任务", source="http://example.com")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertTrue(valid)
        self.assertEqual(error, "")

    def test_validate_task_without_name(self):
        """测试验证无名称任务"""
        task = CrawlTask(name="", source="http://example.com")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertFalse(valid)
        self.assertIn("名称", error)

    def test_validate_task_without_source(self):
        """测试验证无来源任务"""
        task = CrawlTask(name="测试任务", source="")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertFalse(valid)
        self.assertIn("数据源", error)

    def test_validate_task_with_invalid_status(self):
        """测试验证无效状态"""
        task = CrawlTask(name="测试任务", source="http://example.com", status="invalid")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertFalse(valid)
        self.assertIn("状态", error)

    def test_can_start_pending_task(self):
        """测试可以开始待处理任务"""
        task = CrawlTask(name="测试任务", source="http://example.com", status="pending")
        can_start, reason = CrawlTaskService.can_start(task)
        self.assertTrue(can_start)

    def test_cannot_start_running_task(self):
        """测试无法开始运行中任务"""
        task = CrawlTask(name="测试任务", source="http://example.com", status="running")
        can_start, reason = CrawlTaskService.can_start(task)
        self.assertFalse(can_start)
        self.assertIn("正在运行", reason)


class TestDataSourceService(unittest.TestCase):
    """数据源服务测试"""

    def test_validate_valid_source(self):
        """测试验证有效数据源"""
        source = DataSource(name="测试来源", url="http://example.com")
        valid, error = DataSourceService.validate_source(source)
        self.assertTrue(valid)

    def test_validate_source_without_name(self):
        """测试验证无名称数据源"""
        source = DataSource(name="", url="http://example.com")
        valid, error = DataSourceService.validate_source(source)
        self.assertFalse(valid)
        self.assertIn("名称", error)

    def test_validate_source_without_url(self):
        """测试验证无URL数据源"""
        source = DataSource(name="测试来源", url="")
        valid, error = DataSourceService.validate_source(source)
        self.assertFalse(valid)
        self.assertIn("URL", error)

    def test_validate_source_with_invalid_type(self):
        """测试验证无效类型数据源"""
        source = DataSource(name="测试来源", url="http://example.com", source_type="invalid")
        valid, error = DataSourceService.validate_source(source)
        self.assertFalse(valid)
        self.assertIn("类型", error)

    def test_is_enabled(self):
        """测试是否启用"""
        source = DataSource(name="测试来源", url="http://example.com", enabled=True)
        self.assertTrue(DataSourceService.is_enabled(source))

        source.enabled = False
        self.assertFalse(DataSourceService.is_enabled(source))


class TestMooketAuthService(unittest.TestCase):
    """牧集认证服务测试"""

    def test_start_manual_browser_login_returns_and_writes_running_status(self):
        """manual-login：后台线程启动浏览器（测试打桩 Thread），立即返回成功并写入 running 状态。

        回归 case：该端点曾直接调用 manual_sms_login(phone, "")，把空验证码
        发给牧集 verify API，必然 400「验证码错误」。
        """
        with mock.patch.object(crawler_services.threading, "Thread") as thread_cls:
            result = MooketAuthService.start_manual_browser_login("13800000000")

        self.assertTrue(result["success"])
        # 浏览器必须在后台线程启动，请求立即返回不阻塞
        thread_cls.assert_called_once()
        self.assertTrue(thread_cls.call_args.kwargs.get("daemon"))

        status = MooketAuthService.get_qrcode_status()
        self.assertTrue(status["running"])
        self.assertEqual(status["status"], "running")

    def test_start_manual_browser_login_does_not_call_sms_verify_api(self):
        """manual-login 不得再走空验证码的 SMS verify API 路径。"""
        with (
            mock.patch.object(crawler_services.threading, "Thread"),
            mock.patch.object(MooketAuthService, "manual_sms_login") as sms_mock,
        ):
            result = MooketAuthService.start_manual_browser_login("")

        self.assertTrue(result["success"])
        sms_mock.assert_not_called()


class _FakeSyncLocator:
    def count(self):
        return 0


class _FakeSyncPage:
    """打桩 Playwright 同步 page。类属性 token/storage 可由用例覆载，
    模拟站点不同 token 键名（MUJI_access_token / MUJI_ERP_access_token）。"""

    token = "tok-abc123"
    storage = {"MUJI_access_token": "tok-abc123", "MUJI_ERP_userID": "42"}

    def __init__(self):
        self.url = "https://web.mooket.com/login"
        self.evaluate_calls = []

    @property
    def locator(self):
        return _FakeSyncLocator()

    def goto(self, *args, **kwargs):
        pass

    def evaluate(self, script, arg=None):
        self.evaluate_calls.append(script)
        # 注意：全量捕获脚本里同样含 localStorage.getItem(key)，
        # 必须先用 key(i) 遍历特征区分「全量捕获」与「token 探测」
        if "sessionStorage.key" in script:
            return {"skey": "sval"}
        if "localStorage.key" in script:
            return dict(self.storage)
        if "getItem" in script:
            return self.token
        return None


class _FakeSyncContext:
    def __init__(self):
        self.page = _FakeSyncPage()

    def new_page(self):
        return self.page

    def cookies(self):
        return [{"name": "c1", "value": "v1", "domain": ".mooket.com", "path": "/"}]

    def storage_state(self):
        return {
            "cookies": [{"name": "session", "value": "sess-xyz", "domain": ".mooket.com", "path": "/"}],
            "origins": [
                {
                    "origin": "https://web.mooket.com",
                    "localStorage": [{"name": "MUJI_ERP_isLogin", "value": "1"}],
                },
                {
                    "origin": "https://evil.example.com",
                    "localStorage": [{"name": "SHOULD_NOT_APPEAR", "value": "x"}],
                },
            ],
        }


class _FakeSyncBrowser:
    def new_context(self, **kwargs):
        return _FakeSyncContext()

    def close(self):
        pass


class _FakeChromium:
    def launch(self, **kwargs):
        return _FakeSyncBrowser()


class _FakePlaywright:
    chromium = _FakeChromium()


class _FakeSyncPlaywrightCM:
    def __enter__(self):
        return _FakePlaywright()

    def __exit__(self, *args):
        return False


class _SyncThread:
    """测试专用：start() 同步执行 target，不起真后台线程"""

    def __init__(self, target=None, daemon=None, name=None, args=(), kwargs=None):
        self._target = target
        self._args = args
        self._kwargs = kwargs or {}
        self.started = False

    def start(self):
        self.started = True
        if self._target:
            self._target(*self._args, **self._kwargs)

    def join(self, timeout=None):
        pass


class _FakeAsyncContext:
    def __init__(self):
        self.added_cookies = None

    async def add_cookies(self, cookies):
        self.added_cookies = cookies


class _FakeAsyncLocator:
    def __init__(self, count=0):
        self._count = count

    async def count(self):
        return self._count


class _FakeAsyncPage:
    def __init__(self):
        # 非登录页 URL：inject_auth 末尾的 is_login_page 探测（2026-10-19）
        # 命中 /login 即判认证失效，这里必须给一个登录后的地址
        self.url = "https://web.mooket.com/home"
        self.stored = {}
        self.context = _FakeAsyncContext()

    @property
    def locator(self):
        return _FakeAsyncLocator(0)

    async def goto(self, *args, **kwargs):
        pass

    async def wait_for_timeout(self, ms):
        pass

    async def evaluate(self, script, items=None):
        if items is not None:
            self.stored.update(items)
        return None


class TestMooketManualBrowserLoginPersistence(unittest.TestCase):
    """手动浏览器登录的认证数据保存链路（全打桩，不起真浏览器）

    验证「用户在弹出浏览器里完成登录后，认证数据能否正确保存并被爬虫消费」：
    捕获 → 合并 storage_state origins → access_token 兼容补齐 → 写
    mooket_auth.json → 状态 completed → 爬虫端 inject_auth 原样读回使用。
    """

    def _stub_manual_login(self):
        """打桩 playwright.sync_api（services 内函数级 import）+ 同步线程。
        返回需 with 的 patch 上下文；测试环境无需安装 playwright 包。"""
        fake_pw = types.ModuleType("playwright")
        fake_sync_api = types.ModuleType("playwright.sync_api")
        fake_sync_api.sync_playwright = lambda: _FakeSyncPlaywrightCM()
        fake_pw.sync_api = fake_sync_api
        return (
            mock.patch(
                "backend.src.apps.crawler.domain.services.threading",
                types.SimpleNamespace(Thread=_SyncThread),
            ),
            mock.patch.dict(sys.modules, {"playwright": fake_pw, "playwright.sync_api": fake_sync_api}),
        )

    def test_auth_data_persisted_and_consumable_by_crawler(self):
        from backend.src.shared.common.db_path import get_db_path

        thread_patch, pw_patch = self._stub_manual_login()
        with thread_patch, pw_patch:
            result = MooketAuthService.start_manual_browser_login("22644212509")

        self.assertTrue(result["success"])

        # 1. 认证文件落盘
        auth_file = Path(get_db_path("mooket_auth.json"))
        self.assertTrue(auth_file.exists(), f"认证文件未写入: {auth_file}")
        auth = json.loads(auth_file.read_text(encoding="utf-8"))

        # 2. 结构与爬虫消费端 mooket_auth.inject_auth 期望的三键一致
        for key in ("cookies", "localStorage", "sessionStorage", "captured_at"):
            self.assertIn(key, auth)
        self.assertEqual(auth["phone"], "22644212509")
        self.assertEqual(auth["method"], "manual_browser")

        # 3. localStorage 捕获 + origins 合并 + 跨域 origin 过滤
        self.assertEqual(auth["localStorage"]["MUJI_access_token"], "tok-abc123")
        self.assertEqual(auth["localStorage"]["MUJI_ERP_userID"], "42")
        self.assertIn("MUJI_ERP_isLogin", auth["localStorage"])
        self.assertNotIn("SHOULD_NOT_APPEAR", auth["localStorage"])
        # MUJI_access_token 兼容补齐
        self.assertEqual(auth["localStorage"]["access_token"], "tok-abc123")
        self.assertEqual(auth["sessionStorage"], {"skey": "sval"})
        self.assertEqual(auth["cookies"][0]["name"], "session")

        # 4. 状态文件 completed
        status = MooketAuthService.get_qrcode_status()
        self.assertEqual(status["status"], "completed")
        self.assertIn("已保存", status["message"])

        # 5. 爬虫消费端 round-trip：load_auth + inject_auth 原样消费
        # （跨 app 引用统一走 facade，见 ADR-016 / architecture_gate）
        from backend.services.business_crawler_facade import inject_auth, load_auth

        loaded = load_auth()
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["localStorage"]["MUJI_ERP_userID"], "42")

        page = _FakeAsyncPage()
        ctx = _FakeAsyncContext()
        ok = asyncio.run(inject_auth(page, ctx, lambda _m: None))
        self.assertTrue(ok)
        self.assertEqual(ctx.added_cookies[0]["name"], "session")
        self.assertEqual(page.stored.get("MUJI_ERP_userID"), "42")
        self.assertEqual(page.stored.get("access_token"), "tok-abc123")
        self.assertEqual(page.stored.get("MUJI_ERP_isLogin"), "1")
        self.assertNotIn("SHOULD_NOT_APPEAR", page.stored)

    def test_legacy_erp_token_key_also_detected_and_persisted(self):
        """站点旧键名 MUJI_ERP_access_token（2026-04 抓包实测的键名）也要能：
        登录态探测命中 → access_token 兼容补齐 → 正常落盘 completed。"""
        from backend.src.shared.common.db_path import get_db_path

        thread_patch, pw_patch = self._stub_manual_login()
        with (
            thread_patch,
            pw_patch,
            mock.patch.object(_FakeSyncPage, "token", "tok-erp"),
            mock.patch.object(
                _FakeSyncPage,
                "storage",
                {"MUJI_ERP_access_token": "tok-erp", "MUJI_ERP_userID": "42"},
            ),
        ):
            result = MooketAuthService.start_manual_browser_login("22644212509")

        self.assertTrue(result["success"])

        auth_file = Path(get_db_path("mooket_auth.json"))
        self.assertTrue(auth_file.exists(), f"认证文件未写入: {auth_file}")
        auth = json.loads(auth_file.read_text(encoding="utf-8"))
        self.assertEqual(auth["localStorage"]["MUJI_ERP_access_token"], "tok-erp")
        self.assertEqual(auth["localStorage"]["access_token"], "tok-erp")

        status = MooketAuthService.get_qrcode_status()
        self.assertEqual(status["status"], "completed")


if __name__ == "__main__":
    unittest.main()
