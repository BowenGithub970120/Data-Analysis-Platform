"""爬虫领域 - 领域服务"""

import asyncio
import base64 as _base64
import io as _io
import json as _json
import logging
import threading
from datetime import datetime
from pathlib import Path

from backend.src.shared.core.ssrf import guarded_httpx_client

from .entities import Article, CrawlTask, DataSource
from .value_objects import FilterCriteria

logger = logging.getLogger(__name__)


class ArticleFilterService:
    """文章过滤服务"""

    @staticmethod
    def filter_articles(articles: list[Article], criteria: FilterCriteria) -> list[Article]:
        """根据条件过滤文章

        Args:
            articles: 文章列表
            criteria: 过滤条件

        Returns:
            过滤后的文章列表
        """
        return [article for article in articles if criteria.matches(article)]

    @staticmethod
    def deduplicate_articles(articles: list[Article]) -> list[Article]:
        """去重文章（根据URL）

        Args:
            articles: 文章列表

        Returns:
            去重后的文章列表
        """
        seen_urls = set()
        unique_articles = []

        for article in articles:
            if article.url and article.url not in seen_urls:
                seen_urls.add(article.url)
                unique_articles.append(article)

        return unique_articles


class CrawlTaskService:
    """爬取任务服务"""

    @staticmethod
    def validate_task(task: CrawlTask) -> tuple[bool, str]:
        """验证任务

        Args:
            task: 爬取任务

        Returns:
            (是否有效, 错误信息)
        """
        if not task.name:
            return False, "任务名称不能为空"

        if not task.source:
            return False, "数据源不能为空"

        valid_statuses = ["pending", "running", "completed", "failed"]
        if task.status not in valid_statuses:
            return False, f"无效的状态: {task.status}"

        return True, ""

    @staticmethod
    def can_start(task: CrawlTask) -> tuple[bool, str]:
        """检查任务是否可以开始

        Args:
            task: 爬取任务

        Returns:
            (是否可以开始, 原因)
        """
        if task.status == "running":
            return False, "任务正在运行中"

        if task.status == "completed":
            return False, "任务已完成"

        return True, ""


class DataSourceService:
    """数据源服务"""

    @staticmethod
    def validate_source(source: DataSource) -> tuple[bool, str]:
        """验证数据源

        Args:
            source: 数据源

        Returns:
            (是否有效, 错误信息)
        """
        if not source.name:
            return False, "数据源名称不能为空"

        if not source.url:
            return False, "数据源URL不能为空"

        valid_types = ["web", "api", "rss"]
        if source.source_type not in valid_types:
            return False, f"无效的源类型: {source.source_type}"

        return True, ""

    @staticmethod
    def is_enabled(source: DataSource) -> bool:
        """检查数据源是否启用

        Args:
            source: 数据源

        Returns:
            是否启用
        """
        return source.enabled


# ── 爬虫进程管理服务 ─────────────────────────────────────────────────────────


# CrawlerProcessService 已迁至 infrastructure/process_service.py（进程管理属基础设施
# 职责，非纯领域逻辑；ADR-029 WARN 治理）。此处保留 re-export 供既有调用方使用。
from backend.src.apps.crawler.infrastructure.process_service import CrawlerProcessService  # noqa: E402, F401

_MOOKET_API_BASE = "https://gateway.mujidigital.com"
_MOOKET_SCAN_URL = "https://web.mooket.com/login"


class MooketAuthService:
    """
    牧集登录认证服务（DDD 域服务）

    封装所有牧集登录相关的 Playwright/浏览器自动化逻辑。
    """

    # ── 二维码登录 ──────────────────────────────────────────────────────────

    @staticmethod
    def get_qrcode_status() -> dict:
        """获取扫码登录状态"""
        try:
            from backend.src.shared.common.db_path import get_db_path as _get_db_path

            status_file = Path(_get_db_path("mooket_qrcode_status.json"))

            if not status_file.exists():
                return {"running": False, "status": None, "message": "未启动扫码登录"}

            data = _json.loads(status_file.read_text(encoding="utf-8"))
            return {
                "running": True,
                "status": data.get("status"),
                "message": data.get("message"),
                "uuid": data.get("uuid"),
                "updated_at": data.get("updated_at"),
            }
        except Exception as e:
            logger.warning(f"获取扫码状态失败: {e}")
            return {"running": False, "status": None, "message": f"获取状态失败: {e}"}

    @staticmethod
    def get_qrcode_image() -> tuple[str, str]:
        """
        生成牧集扫码登录二维码图片，返回 (base64_data_url, uuid)。

        Raises:
            Exception: 二维码生成失败
        """
        try:
            import qrcode
        except ImportError as e:
            raise RuntimeError("QR code library not installed") from e

        try:
            with guarded_httpx_client(timeout=15) as client:
                resp = client.post(
                    f"{_MOOKET_API_BASE}/uac/api/login/qrcode",
                    json={},
                    headers={
                        "Content-Type": "application/json",
                        "Referer": "https://web.mooket.com/",
                        "Origin": "https://web.mooket.com",
                    },
                )
                result_data = resp.json()

            uuid = (result_data.get("result") or {}).get("uuid") or result_data.get("uuid") or ""
            if not uuid:
                raise RuntimeError(f"创建扫码会话失败: {result_data}")

            scan_url = f"{_MOOKET_SCAN_URL}?redirect=/marketTrends/index&uuid={uuid}"

            qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=2)
            qr.add_data(scan_url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = _io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            image_b64 = _base64.b64encode(buf.read()).decode()

            return f"data:image/png;base64,{image_b64}", uuid
        except Exception as e:
            logger.warning(f"生成二维码失败: {e}")
            raise RuntimeError(f"生成二维码失败: {e}") from e

    @staticmethod
    def _write_qrcode_status(status: str, message: str, uuid: str) -> None:
        """更新二维码状态文件"""
        from pathlib import Path

        from backend.src.shared.common.db_path import get_db_path

        status_file = Path(get_db_path("mooket_qrcode_status.json"))
        status_file.parent.mkdir(parents=True, exist_ok=True)
        status_file.write_text(
            _json.dumps(
                {
                    "status": status,
                    "message": message,
                    "uuid": uuid,
                    "updated_at": datetime.now().isoformat(),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    @staticmethod
    async def _playwright_scan_login_with_uuid(uuid: str, scan_url: str) -> None:
        """使用指定 UUID 启动 Playwright 浏览器扫码"""

        import os as _os

        _os.environ.pop("NODE_OPTIONS", None)  # Playwright node.exe 不支持 --use-system-ca

        from playwright.async_api import async_playwright

        from backend.src.apps.business_crawler.stealth_utils import init_stealth_browser_context

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=False)
                ctx = await init_stealth_browser_context(browser)
                page = await ctx.new_page()
                await page.goto(scan_url, wait_until="networkidle", timeout=30000)
                # 等待用户扫码
                await asyncio.sleep(120)
                await browser.close()
        except Exception as e:
            logger.error(f"Playwright扫码登录异常: {e}")
            MooketAuthService._write_qrcode_status("error", f"扫码失败: {e}", uuid)

    @staticmethod
    def open_browser_and_start(uuid: str, scan_url: str) -> None:
        """后台线程中运行 Playwright 浏览器"""

        def _run():
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(MooketAuthService._playwright_scan_login_with_uuid(uuid, scan_url))
                loop.close()
            except Exception as e:
                logger.error(f"Playwright扫码登录异常: {e}")
                MooketAuthService._write_qrcode_status("error", f"扫码失败: {e}", uuid)

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        logger.info(f"Mooket Playwright browser started in background thread for uuid={uuid}")

    @staticmethod
    def start_qrcode_background(uuid: str) -> None:
        """启动后台轮询，扫码确认后自动捕获认证"""
        try:
            from backend.src.apps.business_crawler.mooket_login import start_qrcode_background

            start_qrcode_background(uuid)
        except ImportError:
            logger.warning("mooket_login.start_qrcode_background not available")

    # ── 登录确认 ────────────────────────────────────────────────────────────

    @staticmethod
    def get_auth_after_scan() -> dict:
        """
        获取扫码后的认证数据。
        如果认证已捕获，返回认证信息；否则返回状态。
        """
        try:
            from pathlib import Path as _Path

            from backend.src.shared.common.db_path import get_db_path as _get_db_path

            auth_file = _Path(_get_db_path("mooket_auth.json"))
            if not auth_file.exists():
                return {"captured": False, "has_local_storage": False, "has_cookies": False}

            with open(auth_file, encoding="utf-8") as f:
                data = _json.load(f)
            return {
                "captured": True,
                "has_local_storage": bool(data.get("localStorage")),
                "has_cookies": bool(data.get("cookies")),
            }
        except Exception as _exc:
            logger.exception("Suppressed error in services")
            return {"captured": False, "has_local_storage": False, "has_cookies": False}

    @staticmethod
    def login_confirm() -> dict:
        """强制触发登录确认（适用于 DOM 监听模式）"""
        try:
            from pathlib import Path as _Path

            from backend.src.shared.common.db_path import get_db_path as _get_db_path

            # 写入强制确认状态
            status_file = _Path(_get_db_path("mooket_qrcode_status.json"))
            if status_file.exists():
                data = _json.loads(status_file.read_text(encoding="utf-8"))
                MooketAuthService._write_qrcode_status(
                    "logged_in",
                    "登录已确认",
                    data.get("uuid") or "",
                )
            return {"success": True, "message": "登录确认已触发"}
        except Exception as e:
            return {"success": False, "message": f"确认失败: {e}"}

    # ── SMS 登录 ────────────────────────────────────────────────────────────

    @staticmethod
    def request_sms(phone: str) -> dict:
        """请求发送短信验证码"""
        try:
            with guarded_httpx_client(timeout=15) as client:
                resp = client.post(
                    f"{_MOOKET_API_BASE}/uac/api/login/sms/send",
                    json={"mobile": phone},
                    headers={"Content-Type": "application/json"},
                )
                result = resp.json()
            if result.get("code") == 0 or result.get("success"):
                return {"success": True, "message": "验证码已发送"}
            return {"success": False, "message": result.get("msg") or "发送失败"}
        except Exception as e:
            return {"success": False, "message": f"请求失败: {e}"}

    # ── DOM 扫码登录 ────────────────────────────────────────────────────────

    @staticmethod
    def qrcode_login(phone: str) -> dict:
        """
        DOM 监听模式扫码登录。
        返回 uuid，前端通过 qrcode-status 轮询。
        """
        try:
            with guarded_httpx_client(timeout=15) as client:
                resp = client.post(
                    f"{_MOOKET_API_BASE}/uac/api/login/qrcode",
                    json={},
                    headers={
                        "Content-Type": "application/json",
                        "Referer": "https://web.mooket.com/",
                        "Origin": "https://web.mooket.com",
                    },
                )
                result_data = resp.json()

            uuid = (result_data.get("result") or {}).get("uuid") or result_data.get("uuid") or ""
            if not uuid:
                return {"success": False, "uuid": None, "status": "error", "error_msg": f"创建会话失败: {result_data}"}

            MooketAuthService._write_qrcode_status("waiting", "请用牧集APP扫码，扫码后点击确认登录", uuid)

            # 启动 DOM 监听
            MooketAuthService._start_dom_listener(uuid)

            return {"success": True, "uuid": uuid, "status": "waiting", "error_msg": None}
        except Exception as e:
            return {"success": False, "uuid": None, "status": "error", "error_msg": str(e)}

    @staticmethod
    def _start_dom_listener(uuid: str) -> None:
        """后台启动 DOM 监听器"""

        def _run():
            try:
                import os as _os2

                _os2.environ.pop("NODE_OPTIONS", None)  # Playwright node.exe 不支持 --use-system-ca
                from pathlib import Path as _Path

                from playwright.sync_api import sync_playwright

                from backend.src.apps.business_crawler.stealth_utils import init_stealth_browser_context
                from backend.src.shared.common.db_path import get_db_path as _get_db_path

                scan_url = f"{_MOOKET_SCAN_URL}?redirect=/marketTrends/index&uuid={uuid}"

                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=False)
                    ctx = init_stealth_browser_context(browser)
                    page = ctx.new_page()
                    page.goto(scan_url, wait_until="networkidle", timeout=30000)

                    # 轮询 DOM 直到检测到登录成功或超时
                    from datetime import datetime as _dt

                    timeout = 300
                    elapsed = 0
                    while elapsed < timeout:
                        try:
                            token = page.evaluate(
                                "() => localStorage.getItem('token') || sessionStorage.getItem('token')"
                            )
                            page.evaluate("() => document.cookie")
                            if token:
                                # 捕获认证数据
                                auth_data = {
                                    "localStorage": {"token": token},
                                    "captured_at": _dt.now().isoformat(),
                                }
                                auth_file = _Path(_get_db_path("mooket_auth.json"))
                                auth_file.parent.mkdir(parents=True, exist_ok=True)
                                auth_file.write_text(_json.dumps(auth_data, ensure_ascii=False), encoding="utf-8")
                                MooketAuthService._write_qrcode_status("logged_in", "登录成功", uuid)
                                break
                        except Exception as _exc:
                            logger.exception("Suppressed error in services")
                            pass
                        import time

                        time.sleep(5)
                        elapsed += 5

                    browser.close()
            except Exception as e:
                logger.error(f"DOM 监听器异常: {e}")
                MooketAuthService._write_qrcode_status("error", f"监听失败: {e}", uuid)

        t = threading.Thread(target=_run, daemon=True)
        t.start()

    # ── 手动浏览器登录 ───────────────────────────────────────────────────────

    @staticmethod
    def manual_sms_login(phone: str, sms_code: str) -> dict:
        """手动浏览器+短信验证码登录"""
        try:
            with guarded_httpx_client(timeout=15) as client:
                resp = client.post(
                    f"{_MOOKET_API_BASE}/uac/api/login/sms/verify",
                    json={"mobile": phone, "code": sms_code},
                    headers={"Content-Type": "application/json"},
                )
                result = resp.json()

            if result.get("code") == 0 or result.get("success"):
                token = (result.get("result") or {}).get("token") or ""
                if token:
                    from pathlib import Path as _Path

                    from backend.src.shared.common.db_path import get_db_path as _get_db_path

                    auth_data = {"localStorage": {"token": token}, "captured_at": datetime.now().isoformat()}
                    auth_file = _Path(_get_db_path("mooket_auth.json"))
                    auth_file.parent.mkdir(parents=True, exist_ok=True)
                    auth_file.write_text(_json.dumps(auth_data, ensure_ascii=False), encoding="utf-8")
                    return {"success": True, "message": "登录成功"}
                return {"success": False, "message": "未获取到 token"}
            return {"success": False, "message": result.get("msg") or "验证码错误"}
        except Exception as e:
            return {"success": False, "message": f"登录失败: {e}"}

    @staticmethod
    def verify_sms_login(session_id: str, sms_code: str) -> dict:
        """验证 SMS 登录（带会话 ID）"""
        try:
            with guarded_httpx_client(timeout=15) as client:
                resp = client.post(
                    f"{_MOOKET_API_BASE}/uac/api/login/sms/verify",
                    json={"sessionId": session_id, "code": sms_code},
                    headers={"Content-Type": "application/json"},
                )
                result = resp.json()

            if result.get("code") == 0 or result.get("success"):
                return {"success": True, "message": "验证成功"}
            return {"success": False, "message": result.get("msg") or "验证码错误"}
        except Exception as e:
            return {"success": False, "message": f"验证失败: {e}"}
