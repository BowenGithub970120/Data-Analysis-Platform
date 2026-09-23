"""爬虫进程管理服务（基础设施层实现，ADR-029 WARN 治理）

CrawlerProcessService 原位于 domain/services.py，但其职责是包装
crawler_scheduler / 各爬虫类的进程与统计管理（infra 性质，非纯领域逻辑）。
迁移至 infrastructure 层后：

- market_data 的 beef_service facade 改从本模块导入（消除跨模块 infra→domain WARN）
- `crawler.domain.services.CrawlerProcessService` 保留 re-export，
  crawler 自身 api 层（controllers_process.py）不受影响
"""

from __future__ import annotations

import json as _json
import logging
import sqlite3
from datetime import datetime

logger = logging.getLogger(__name__)


class CrawlerProcessService:
    """
    爬虫进程管理服务（DDD 域服务）

    封装 crawler_scheduler 单例和配置管理，直接操作爬虫进程状态。
    不涉及持久化存储（由 crawler_scheduler 自身管理）。
    """

    @staticmethod
    def get_all_status() -> dict:
        """获取所有爬虫状态"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

        return crawler_scheduler.get_all_status()

    @staticmethod
    def get_status(name: str) -> dict:
        """获取指定爬虫状态"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

        return crawler_scheduler.get_status(name)

    @staticmethod
    def get_all_stats() -> dict:
        """获取所有爬虫统计"""
        from backend.src.apps.business_crawler.beeftochina.crawler import BeefToChinaCrawler
        from backend.src.apps.business_crawler.config import MARKET_PRICES_DB, ROUJIAOSUO_DB
        from backend.src.apps.business_crawler.roujiaosuo.crawler import RoujiaosuoCrawler

        rj = RoujiaosuoCrawler(db_path=ROUJIAOSUO_DB).get_stats()
        btc = BeefToChinaCrawler(db_path=MARKET_PRICES_DB).get_stats()
        mooket = CrawlerProcessService._get_mooket_stats()
        mooket_macro = CrawlerProcessService._get_mooket_macro_stats()
        wechat_price = CrawlerProcessService._get_wechat_price_stats()
        wechat_miniapp = CrawlerProcessService._get_wechat_miniapp_stats()
        niuxiaohao = CrawlerProcessService._get_niuxiaohao_stats()
        aafc_news = CrawlerProcessService._get_aafc_news_stats()
        return {
            "roujiaosuo": rj,
            "beeftochina": btc,
            "mooket": mooket,
            "mooket_macro": mooket_macro,
            "wechat_price": wechat_price,
            "wechat_miniapp": wechat_miniapp,
            "niuxiaohao": niuxiaohao,
            "aafc_news": aafc_news,
        }

    @staticmethod
    def get_stats(name: str) -> dict:
        """获取指定爬虫统计"""
        from backend.src.apps.business_crawler.beeftochina.crawler import BeefToChinaCrawler
        from backend.src.apps.business_crawler.config import MARKET_PRICES_DB, ROUJIAOSUO_DB
        from backend.src.apps.business_crawler.roujiaosuo.crawler import RoujiaosuoCrawler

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
        elif name == "aafc_news":
            return CrawlerProcessService._get_aafc_news_stats()
        else:
            return CrawlerProcessService._get_wechat_price_stats()

    @staticmethod
    def get_logs(name: str, limit: int = 200) -> list[str]:
        """获取爬虫日志"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

        return crawler_scheduler.get_logs(name, limit)

    @staticmethod
    def clear_logs(name: str) -> None:
        """清空爬虫日志"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

        crawler_scheduler.clear_logs(name)

    @staticmethod
    def load_config() -> dict:
        """加载爬虫配置"""
        from backend.src.apps.business_crawler.config import load_config

        return load_config()

    @staticmethod
    def save_config(config: dict) -> bool:
        """保存爬虫配置"""
        from backend.src.apps.business_crawler.config import save_config
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

        ok = save_config(config)
        if ok:
            crawler_scheduler.reload_schedules()
        return ok

    @staticmethod
    def start_crawler(name: str, **kwargs) -> tuple[bool, str]:
        """启动爬虫"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

        # ── 前置校验（避免线程静默失败）──
        if name == "beeftochina":
            from backend.src.apps.business_crawler.config import load_config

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
                page_size=kwargs.get("page_size") or 20,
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
        elif name == "aafc_news":
            ok = crawler_scheduler.start_aafc_news()
        else:
            return False, f"未知爬虫名称: {name}"

        if not ok:
            return False, f"{name} 爬虫已在运行中"
        return True, f"{name} 爬虫已启动"

    @staticmethod
    def stop_crawler(name: str, miniapp_id: str | None = None) -> None:
        """停止爬虫"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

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
        elif name == "aafc_news":
            crawler_scheduler.stop_aafc_news()

    @staticmethod
    def _get_mooket_stats() -> dict:
        """获取牧集爬虫统计"""
        from backend.src.apps.business_crawler.config import MARKET_PRICES_DB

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
        from backend.src.apps.business_crawler.config import MARKET_PRICES_DB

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
            from backend.src.apps.business_crawler.scheduler import crawler_scheduler

            status = crawler_scheduler.get_status("wechat_price")
            return {
                "total": 0,  # 无独立数据库，由 article crawler 统计
                "today": 0,
                "last_update": status.get("last_run"),
            }
        except Exception:
            logger.exception("Unexpected error in services")

            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_aafc_news_stats() -> dict:
        """获取 AAFC 资讯采集统计（存入 articles 表，source='AAFC'）"""
        try:
            from backend.src.shared.core.config import settings

            conn = sqlite3.connect(str(settings.DB_DIR_APP / "beef.db"), timeout=30)
            total = conn.execute("SELECT COUNT(*) FROM articles WHERE source = ?", ("AAFC",)).fetchone()[0]
            conn.close()
            from backend.src.apps.business_crawler.scheduler import crawler_scheduler

            status = crawler_scheduler.get_status("aafc_news")
            return {
                "total": total,
                "today": 0,
                "last_update": status.get("last_run"),
            }
        except Exception:
            logger.exception("Suppressed error in services")

            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_wechat_miniapp_stats() -> dict:
        """获取小程序价格爬虫统计"""
        try:
            import backend.src.apps.business_crawler.miniapp  # noqa: F401 — eager import 触发所有爬虫注册
            from backend.src.apps.business_crawler.config import MARKET_PRICES_DB
            from backend.src.apps.business_crawler.miniapp.base_crawler import snapshot_registry

            total = 0
            today = 0
            for crawler_cls in snapshot_registry():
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
            logger.exception("Unexpected error in services")

            return {"total": 0, "today": 0, "last_update": None}

    @staticmethod
    def _get_niuxiaohao_stats() -> dict:
        """获取 牛小号 爬虫统计"""
        from backend.src.apps.business_crawler.scheduler import crawler_scheduler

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

        try:
            from pathlib import Path as _Path

            from backend.src.shared.common.db_path import get_db_path as _get_db_path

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

            from backend.src.shared.common.db_path import get_db_path as _get_db_path

            auth_file = _Path(_get_db_path("mooket_auth.json"))
            if auth_file.exists():
                auth_file.unlink()
            return True
        except Exception as _exc:
            logger.exception("Suppressed error in services")
            return False

    # ── Cattle Global 脚本管理（已迁移至 DDD 模块，2026-07-10 移除） ──
    # 6 个老方法（start_cattle_global/stop/get_status/get_all_status/get_logs/clear_logs）
    # 已彻底删除。前端 [crawler-manage.ts] 已迁移至 DDD 端点
    # /api/v1/cattle-global/*（含新补的 GET/DELETE /logs/{source_name}）。
    # 若需重新启用老 manager，请从 .cleanup-backup-2026-07-10/07-old-cattle-manager/ 恢复
    # cattle_global_manager.py 并重新接入。


# ── 牧集登录认证服务（Playwright）────────────────────────────────────────────
