"""爬虫领域 - 领域服务"""

import asyncio
import base64 as _base64
import io as _io
import json as _json
import logging
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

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


class CrawlerProcessService:
    """
    爬虫进程管理服务（DDD 域服务）

    封装 crawler_scheduler 单例和配置管理，直接操作爬虫进程状态。
    不涉及持久化存储（由 crawler_scheduler 自身管理）。
    """

    @staticmethod
    def get_all_status() -> dict:
        """获取所有爬虫状态"""
        from backend.crawlers.scheduler import crawler_scheduler

        return crawler_scheduler.get_all_status()

    @staticmethod
    def get_status(name: str) -> dict:
        """获取指定爬虫状态"""
        from backend.crawlers.scheduler import crawler_scheduler

        return crawler_scheduler.get_status(name)

    @staticmethod
    def get_all_stats() -> dict:
        """获取所有爬虫统计"""
        from backend.crawlers.beeftochina.crawler import BeefToChinaCrawler
        from backend.crawlers.config import MARKET_PRICES_DB, ROUJIAOSUO_DB
        from backend.crawlers.roujiaosuo.crawler import RoujiaosuoCrawler

        rj = RoujiaosuoCrawler(db_path=ROUJIAOSUO_DB).get_stats()
        btc = BeefToChinaCrawler(db_path=MARKET_PRICES_DB).get_stats()
        mooket = CrawlerProcessService._get_mooket_stats()
        mooket_macro = CrawlerProcessService._get_mooket_macro_stats()
        wechat_price = CrawlerProcessService._get_wechat_price_stats()
        wechat_miniapp = CrawlerProcessService._get_wechat_miniapp_stats()
        niuxiaohao = CrawlerProcessService._get_niuxiaohao_stats()
        return {
            "roujiaosuo": rj,
            "beeftochina": btc,
            "mooket": mooket,
            "mooket_macro": mooket_macro,
            "wechat_price": wechat_price,
            "wechat_miniapp": wechat_miniapp,
            "niuxiaohao": niuxiaohao,
        }

    @staticmethod
    def get_stats(name: str) -> dict:
        """获取指定爬虫统计"""
        from backend.crawlers.beeftochina.crawler import BeefToChinaCrawler
        from backend.crawlers.config import MARKET_PRICES_DB, ROUJIAOSUO_DB
        from backend.crawlers.roujiaosuo.crawler import RoujiaosuoCrawler

        if name == "roujiaosuo":
            return RoujiaosuoCrawler(db_path=ROUJIAOSUO_DB).get_stats()
        elif name == "beeftochina":
            return BeefToChinaCrawler(db_path=MARKET_PRICES_DB).get_stats()
        elif name == "mooket":
            return CrawlerProcessService._get_mooket_stats()
        elif name == "mooket_macro":
            return CrawlerProcessService._get_mooket_macro_stats()
        elif name == "wechat_miniapp":
            return CrawlerProcessService._get_wechat_miniapp_stats()
        elif name == "niuxiaohao":
            return CrawlerProcessService._get_niuxiaohao_stats()
        else:
            return CrawlerProcessService._get_wechat_price_stats()

    @staticmethod
    def get_logs(name: str, limit: int = 200) -> list[str]:
        """获取爬虫日志"""
        from backend.crawlers.scheduler import crawler_scheduler

        return crawler_scheduler.get_logs(name, limit)

    @staticmethod
    def clear_logs(name: str) -> None:
        """清空爬虫日志"""
        from backend.crawlers.scheduler import crawler_scheduler

        crawler_scheduler.clear_logs(name)

    @staticmethod
    def load_config() -> dict:
        """加载爬虫配置"""
        from backend.crawlers.config import load_config

        return load_config()

    @staticmethod
    def save_config(config: dict) -> bool:
        """保存爬虫配置"""
        from backend.crawlers.config import save_config
        from backend.crawlers.scheduler import crawler_scheduler

        ok = save_config(config)
        if ok:
            crawler_scheduler.reload_schedules()
        return ok

    @staticmethod
    def start_crawler(name: str, **kwargs) -> tuple[bool, str]:
        """启动爬虫"""
        from backend.crawlers.scheduler import crawler_scheduler

        # ── 前置校验（避免线程静默失败）──
        if name == "beeftochina":
            from backend.crawlers.config import load_config

            cfg = load_config().get("beeftochina", {})
            username = (cfg.get("username") or "").strip()
            password = (cfg.get("password") or "").strip()
            if not username or not password:
                return False, "请先在爬虫配置中填写必孚账号和密码"

        if name == "roujiaosuo":
            ok = crawler_scheduler.start_roujiaosuo(catids=kwargs.get("catid"))
        elif name == "beeftochina":
            ok = crawler_scheduler.start_beeftochina(
                start_date=kwargs.get("start_date"),
                end_date=kwargs.get("end_date"),
            )
        elif name == "mooket":
            ok = crawler_scheduler.start_mooket(
                phone=kwargs.get("phone"),
                sms_code=kwargs.get("sms_code"),
                request_sms=bool(kwargs.get("request_sms")),
                product_category=kwargs.get("product_category") or "",
            )
        elif name == "mooket_macro":
            ok = crawler_scheduler.start_mooket_macro_sync(
                keyword=(kwargs.get("keyword") or "").strip(),
                limit=kwargs.get("limit") or 0,
                page_size=kwargs.get("page_size") or 500,
                category=kwargs.get("category"),
            )
        elif name == "wechat_price":
            ok = crawler_scheduler.start_wechat_price(
                accounts=kwargs.get("accounts"),
                keywords=kwargs.get("keywords"),
            )
        elif name == "wechat_miniapp":
            ok = crawler_scheduler.start_wechat_miniapp(
                miniapp_id=kwargs.get("miniapp_id", "cokuai"),
                category=kwargs.get("category"),
                max_pages=kwargs.get("max_pages"),
                page_size=kwargs.get("page_size"),
                incremental=kwargs.get("incremental"),
            )
        elif name == "niuxiaohao":
            ok = crawler_scheduler.start_niuxiaohao(
                max_records=kwargs.get("max_records", 0),
                start_date=kwargs.get("start_date", ""),
                end_date=kwargs.get("end_date", ""),
            )
        else:
            return False, f"未知爬虫名称: {name}"

        if not ok:
            return False, f"{name} 爬虫已在运行中"
        return True, f"{name} 爬虫已启动"

    @staticmethod
    def stop_crawler(name: str, miniapp_id: str | None = None) -> None:
        """停止爬虫"""
        from backend.crawlers.scheduler import crawler_scheduler

        if name == "roujiaosuo":
            crawler_scheduler.stop_roujiaosuo()
        elif name == "beeftochina":
            crawler_scheduler.stop_beeftochina()
        elif name == "mooket":
            crawler_scheduler.stop_mooket()
        elif name == "mooket_macro":
            crawler_scheduler.stop_mooket_macro()
        elif name == "wechat_miniapp":
            crawler_scheduler.stop_wechat_miniapp(miniapp_id=miniapp_id or "cokuai")
        elif name == "niuxiaohao":
            crawler_scheduler.stop_niuxiaohao()
        elif name == "wechat_price":
            crawler_scheduler.stop_wechat_price()

    @staticmethod
    def _get_mooket_stats() -> dict:
        """获取牧集爬虫统计"""
        from backend.crawlers.config import MARKET_PRICES_DB

        try:
            conn = sqlite3.connect(MARKET_PRICES_DB, timeout=30)
            total = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '牧集数据'"
            ).fetchone()[0]
            today = datetime.now().strftime("%Y-%m-%d")
            today_count = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '牧集数据' AND p.date=?",
                (today,),
            ).fetchone()[0]
            last = conn.execute(
                "SELECT MAX(date) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '牧集数据'"
            ).fetchone()[0]
            conn.close()
            return {"total": total, "today": today_count, "last_update": last}
        except Exception as _exc:
            logger.exception("Suppressed error in services")
            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_mooket_macro_stats() -> dict:
        """获取牧集宏观数据爬虫统计"""
        from backend.crawlers.config import MARKET_PRICES_DB

        try:
            conn = sqlite3.connect(MARKET_PRICES_DB, timeout=30)
            total = conn.execute("SELECT COUNT(*) FROM mooket_macro_data").fetchone()[0]
            today = datetime.now().strftime("%Y-%m-%d")
            today_count = conn.execute("SELECT COUNT(*) FROM mooket_macro_data WHERE date=?", (today,)).fetchone()[0]
            last = conn.execute("SELECT MAX(date) FROM mooket_macro_data").fetchone()[0]
            conn.close()
            return {"total": total, "today": today_count, "last_update": last}
        except Exception as _exc:
            logger.exception("Suppressed error in services")
            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_wechat_price_stats() -> dict:
        """获取公众号价格爬虫统计（基于日志状态，无独立DB）"""
        try:
            from backend.crawlers.scheduler import crawler_scheduler

            status = crawler_scheduler.get_status("wechat_price")
            return {
                "total": 0,  # 无独立数据库，由 article crawler 统计
                "today": 0,
                "last_update": status.get("last_run"),
            }
        except Exception:
            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_wechat_miniapp_stats() -> dict:
        """获取小程序价格爬虫统计"""
        try:
            import backend.crawlers.miniapp.abagui_crawler  # noqa: F401
            from backend.crawlers.config import MARKET_PRICES_DB
            from backend.crawlers.miniapp.base_crawler import CRAWLER_REGISTRY

            total = 0
            today = 0
            for crawler_cls in CRAWLER_REGISTRY.values():
                instance = crawler_cls(db_path=MARKET_PRICES_DB)
                stats = instance.get_stats()
                total += stats.get("total", 0)
                today += stats.get("today", 0)
            return {
                "total": total,
                "today": today,
                "last_update": None,
            }
        except Exception:
            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_niuxiaohao_stats() -> dict:
        """获取 牛小号 爬虫统计"""
        from backend.crawlers.scheduler import crawler_scheduler

        return crawler_scheduler.get_niuxiaohao_stats()

    @staticmethod
    def get_mooket_auth_status() -> dict:
        """
        返回牧集登录认证状态：
        - has_auth: bool  — mooket_auth.json 是否存在
        - captured_at: str|null — 认证文件的采集时间
        - has_local_storage: bool — localStorage 是否非空
        - has_cookies: bool — cookies 是否非空
        """
        import json as _json

        try:
            from pathlib import Path as _Path

            from backend.utils.db_path import get_db_path as _get_db_path

            auth_file = _Path(_get_db_path("mooket_auth.json"))
            if not auth_file.exists():
                return {
                    "has_auth": False,
                    "captured_at": None,
                    "has_local_storage": False,
                    "has_cookies": False,
                }

            with open(auth_file, encoding="utf-8") as f:
                auth_data = _json.load(f)

            return {
                "has_auth": True,
                "captured_at": auth_data.get("captured_at"),
                "has_local_storage": bool(auth_data.get("local_storage")),
                "has_cookies": bool(auth_data.get("cookies")),
            }
        except Exception as _exc:
            logger.exception("Suppressed error in services")
            return {
                "has_auth": False,
                "captured_at": None,
                "has_local_storage": False,
                "has_cookies": False,
            }

    @staticmethod
    def delete_mooket_auth() -> bool:
        """删除牧集认证文件"""
        try:
            from pathlib import Path as _Path

            from backend.utils.db_path import get_db_path as _get_db_path

            auth_file = _Path(_get_db_path("mooket_auth.json"))
            if auth_file.exists():
                auth_file.unlink()
            return True
        except Exception as _exc:
            logger.exception("Suppressed error in services")
            return False

    # ── Cattle Global 脚本管理 ────────────────────────────────────────────

    @staticmethod
    def start_cattle_global(script_key: str) -> tuple[bool, str]:
        """启动 cattle_global 脚本（委托给 CattleGlobalManager）"""
        from backend.src.apps.crawler.infrastructure.cattle_global_manager import (
            get_cattle_global_manager,
        )

        return get_cattle_global_manager().start(script_key)

    @staticmethod
    def stop_cattle_global(script_key: str) -> tuple[bool, str]:
        """停止 cattle_global 脚本（委托给 CattleGlobalManager）"""
        from backend.src.apps.crawler.infrastructure.cattle_global_manager import (
            get_cattle_global_manager,
        )

        return get_cattle_global_manager().stop(script_key)

    @staticmethod
    def get_cattle_global_status(script_key: str) -> dict | None:
        """获取指定 cattle_global 脚本状态"""
        from backend.src.apps.crawler.infrastructure.cattle_global_manager import (
            get_cattle_global_manager,
        )

        return get_cattle_global_manager().get_status(script_key)

    @staticmethod
    def get_cattle_global_all_status() -> dict[str, dict]:
        """获取全部 cattle_global 脚本状态"""
        from backend.src.apps.crawler.infrastructure.cattle_global_manager import (
            get_cattle_global_manager,
        )

        return get_cattle_global_manager().get_all_status()

    @staticmethod
    def get_cattle_global_logs(script_key: str, limit: int = 200) -> list[str]:
        """获取 cattle_global 脚本日志"""
        from backend.src.apps.crawler.infrastructure.cattle_global_manager import (
            get_cattle_global_manager,
        )

        return get_cattle_global_manager().get_logs(script_key, limit)

    @staticmethod
    def clear_cattle_global_logs(script_key: str) -> None:
        """清空 cattle_global 脚本日志"""
        from backend.src.apps.crawler.infrastructure.cattle_global_manager import (
            get_cattle_global_manager,
        )

        get_cattle_global_manager().clear_logs(script_key)


# ── 牧集登录认证服务（Playwright）────────────────────────────────────────────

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
            from backend.utils.db_path import get_db_path as _get_db_path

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
            import httpx

            with httpx.Client(timeout=15) as client:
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

        from backend.utils.db_path import get_db_path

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

        from backend.crawlers.stealth_utils import init_stealth_browser_context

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
            from backend.crawlers.mooket_login import start_qrcode_background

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

            from backend.utils.db_path import get_db_path as _get_db_path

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

            from backend.utils.db_path import get_db_path as _get_db_path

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
            import httpx

            with httpx.Client(timeout=15) as client:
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
            import httpx

            with httpx.Client(timeout=15) as client:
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

                from backend.crawlers.stealth_utils import init_stealth_browser_context
                from backend.utils.db_path import get_db_path as _get_db_path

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
            import httpx

            with httpx.Client(timeout=15) as client:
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

                    from backend.utils.db_path import get_db_path as _get_db_path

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
            import httpx

            with httpx.Client(timeout=15) as client:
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
