"""爬虫领域 - 领域服务"""

import asyncio
import base64 as _base64
import io as _io
import json as _json
import logging
import threading
from datetime import datetime
from pathlib import Path

# ADR-029 WARN 治理：CrawlerProcessService 已实现于 infrastructure 层，此处保留 re-export
# 以兑现向后兼容契约（详见 infrastructure/process_service.py 模块 docstring）。
# noqa: F401 —— re-export 供既有调用方 `from ...crawler.domain.services import CrawlerProcessService`。
from backend.src.apps.crawler.infrastructure.process_service import CrawlerProcessService  # noqa: F401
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


# CrawlerProcessService 位于 infrastructure/process_service.py（进程管理属基础设施
# 职责，非纯领域逻辑；ADR-029 WARN 治理）。
# 历史上曾在此处 re-export，现已移除。请从 crawler.infrastructure.process_service 导入。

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

        from backend.services.business_crawler_facade import init_stealth_browser_context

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
            from backend.services.business_crawler_facade import start_qrcode_background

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
        """请求发送短信验证码（session 机制：有头浏览器走站点真实登录流程）。

        2026-10-19 重写：此前直接调 /uac/api/login/sms/send 且**不返回
        session_id**——前端 verify 时拿空 sessionId 调 verify API，必然
        「验证码错误」（用户最初报障的制度性根因）；且 crawler 内联的
        request_sms 分支「点完获取验证码立即 raise」，码白发直至过期。
        现改为经 MooketCrawler 的 session 机制：有头浏览器打开登录页 →
        填手机号 → 点「获取验证码」→ 返回 session_id；用户凭码调用
        verify_sms_login(session_id, code) 完成登录并自动保存认证。
        """
        try:
            from backend.services.business_crawler_facade import MooketCrawler

            crawler = MooketCrawler(log_callback=lambda msg: logger.info(f"[mooket-sms] {msg}"))
            session_id = crawler.create_login_session_and_request_sms((phone or "").strip())
            return {
                "success": True,
                "session_id": session_id,
                "message": "验证码已发送，请在浏览器中查看并输入验证码",
            }
        except Exception as e:
            logger.warning(f"请求短信验证码失败: {e}")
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
        """后台启动 DOM 监听器（扫码登录：用户在浏览器完成扫码后自动捕获认证）

        2026-10-19 修复：
        1. import 断链 —— 此前 `init_stealth_browser_context` 在 facade 与
           business_crawler 均不存在，监听器线程启动即挂，扫码主路径全瘫；
        2. token 键名 —— 站点实际键为 MUJI_access_token / MUJI_ERP_access_token
           （2026-04 抓包实测），旧代码只探 'token'，扫完码也检测不到；
        3. 残格式落盘 —— 旧代码只写 {"localStorage": {"token": ...}}，
           无 cookies/用户信息键，注入后服务端不认且会静默覆盖有效认证；
           现改为完整捕获并经统一出口 save_auth 落盘（完整集校验）。
        """

        def _run():
            try:
                import os as _os2

                _os2.environ.pop("NODE_OPTIONS", None)  # Playwright node.exe 不支持 --use-system-ca
                from playwright.sync_api import sync_playwright

                from backend.services.business_crawler_facade import (
                    init_stealth_browser_context_sync,
                    save_auth,
                )

                scan_url = f"{_MOOKET_SCAN_URL}?redirect=/marketTrends/index&uuid={uuid}"
                # 多键探测：覆盖站点历史键名（见 mooket_macro_data.py 双键读取）
                token_probe_js = (
                    "() => localStorage.getItem('MUJI_access_token')"
                    " || localStorage.getItem('MUJI_ERP_access_token')"
                    " || localStorage.getItem('access_token')"
                    " || localStorage.getItem('token')"
                    " || sessionStorage.getItem('token')"
                )
                capture_js = """() => {
                    const localData = {};
                    const sessionData = {};
                    for (let i = 0; i < localStorage.length; i++) {
                        const key = localStorage.key(i);
                        localData[key] = localStorage.getItem(key);
                    }
                    for (let i = 0; i < sessionStorage.length; i++) {
                        const key = sessionStorage.key(i);
                        sessionData[key] = sessionStorage.getItem(key);
                    }
                    return { localData, sessionData };
                }"""

                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=False)
                    ctx = init_stealth_browser_context_sync(browser)
                    page = ctx.new_page()
                    page.goto(scan_url, wait_until="networkidle", timeout=30000)

                    timeout = 300
                    elapsed = 0
                    saved = False
                    while elapsed < timeout:
                        try:
                            if page.evaluate(token_probe_js):
                                # 完整捕获：localStorage + sessionStorage + cookies
                                storage = page.evaluate(capture_js)
                                storage_state = ctx.storage_state()
                                auth_data = {
                                    "cookies": storage_state.get("cookies", []),
                                    "localStorage": storage.get("localData") or {},
                                    "sessionStorage": storage.get("sessionData") or {},
                                    "captured_at": datetime.now().isoformat(),
                                    "method": "dom_listener",
                                }
                                if save_auth(auth_data):
                                    MooketAuthService._write_qrcode_status(
                                        "completed", "登录成功！认证数据已保存", uuid
                                    )
                                else:
                                    MooketAuthService._write_qrcode_status("error", "认证数据不完整，保存被拒绝", uuid)
                                saved = True
                                break
                        except Exception as _exc:
                            logger.info(f"DOM 监听轮询异常（继续等待）: {_exc}")
                        import time

                        time.sleep(5)
                        elapsed += 5

                    if not saved:
                        MooketAuthService._write_qrcode_status("timeout", "扫码超时（5分钟）", uuid)
                    browser.close()
            except Exception as e:
                logger.error(f"DOM 监听器异常: {e}")
                MooketAuthService._write_qrcode_status("error", f"监听失败: {e}", uuid)

        t = threading.Thread(target=_run, daemon=True)
        t.start()

    # ── 手动浏览器登录 ───────────────────────────────────────────────────────

    @staticmethod
    def start_manual_browser_login(phone: str = "") -> dict:
        """
        打开有头浏览器，让用户在浏览器中手动完成短信验证码登录。

        对应前端「短信验证码登录 — 在浏览器中输入手机号和验证码」流程：
        1. 立即返回，后台线程启动 Playwright 有头浏览器打开牧集登录页；
        2. 轮询登录态（localStorage token / 离开登录页且登录表单消失且有 cookie /
           行情内容节点出现）；
        3. 登录成功后捕获 localStorage + sessionStorage + cookies，写入
           mooket_auth.json（格式与 mooket_auth.inject_auth 消费端一致）；
        4. 全程状态写入 mooket_qrcode_status.json，前端轮询 qrcode-status 展示。

        状态机：running → completed | timeout | error
        """
        MooketAuthService._write_qrcode_status("running", "浏览器启动中，请在浏览器中输入手机号和验证码完成登录", "")

        def _run():
            import contextlib
            import os as _os
            import time as _time

            _os.environ.pop("NODE_OPTIONS", None)  # Playwright node.exe 不支持 --use-system-ca

            login_url = "https://web.mooket.com/login"
            timeout_seconds = 300  # 5 分钟

            try:
                from playwright.sync_api import sync_playwright

                with sync_playwright() as p:
                    browser = p.chromium.launch(
                        headless=False,
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--disable-dev-shm-usage",
                            "--no-sandbox",
                        ],
                    )
                    ctx = browser.new_context(
                        viewport={"width": 1280, "height": 800},
                        user_agent=(
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/124.0.0.0 Safari/537.36"
                        ),
                    )
                    page = ctx.new_page()
                    with contextlib.suppress(Exception):
                        page.goto(login_url, wait_until="domcontentloaded", timeout=30000)

                    logger.info("[INFO] 牧集手动登录浏览器已打开，等待用户完成登录...")

                    deadline = _time.time() + timeout_seconds
                    logged_in = False
                    while _time.time() < deadline:
                        try:
                            current_url = (page.url or "").lower()
                            token = page.evaluate(
                                "() => localStorage.getItem('MUJI_access_token')"
                                " || localStorage.getItem('MUJI_ERP_access_token')"
                                " || localStorage.getItem('access_token')"
                                " || sessionStorage.getItem('token')"
                                " || sessionStorage.getItem('MUJI_access_token')"
                                " || sessionStorage.getItem('MUJI_ERP_access_token')"
                            )
                            if token:
                                logged_in = True
                                break
                            # 离开登录页 + 登录表单消失 + 有 cookie → 判定登录成功
                            login_form_count = page.locator(
                                'input[placeholder*="手机号"], input[type="tel"], input[placeholder*="验证码"]'
                            ).count()
                            if "/login" not in current_url and login_form_count == 0 and len(ctx.cookies()) > 0:
                                logged_in = True
                                break
                            # 行情内容节点出现 → 判定登录成功
                            if page.locator(".detail-left .arco-tree").count() > 0:
                                logged_in = True
                                break
                        except Exception as _exc:
                            # 页面/浏览器被用户关闭
                            logger.info(f"[INFO] 登录浏览器已关闭，停止等待: {_exc}")
                            MooketAuthService._write_qrcode_status("timeout", "浏览器已关闭，登录未完成", "")
                            with contextlib.suppress(Exception):
                                browser.close()
                            return
                        _time.sleep(2)

                    if not logged_in:
                        MooketAuthService._write_qrcode_status("timeout", "登录超时（5分钟），请重新点击登录", "")
                        with contextlib.suppress(Exception):
                            browser.close()
                        return

                    # ── 捕获认证数据（与 mooket_auth.capture_auth_after_login 同格式） ──
                    local_storage = page.evaluate(
                        """() => {
                            const data = {};
                            for (let i = 0; i < localStorage.length; i++) {
                                const key = localStorage.key(i);
                                data[key] = localStorage.getItem(key);
                            }
                            return data;
                        }"""
                    )
                    session_storage = page.evaluate(
                        """() => {
                            const data = {};
                            for (let i = 0; i < sessionStorage.length; i++) {
                                const key = sessionStorage.key(i);
                                data[key] = sessionStorage.getItem(key);
                            }
                            return data;
                        }"""
                    )
                    storage_state = ctx.storage_state()
                    for origin_item in storage_state.get("origins", []):
                        if not (origin_item.get("origin") or "").startswith("https://web.mooket.com"):
                            continue
                        for item in origin_item.get("localStorage", []):
                            if item.get("name") is not None:
                                local_storage[item["name"]] = item.get("value")

                    # 兼容 inject_auth：access_token 与站点 token 键成对存在。
                    # 站点历史上用过 MUJI_access_token / MUJI_ERP_access_token 两种键名
                    # （见 mooket_macro_data.py 的双键读取），此处两种都认。
                    if not local_storage.get("access_token"):
                        for _tk in ("MUJI_access_token", "MUJI_ERP_access_token"):
                            if local_storage.get(_tk):
                                local_storage["access_token"] = local_storage[_tk]
                                break

                    auth_data = {
                        "cookies": storage_state.get("cookies", []),
                        "localStorage": local_storage,
                        "sessionStorage": session_storage,
                        "captured_at": datetime.now().isoformat(),
                        "phone": phone,
                        "method": "manual_browser",
                    }
                    from backend.services.business_crawler_facade import save_auth as _save_auth_unified

                    if _save_auth_unified(auth_data):
                        logger.info(
                            f"[OK] 手动登录成功，认证已保存: "
                            f"localStorage={len(local_storage)}, cookies={len(auth_data['cookies'])}"
                        )
                        MooketAuthService._write_qrcode_status("completed", "登录成功！认证数据已保存", "")
                    else:
                        logger.warning("[WARNING] 手动登录捕获的认证数据不完整，拒绝覆盖已有文件")
                        MooketAuthService._write_qrcode_status("error", "认证数据不完整，保存被拒绝", "")
                    with contextlib.suppress(Exception):
                        browser.close()
            except Exception as e:
                logger.error(f"手动登录浏览器异常: {e}")
                MooketAuthService._write_qrcode_status("error", f"登录失败: {e}", "")

        t = threading.Thread(target=_run, daemon=True, name="mooket-manual-login")
        t.start()
        logger.info("已启动牧集手动登录浏览器（后台线程）")
        return {
            "success": True,
            "message": "已打开牧集登录页面，请在浏览器中输入手机号和验证码完成登录",
        }

    @staticmethod
    def manual_sms_login(phone: str, sms_code: str) -> dict:
        """手动浏览器+短信验证码登录（API 直登，保留兼容）"""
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
                    from backend.services.business_crawler_facade import save_auth as _save_auth_unified

                    # 站点真实 token 键名为 MUJI_access_token（与 access_token 成对，
                    # inject_auth 依赖该键做补齐）；不再写 {"token": ...} 残格式
                    auth_data = {
                        "cookies": [],
                        "localStorage": {"MUJI_access_token": token, "access_token": token},
                        "sessionStorage": {},
                        "captured_at": datetime.now().isoformat(),
                        "phone": phone,
                        "method": "sms_api_direct",
                    }
                    if _save_auth_unified(auth_data):
                        return {"success": True, "message": "登录成功"}
                    return {"success": False, "message": "认证数据不完整，保存被拒绝"}
                return {"success": False, "message": "未获取到 token"}
            return {"success": False, "message": result.get("msg") or "验证码错误"}
        except Exception as e:
            return {"success": False, "message": f"登录失败: {e}"}

    @staticmethod
    def verify_sms_login(session_id: str, sms_code: str) -> dict:
        """验证 SMS 登录（session 机制：填码 → 登录 → 捕获保存认证）。

        2026-10-19 重写：此前拿 sessionId 直调 /uac/api/login/sms/verify，
        而 request_sms 从不返回 session_id（空值必失败，「验证码错误」
        即此断裂的产物）；现改为经 MooketCrawler.complete_login_session
        在 create 时建立的有头浏览器里填码提交，登录成功后
        capture_auth_after_login 落盘（统一出口 save_auth）。
        """
        try:
            from backend.services.business_crawler_facade import MooketCrawler

            crawler = MooketCrawler(log_callback=lambda msg: logger.info(f"[mooket-sms] {msg}"))
            return crawler.complete_login_session(session_id, sms_code)
        except KeyError:
            return {"success": False, "message": "登录会话不存在或已过期，请重新获取验证码"}
        except Exception as e:
            logger.warning(f"验证短信登录失败: {e}")
            return {"success": False, "message": f"验证失败: {e}"}
