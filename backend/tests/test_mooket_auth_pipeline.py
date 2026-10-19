"""牧集登录认证管线回归测试（2026-10-19「网站自动退出登录」修复批次）

覆盖四个修复点：
1. 统一保存出口：save_auth 的最小完整集校验（残格式拒绝覆盖 + 保住旧文件）
2. session 闭环：session manager 的持久 worker loop + TTL 清理
3. 断链修复：business_crawler_facade 能解析出扫码登录所需的 stealth 符号
4. 契约对齐：MooketSmsResponse 带 session_id 字段

隔离说明：所有落盘均走 conftest 重定向的 ART_DATA_DIR（backend/conftest.py
在 import 任何项目模块前设置），不触碰生产 data/crawler/mooket_auth.json。
"""

import json
import time
import unittest

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth import (
    _AUTH_FILE,
    save_auth,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_login_session import (
    SESSION_TTL_SECONDS,
    MooketLoginSession,
    mooket_login_session_manager,
)


class TestSaveAuthUnifiedExit(unittest.TestCase):
    """修复 1：save_auth 统一出口的完整集校验"""

    def setUp(self):
        # 记录旧内容，tearDown 恢复，保证用例间互不污染
        self._had_old = _AUTH_FILE.exists()
        self._old_content = _AUTH_FILE.read_text(encoding="utf-8") if self._had_old else None

    def tearDown(self):
        if self._had_old:
            _AUTH_FILE.write_text(self._old_content, encoding="utf-8")
        elif _AUTH_FILE.exists():
            _AUTH_FILE.unlink()

    def _valid_auth(self):
        return {
            "cookies": [{"name": "session", "value": "s", "domain": ".mooket.com", "path": "/"}],
            "localStorage": {"MUJI_access_token": "tok-1", "MUJI_ERP_userID": "42"},
            "sessionStorage": {},
            "captured_at": "2026-10-19T00:00:00",
            "phone": "22644212509",
            "method": "test",
        }

    def test_complete_auth_is_saved(self):
        """含已知 token 键的完整认证正常落盘"""
        ok = save_auth(self._valid_auth())
        self.assertTrue(ok)
        saved = json.loads(_AUTH_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved["localStorage"]["MUJI_access_token"], "tok-1")
        self.assertEqual(saved["method"], "test")

    def test_cookies_only_auth_is_saved(self):
        """无 token 键但有 cookies 也算完整（站点可能只用 cookie 会话）"""
        auth = self._valid_auth()
        auth["localStorage"] = {"MUJI_ERP_userID": "42"}
        self.assertTrue(save_auth(auth))

    def test_bare_token_dict_is_saved(self):
        """{"token": ...} 单键也过最小集（DOM 监听/API 直登路径的底线）"""
        auth = self._valid_auth()
        auth["cookies"] = []
        auth["localStorage"] = {"token": "tok-only"}
        self.assertTrue(save_auth(auth))

    def test_incomplete_auth_is_rejected_and_old_file_preserved(self):
        """残格式（无 token 键无 cookies）拒绝覆盖，旧有效文件原样保住。

        回归 case：2026-10 网站自动退出登录后，多条登录路径写入
        {"localStorage": {"token": ...}} 之类残数据，把 4 月以来的有效
        认证静默覆盖，导致「重新登录后注入仍然失败」的死循环。
        """
        self.assertTrue(save_auth(self._valid_auth()))
        old = _AUTH_FILE.read_text(encoding="utf-8")

        rejected = save_auth(
            {
                "cookies": [],
                "localStorage": {"foo": "bar", "MUJI_ERP_userID": "42"},
                "sessionStorage": {},
                "captured_at": "2026-10-19T00:00:00",
                "method": "bad",
            }
        )

        self.assertFalse(rejected)
        self.assertEqual(_AUTH_FILE.read_text(encoding="utf-8"), old, "旧认证文件被残格式覆盖了")

    def test_empty_auth_is_rejected(self):
        """空数据拒绝"""
        self.assertFalse(save_auth({"cookies": [], "localStorage": {}, "sessionStorage": {}}))


class TestSessionManagerWorkerLoop(unittest.TestCase):
    """修复 2：session manager 持久 worker loop + TTL"""

    def test_run_on_worker_executes_coroutine(self):
        """run_on_worker 在持久 loop 上跑协程并返回结果"""
        import asyncio

        async def _add():
            await asyncio.sleep(0)
            return 40 + 2

        self.assertEqual(mooket_login_session_manager.run_on_worker(_add(), timeout=10), 42)

    def test_worker_loop_is_reused(self):
        """两次取到同一个 loop（跨 HTTP 请求复用的前提）"""
        loop1 = mooket_login_session_manager.worker_loop()
        loop2 = mooket_login_session_manager.worker_loop()
        self.assertIs(loop1, loop2)
        self.assertFalse(loop1.is_closed())

    def test_expired_sessions_cleaned_on_create(self):
        """TTL 过期会话在 create 时被惰性清理"""
        manager = mooket_login_session_manager
        expired_id = "expired-session-test"
        fresh_id = "fresh-session-test"
        with manager._lock:
            manager._sessions[expired_id] = MooketLoginSession(
                session_id=expired_id,
                browser=None,
                context=None,
                page=None,
                phone="",
                playwright=None,
                created_at=time.time() - SESSION_TTL_SECONDS - 10,
            )
            manager._sessions[fresh_id] = MooketLoginSession(
                session_id=fresh_id,
                browser=None,
                context=None,
                page=None,
                phone="",
                playwright=None,
                created_at=time.time(),
            )
        try:
            # 触发 create（资源全为 None 的假会话，清理路径幂等）
            created_id = manager.create_session(browser=None, context=None, page=None, phone="", playwright=None)
            with manager._lock:
                self.assertNotIn(expired_id, manager._sessions, "过期会话未被清理")
                self.assertIn(fresh_id, manager._sessions, "未过期会话被误清")
                self.assertIn(created_id, manager._sessions, "新会话未登记")
        finally:
            with manager._lock:
                manager._sessions.pop(expired_id, None)
                manager._sessions.pop(fresh_id, None)
                manager._sessions.pop(created_id, None)


class TestFacadeSymbolResolution(unittest.TestCase):
    """修复 3：facade 断链符号必须可解析（扫码登录主路径的前提）"""

    def test_stealth_context_symbols_resolvable(self):
        """init_stealth_browser_context(_sync) 经 facade 可取到且可调用。"""
        from backend.services import business_crawler_facade as facade

        async_fn = facade.init_stealth_browser_context
        sync_fn = facade.init_stealth_browser_context_sync
        self.assertTrue(callable(async_fn))
        self.assertTrue(callable(sync_fn))

    def test_auth_and_crawler_symbols_resolvable(self):
        """save_auth / MooketCrawler / session manager 经 facade 可取到。"""
        from backend.services import business_crawler_facade as facade

        self.assertTrue(callable(facade.save_auth))
        self.assertTrue(callable(facade.MooketCrawler))
        self.assertIsNotNone(facade.mooket_login_session_manager)


class TestSmsResponseContract(unittest.TestCase):
    """修复 2 契约对齐：MooketSmsResponse 必须带 session_id（前端 TS 类型已期望）"""

    def test_sms_response_has_session_id(self):
        from backend.src.apps.crawler.api.schemas import MooketSmsResponse

        resp = MooketSmsResponse(success=True, message="ok", session_id="sess-1", ttl_seconds=600)
        self.assertEqual(resp.session_id, "sess-1")
        self.assertEqual(resp.ttl_seconds, 600)


if __name__ == "__main__":
    unittest.main()
