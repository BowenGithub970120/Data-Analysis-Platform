"""
统一爬虫调度器
管理肉交所和必孚爬虫的运行状态、定时任务、日志缓冲
"""

import logging
import random
import sqlite3
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import schedule

from backend.src.apps.business_crawler.infrastructure.config import (
    MARKET_PRICES_DB,
    ROUJIAOSUO_DB,
    WECHAT_OA_DB,
    load_config,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.beeftochina.crawler import BeefToChinaCrawler
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_crawler import (
    MooketCrawler,
    MooketReloginRequired,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_macro_data import (
    MooketMacroAuthError,
    MooketMacroSyncService,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager import (
    is_interruption_error,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.roujiaosuo.crawler import RoujiaosuoCrawler

logger = logging.getLogger(__name__)

MAX_LOG_LINES = 500  # 每个爬虫最多保留的日志行数

# ── 公众号价格爬虫默认账号 / 关键词（兜底用）─────────────────────────
_DEFAULT_WECHAT_ACCOUNTS = [
    "国际冷链",
    "临鋆国际",
    "鑫雪进出口",
    "中仓国际",
    "天津宝润德",
    "上海一骥",
    "牛小号",
    "食心食意刘舸ge",
    "福瑞牛供应链",
    "冻师傅牧和-徐帅",
    "冻师傅-查理",
    "蔡金素牧和牛羊肉",
    "乔东强-牧伦食心食意185****0277",
]
_DEFAULT_WECHAT_KEYWORDS = [
    "期货",
    "现货",
    "报盘",
    "报价",
    "价格表",
    "价格单",
    "报价单",
    "成交价",
    "参考价",
    "指导价",
    "市场价",
    "出厂价",
    "批发价",
    "调价",
    "涨价",
    "跌价",
    "降价",
    "今日价",
    "最新价",
    "行情价",
]


class CrawlerScheduler:
    """爬虫调度器（单例）"""

    _instance: Optional["CrawlerScheduler"] = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        # 运行状态
        self._status: dict[str, Any] = {
            "roujiaosuo": {"running": False, "last_run": None, "last_result": None},
            "beeftochina": {"running": False, "last_run": None, "last_result": None},
            "mooket": {"running": False, "last_run": None, "last_result": None, "current_category": ""},
            "mooket_macro": {"running": False, "last_run": None, "last_result": None},
            "wechat_price": {"running": False, "last_run": None, "last_result": None},
            "niuxiaohao": {"running": False, "last_run": None, "last_result": None},
            "aafc_news": {"running": False, "last_run": None, "last_result": None},
        }
        # 日志缓冲（deque 自动限长）
        self._logs: dict[str, deque] = {
            "roujiaosuo": deque(maxlen=MAX_LOG_LINES),
            "beeftochina": deque(maxlen=MAX_LOG_LINES),
            "mooket": deque(maxlen=MAX_LOG_LINES),
            "mooket_macro": deque(maxlen=MAX_LOG_LINES),
            "wechat_price": deque(maxlen=MAX_LOG_LINES),
            "niuxiaohao": deque(maxlen=MAX_LOG_LINES),
            "aafc_news": deque(maxlen=MAX_LOG_LINES),
        }
        # 当前爬虫实例（用于停止）
        self._crawlers: dict[str, Any] = {
            "roujiaosuo": None,
            "beeftochina": None,
            "mooket": None,
            "mooket_macro": None,
            "wechat_price": None,
            "niuxiaohao": None,
            "aafc_news": None,
        }
        # schedule 线程
        self._schedule_thread: threading.Thread | None = None
        self._schedule_running = False
        self._status_lock = threading.Lock()

    # ── 日志 ─────────────────────────────────────────────────
    def _append_log(self, name: str, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        self._logs[name].append(line)

    def get_logs(self, name: str, limit: int = 200) -> list:
        logs = list(self._logs.get(name, []))
        return logs[-limit:]

    def clear_logs(self, name: str):
        self._logs[name].clear()

    # ── 状态 ─────────────────────────────────────────────────
    def _miniapp_key(self, miniapp_id: str) -> str:
        return f"wechat_miniapp:{miniapp_id}"

    def _ensure_miniapp(self, miniapp_id: str) -> str:
        """确保 miniapp 的状态/日志/爬虫槽位存在，返回 key"""
        key = self._miniapp_key(miniapp_id)
        if key not in self._status:
            self._status[key] = {"running": False, "last_run": None, "last_result": None}
        if key not in self._logs:
            self._logs[key] = deque(maxlen=MAX_LOG_LINES)
        if key not in self._crawlers:
            self._crawlers[key] = None
        return key

    # ── 状态 ─────────────────────────────────────────────────
    def get_status(self, name: str) -> dict:
        with self._status_lock:
            return dict(self._status.get(name, {}))

    def get_all_status(self) -> dict:
        with self._status_lock:
            result = {
                "roujiaosuo": dict(self._status["roujiaosuo"]),
                "beeftochina": dict(self._status["beeftochina"]),
                "mooket": dict(self._status["mooket"]),
                "mooket_macro": dict(self._status["mooket_macro"]),
                "wechat_price": dict(self._status["wechat_price"]),
            }
            # 动态包含所有 miniapp 子状态
            for key, val in self._status.items():
                if key.startswith("wechat_miniapp:"):
                    result[key] = dict(val)
            return result

    # ── 肉交所爬虫 ───────────────────────────────────────────
    def start_roujiaosuo(self, catids: list[int] = None) -> bool:
        with self._status_lock:
            if self._status["roujiaosuo"]["running"]:
                return False
            self._status["roujiaosuo"]["running"] = True

        def _run():
            cfg = load_config()["roujiaosuo"]
            proxy_cfg = cfg.get("proxy", {})
            crawler = RoujiaosuoCrawler(
                db_path=ROUJIAOSUO_DB,
                use_proxy=proxy_cfg.get("enabled", False),
                proxy_address=proxy_cfg.get("address", ""),
                max_pages=cfg.get("max_pages", 2000),
                concurrent=cfg.get("concurrent", False),
                workers=cfg.get("workers", 5),
                timeout=cfg.get("timeout", 30),
                log_callback=lambda msg: self._append_log("roujiaosuo", msg),
            )
            with self._status_lock:
                self._crawlers["roujiaosuo"] = crawler
            try:
                # catids 为空 → run() 内部循环所有分类
                # catids 非空 → 逐个调用 run(catid=cid) 爬指定分类
                if not catids:
                    result = crawler.run()
                    with self._status_lock:
                        self._status["roujiaosuo"]["last_result"] = result
                        self._status["roujiaosuo"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                else:
                    all_results = []
                    for cid in catids:
                        if crawler.stop_flag:
                            break
                        result = crawler.run(catid=cid)
                        all_results.append(result)
                    final = all_results[-1] if all_results else {}
                    with self._status_lock:
                        self._status["roujiaosuo"]["last_result"] = final
                        self._status["roujiaosuo"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except Exception as e:
                logger.error(f"肉交所爬虫异常: {e}")
                self._append_log("roujiaosuo", f"爬虫异常: {e}")
            finally:
                with self._status_lock:
                    self._status["roujiaosuo"]["running"] = False
                    self._crawlers["roujiaosuo"] = None

        thread = threading.Thread(target=_run, daemon=True, name="roujiaosuo-crawler")
        thread.start()
        return True

    def stop_roujiaosuo(self):
        crawler = self._crawlers.get("roujiaosuo")
        if crawler:
            crawler.stop()

    # ── 必孚爬虫 ─────────────────────────────────────────────
    def start_beeftochina(self, start_date: str = None, end_date: str = None) -> bool:
        with self._status_lock:
            if self._status["beeftochina"]["running"]:
                return False
            self._status["beeftochina"]["running"] = True

        def _run():
            cfg = load_config()["beeftochina"]
            cfg_start_date = (cfg.get("start_date") or "").strip() or None
            cfg_end_date = (cfg.get("end_date") or "").strip() or None
            effective_start_date = start_date or cfg_start_date
            effective_end_date = end_date or cfg_end_date
            proxy_cfg = cfg.get("proxy", {})
            username = (cfg.get("username") or "").strip()
            password = (cfg.get("password") or "").strip()
            if not username or not password:
                self._append_log("beeftochina", "缺少必孚账号或密码，请先在爬虫配置中填写后再启动")
                with self._status_lock:
                    self._status["beeftochina"]["last_result"] = {"success": False, "error": "missing_credentials"}
                    self._status["beeftochina"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    self._status["beeftochina"]["running"] = False
                return

            try:
                crawler = BeefToChinaCrawler(
                    db_path=MARKET_PRICES_DB,
                    username=username,
                    password=password,
                    use_proxy=proxy_cfg.get("enabled", False),
                    proxy_address=proxy_cfg.get("address", ""),
                    page_timeout=cfg.get("page_timeout", 30),
                    implicit_wait=cfg.get("implicit_wait", 10),
                    log_callback=lambda msg: self._append_log("beeftochina", msg),
                )
                with self._status_lock:
                    self._crawlers["beeftochina"] = crawler
                result = crawler.run(start_date=effective_start_date, end_date=effective_end_date)
                with self._status_lock:
                    self._status["beeftochina"]["last_result"] = result
                    self._status["beeftochina"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except Exception as e:
                logger.exception("必孚爬虫异常")
                self._append_log("beeftochina", f"爬虫异常: {type(e).__name__}: {e}")
            finally:
                with self._status_lock:
                    self._status["beeftochina"]["running"] = False
                    self._crawlers["beeftochina"] = None

        thread = threading.Thread(target=_run, daemon=True, name="beeftochina-crawler")
        thread.start()
        return True

    def stop_beeftochina(self):
        crawler = self._crawlers.get("beeftochina")
        if crawler:
            crawler.stop()

    # ── 牧集爬虫 ─────────────────────────────────────────────
    def start_mooket(
        self, phone: str = None, sms_code: str = None, request_sms: bool = False, product_category: str = ""
    ) -> bool:
        with self._status_lock:
            if self._status["mooket"]["running"]:
                return False
            self._status["mooket"]["running"] = True
            self._status["mooket"]["last_result"] = None  # 清除残留的 relogin_required 状态
            self._status["mooket"]["current_category"] = product_category or ""  # 记录当前分类

        def _run():
            cfg = load_config().get("mooket", {})
            proxy_cfg = cfg.get("proxy", {})
            crawler = MooketCrawler(
                log_callback=lambda msg: self._append_log("mooket", msg),
                use_proxy=proxy_cfg.get("enabled", False),
                proxy_address=proxy_cfg.get("address", ""),
                phone=(phone or "").strip(),
                sms_code=(sms_code or "").strip(),
                request_sms=bool(request_sms),
                product_category=(product_category or "").strip(),
                concurrency=cfg.get("concurrency", 1),
                timeout=cfg.get("timeout", 30),
            )
            with self._status_lock:
                self._crawlers["mooket"] = crawler
            try:
                result = crawler.run()
                with self._status_lock:
                    self._status["mooket"]["last_result"] = result
                    self._status["mooket"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except MooketReloginRequired:
                self._append_log("mooket", "牧集站点需要重新登录（请在前端输入手机号与验证码后重试）")
                with self._status_lock:
                    self._status["mooket"]["last_result"] = {"relogin_required": True}
                    self._status["mooket"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except Exception as e:
                import traceback as _tb

                _tb_str = _tb.format_exc()
                if crawler.stop_flag:
                    # 用户点了停止 —— 属于预期路径，
                    # 打印 traceback 只会让用户以为「停止」操作失败了。
                    logger.info("牧集爬虫已被用户中断: %s", e)
                    self._append_log("mooket", "爬虫已被停止，正在清理资源")
                    with self._status_lock:
                        self._status["mooket"]["last_result"] = {
                            "stopped": True,
                            "reason": str(e) or type(e).__name__,
                        }
                elif is_interruption_error(e):
                    # 浏览器/页面自行崩溃（用户没点停止）：不能伪装成用户停止，
                    # 记 WARNING 并用 crashed 标记，保证真实故障可观测。
                    logger.warning("牧集爬虫被中断（非用户停止）: %s", e)
                    self._append_log("mooket", f"爬虫被浏览器异常中断: {type(e).__name__}: {e}")
                    with self._status_lock:
                        self._status["mooket"]["last_result"] = {
                            "crashed": True,
                            "reason": str(e) or type(e).__name__,
                        }
                else:
                    logger.exception("牧集爬虫异常")
                    self._append_log("mooket", f"爬虫异常: {type(e).__name__}: {e}")
                    # 输出完整 traceback 到前端日志，方便定位
                    for _line in _tb_str.strip().split("\n")[-8:]:
                        self._append_log("mooket", f"  TRACE: {_line}")
            finally:
                with self._status_lock:
                    self._status["mooket"]["running"] = False
                    self._crawlers["mooket"] = None

        thread = threading.Thread(target=_run, daemon=True, name="mooket-crawler")
        thread.start()
        return True

    def request_mooket_sms(self, phone: str) -> bool:
        if not (phone or "").strip():
            return False

        def _run():
            cfg = load_config().get("mooket", {})
            proxy_cfg = cfg.get("proxy", {})
            crawler = MooketCrawler(
                log_callback=lambda msg: self._append_log("mooket", msg),
                use_proxy=proxy_cfg.get("enabled", False),
                proxy_address=proxy_cfg.get("address", ""),
                phone=phone.strip(),
                request_sms=True,
            )
            try:
                crawler.run()
            except MooketReloginRequired:
                # 发送验证码流程结束后会回到登录态检查，这里视为正常
                pass
            except Exception as e:
                if is_interruption_error(e):
                    logger.info("牧集验证码请求被中断: %s", e)
                    self._append_log("mooket", "验证码请求已中断")
                else:
                    logger.exception("牧集验证码请求异常")
                    self._append_log("mooket", f"验证码请求异常: {type(e).__name__}: {e}")

        thread = threading.Thread(target=_run, daemon=True, name="mooket-sms-request")
        thread.start()
        return True

    def stop_mooket(self):
        crawler = self._crawlers.get("mooket")
        if crawler:
            crawler.stop()

    def stop_mooket_macro(self):
        service = self._crawlers.get("mooket_macro")
        if service:
            service.stop()
            self._append_log("mooket_macro", "已发送停止信号，等待当前指标处理结束")

    def update_mooket_category(self, category: str):
        """更新牧集爬虫当前分类（供爬虫内部调用）"""
        with self._status_lock:
            self._status["mooket"]["current_category"] = category

    # ── 公众号价格爬虫 ────────────────────────────────────────
    def start_wechat_price(self, accounts: list[str] | None = None, keywords: list[str] | None = None) -> bool:
        """启动公众号价格爬虫（子进程运行 wechat_price_crawler 模块）"""
        import subprocess

        with self._status_lock:
            if self._status["wechat_price"]["running"]:
                return False
            self._status["wechat_price"]["running"] = True
            self._status["wechat_price"]["last_result"] = None

        def _run():
            self._append_log("wechat_price", "公众号价格爬虫启动中…")
            try:
                cfg = load_config().get("wechat_price", {})
                # 计算 backend 目录路径（当前文件在 backend/crawlers/）
                backend_dir = Path(__file__).resolve().parent.parent
                # 使用 python -m 方式运行模块
                cmd = ["python", "-m", "src.apps.crawler.infrastructure.wechat_price_crawler"]

                # 优先用前端传参，其次用 config.json 配置，都为空则用内置默认名单
                _accts = accounts if accounts else cfg.get("accounts", [])
                _kws = keywords if keywords else cfg.get("keywords", [])
                if not _accts:
                    _accts = _DEFAULT_WECHAT_ACCOUNTS
                    self._append_log("wechat_price", f"使用内置默认公众号名单（共 {len(_accts)} 个）")
                if not _kws:
                    _kws = _DEFAULT_WECHAT_KEYWORDS
                if _accts:
                    cmd.extend(["--accounts", ",".join(_accts)])
                if _kws:
                    cmd.extend(["--keywords", ",".join(_kws)])
                max_articles = cfg.get("max_articles", 5000)
                cmd.extend(["--max", str(max_articles)])

                # 默认只爬取 2026-06-20 之后的文章
                after_date = cfg.get("after_date", "2026-06-20")
                cmd.extend(["--after", after_date])

                # 默认输出到桌面
                output_dir = cfg.get("output_dir", str(Path.home() / "Desktop" / "公众号报价爬虫"))
                cmd.extend(["--output", output_dir])

                # 增量模式
                if cfg.get("incremental", False):
                    cmd.append("--incremental")

                self._append_log("wechat_price", f"执行: {' '.join(cmd)}")
                self._append_log("wechat_price", f"工作目录: {backend_dir}")

                proc = subprocess.Popen(
                    cmd,
                    cwd=str(backend_dir),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                with self._status_lock:
                    self._crawlers["wechat_price"] = proc

                for line in proc.stdout:
                    line = line.rstrip()
                    if line:
                        self._append_log("wechat_price", line)

                proc.wait()
                rc = proc.returncode
                with self._status_lock:
                    self._status["wechat_price"]["last_result"] = {"exit_code": rc}
                    self._status["wechat_price"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if rc == 0:
                    self._append_log("wechat_price", "公众号价格爬虫执行完成 ✓")
                else:
                    self._append_log("wechat_price", f"公众号价格爬虫异常退出 (code={rc})")
            except FileNotFoundError:
                self._append_log("wechat_price", "错误: 找不到 Python 解释器")
                with self._status_lock:
                    self._status["wechat_price"]["last_result"] = {"error": "python_not_found"}
            except Exception as e:
                self._append_log("wechat_price", f"爬虫异常: {type(e).__name__}: {e}")
                with self._status_lock:
                    self._status["wechat_price"]["last_result"] = {"error": str(e)}
            finally:
                with self._status_lock:
                    self._status["wechat_price"]["running"] = False
                    self._crawlers["wechat_price"] = None

        thread = threading.Thread(target=_run, daemon=True, name="wechat-price-crawler")
        thread.start()
        return True

    def stop_wechat_price(self):
        """停止公众号价格爬虫子进程"""
        proc = self._crawlers.get("wechat_price")
        if proc and hasattr(proc, "terminate"):
            self._append_log("wechat_price", "发送终止信号…")
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                logger.exception("Unexpected error in scheduler")

                proc.kill()
            self._append_log("wechat_price", "公众号价格爬虫已停止")

    # ── AAFC 资讯采集 ─────────────────────────────────────
    def start_aafc_news(self) -> bool:
        """启动 AAFC 加拿大牛肉供需报告采集（子进程运行 aafc_news_crawler 模块）"""
        import subprocess

        with self._status_lock:
            if self._status["aafc_news"]["running"]:
                return False
            self._status["aafc_news"]["running"] = True
            self._status["aafc_news"]["last_result"] = None

        def _run():
            self._append_log("aafc_news", "AAFC 资讯采集启动中…")
            try:
                backend_dir = Path(__file__).resolve().parent.parent
                cmd = ["python", "-m", "src.apps.crawler.infrastructure.aafc_news_crawler"]

                self._append_log("aafc_news", f"执行: {' '.join(cmd)}")
                self._append_log("aafc_news", f"工作目录: {backend_dir}")

                proc = subprocess.Popen(
                    cmd,
                    cwd=str(backend_dir),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                with self._status_lock:
                    self._crawlers["aafc_news"] = proc

                for line in proc.stdout:
                    line = line.rstrip()
                    if line:
                        self._append_log("aafc_news", line)

                proc.wait()
                rc = proc.returncode
                with self._status_lock:
                    self._status["aafc_news"]["last_result"] = {"exit_code": rc}
                    self._status["aafc_news"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if rc == 0:
                    self._append_log("aafc_news", "AAFC 资讯采集完成 ✓")
                else:
                    self._append_log("aafc_news", f"AAFC 资讯采集异常退出 (code={rc})")
            except FileNotFoundError:
                self._append_log("aafc_news", "错误: 找不到 Python 解释器")
                with self._status_lock:
                    self._status["aafc_news"]["last_result"] = {"error": "python_not_found"}
            except Exception as e:
                self._append_log("aafc_news", f"采集异常: {type(e).__name__}: {e}")
                with self._status_lock:
                    self._status["aafc_news"]["last_result"] = {"error": str(e)}
            finally:
                with self._status_lock:
                    self._status["aafc_news"]["running"] = False
                    self._crawlers["aafc_news"] = None

        thread = threading.Thread(target=_run, daemon=True, name="aafc-news-crawler")
        thread.start()
        return True

    def stop_aafc_news(self):
        """停止 AAFC 资讯采集子进程"""
        proc = self._crawlers.get("aafc_news")
        if proc and hasattr(proc, "terminate"):
            self._append_log("aafc_news", "发送终止信号…")
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                logger.exception("Unexpected error in scheduler")

                proc.kill()
            self._append_log("aafc_news", "AAFC 资讯采集已停止")

    # ── 牧集宏观数据同步 ─────────────────────────────────────
    def start_mooket_macro_sync(
        self, keyword: str = "", limit: int = 0, page_size: int = 20, category: list[int] | None = None
    ) -> bool:
        with self._status_lock:
            if self._status["mooket_macro"]["running"]:
                return False
            self._status["mooket_macro"]["running"] = True
            self._status["mooket_macro"]["last_result"] = None

        def _run():
            self._append_log("mooket_macro", "开始同步牧集宏观数据")
            try:
                service = MooketMacroSyncService(log_callback=lambda msg: self._append_log("mooket_macro", msg))
                with self._status_lock:
                    self._crawlers["mooket_macro"] = service
                result = service.sync_macro_data(keyword=keyword, limit=limit, page_size=page_size, category=category)
                stop_prefix = "同步已停止" if result.get("stopped") else "同步完成"
                self._append_log(
                    "mooket_macro",
                    f"{stop_prefix}：处理 {result.get('processed_factors', 0)} 个指标，"
                    f"新增 {result.get('inserted', 0)} 条，跳过 {result.get('skipped', 0)} 条",
                )
                with self._status_lock:
                    self._status["mooket_macro"]["last_result"] = result
                    self._status["mooket_macro"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except MooketMacroAuthError as e:
                self._append_log("mooket_macro", f"同步失败：{e}")
                with self._status_lock:
                    self._status["mooket_macro"]["last_result"] = {
                        "success": False,
                        "relogin_required": True,
                        "message": str(e),
                    }
                    self._status["mooket_macro"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            except Exception as e:
                logger.exception("牧集宏观数据同步异常")
                self._append_log("mooket_macro", f"同步异常: {type(e).__name__}: {e}")
                with self._status_lock:
                    self._status["mooket_macro"]["last_result"] = {"success": False, "message": str(e)}
                    self._status["mooket_macro"]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            finally:
                with self._status_lock:
                    self._status["mooket_macro"]["running"] = False
                    self._crawlers["mooket_macro"] = None

        thread = threading.Thread(target=_run, daemon=True, name="mooket-macro-sync")
        thread.start()
        return True

    # ── 定时任务 ─────────────────────────────────────────────
    def setup_schedules(self):
        """根据配置文件注册定时任务"""
        schedule.clear()
        cfg = load_config()

        rj_cfg = cfg.get("roujiaosuo", {})
        if rj_cfg.get("enabled", True):
            catids = rj_cfg.get("catid") or None
            for t in rj_cfg.get("schedule", ["09:00", "12:00", "15:00", "18:00"]):
                schedule.every().day.at(t).do(self.start_roujiaosuo, catids=catids)
                logger.info(f"肉交所定时任务: {t}")

        btc_cfg = cfg.get("beeftochina", {})
        if btc_cfg.get("enabled", True):
            schedule_start_date = (btc_cfg.get("start_date") or "").strip() or None
            schedule_end_date = (btc_cfg.get("end_date") or "").strip() or None
            for t in btc_cfg.get("schedule", ["09:00", "12:00", "15:00", "18:00"]):
                schedule.every().day.at(t).do(
                    self.start_beeftochina,
                    start_date=schedule_start_date,
                    end_date=schedule_end_date,
                )
                logger.info(f"必孚定时任务: {t}")

        m_cfg = cfg.get("mooket", {})
        if m_cfg.get("enabled", True):
            for t in m_cfg.get("schedule", ["09:00", "12:00", "15:00", "18:00"]):
                # 分钟数随机偏移（保持大致时间在9/12/15/18点附近）
                hour = int(t.split(":")[0])
                random_minute = random.randint(0, 59)
                random_time = f"{hour:02d}:{random_minute:02d}"
                schedule.every().day.at(random_time).do(self.start_mooket)
                logger.info(f"牧集定时任务: {random_time}（原计划 {t}）")

        mm_cfg = cfg.get("mooket_macro", {})
        if mm_cfg.get("enabled", False):
            macro_keyword = (mm_cfg.get("keyword") or "").strip()
            macro_limit = int(mm_cfg.get("limit", 0) or 0)
            macro_page_size = int(mm_cfg.get("page_size", 20) or 20)
            macro_category = mm_cfg.get("category") or [1, 2, 3, 4, 5, 6, 7, 8]
            for t in mm_cfg.get("schedule", ["09:30", "12:30", "15:30", "18:30"]):
                hour = int(t.split(":")[0])
                random_minute = random.randint(0, 59)
                random_time = f"{hour:02d}:{random_minute:02d}"
                schedule.every().day.at(random_time).do(
                    self.start_mooket_macro_sync,
                    keyword=macro_keyword,
                    limit=macro_limit,
                    page_size=macro_page_size,
                    category=macro_category,
                )
                logger.info(f"牧集宏观数据定时任务: {random_time}（原计划 {t}）")

    def start_schedule_thread(self):
        """启动定时任务后台线程"""
        if self._schedule_running:
            return
        self.setup_schedules()
        self.setup_cattle_global_jobs()
        self._schedule_running = True

        def _loop():
            while self._schedule_running:
                schedule.run_pending()
                time.sleep(30)

        self._schedule_thread = threading.Thread(target=_loop, daemon=True, name="crawler-scheduler")
        self._schedule_thread.start()
        logger.info("爬虫定时调度线程已启动")

    def stop_schedule_thread(self):
        self._schedule_running = False
        schedule.clear()

    def reload_schedules(self):
        """配置更新后重新加载定时任务"""
        schedule.clear()
        self.setup_schedules()
        self.setup_cattle_global_jobs()

    def run_schedule_cycle(self) -> None:
        """执行一轮调度检查（供 APScheduler 任务调用）。

        调用 schedule.run_pending() 检查是否有待执行的定时任务。
        与 start_schedule_thread 不同，此方法是一次性调用，适合
        作为 APScheduler 的子任务定期触发。
        """
        schedule.run_pending()

    # ── 小程序爬虫 ─────────────────────────────────────
    def start_wechat_miniapp(
        self,
        miniapp_id: str = "cokuai",
        category: str | None = None,
        max_pages: int | None = None,
        page_size: int | None = None,
        incremental: bool | None = None,
    ) -> bool:
        """启动小程序价格爬虫（线程内运行）"""
        key = self._ensure_miniapp(miniapp_id)
        with self._status_lock:
            if self._status[key]["running"]:
                return False
            self._status[key]["running"] = True
            self._status[key]["last_result"] = None

        def _run():
            # 显式导入所有爬虫子类以触发 __init_subclass__ 注册
            import backend.src.apps.business_crawler.infrastructure.crawlers.miniapp.abagui_crawler  # noqa: F401
            import backend.src.apps.business_crawler.infrastructure.crawlers.miniapp.cokuai_crawler  # noqa: F401
            from backend.src.apps.business_crawler.infrastructure.anti_crawl import RequestBudget
            from backend.src.apps.business_crawler.infrastructure.config import MARKET_PRICES_DB, load_config
            from backend.src.apps.business_crawler.infrastructure.crawlers.miniapp.base_crawler import CRAWLER_REGISTRY

            # 任务级预算 — 150 次硬上限（与牛小号共享）
            RequestBudget.reset()
            RequestBudget.configure(total_budget=140)

            cfg = load_config().get("wechat_miniapp", {})
            miniapp_cfg = cfg.get("miniapps", {}).get(miniapp_id, {})

            crawler_cls = CRAWLER_REGISTRY.get(miniapp_id)
            if not crawler_cls:
                self._append_log(key, f"未知小程序: {miniapp_id}")
                with self._status_lock:
                    self._status[key]["running"] = False
                return

            crawler = crawler_cls(
                db_path=MARKET_PRICES_DB,
                config={
                    "api_url": miniapp_cfg.get("api_url", ""),
                    "auth_config": miniapp_cfg.get("auth_config", {}),
                    "headers": miniapp_cfg.get("headers", {}),
                    "max_pages": miniapp_cfg.get("max_pages", 5),
                    "incremental": miniapp_cfg.get("incremental", True),
                },
            )

            # Hook: 将 crawler 的日志写入 scheduler 日志系统
            orig_write_log = crawler._write_log

            def hooked_write_log(line: str, level: str = "INFO"):
                self._append_log(key, line)
                orig_write_log(line, level)

            crawler._write_log = hooked_write_log  # type: ignore[assignment]

            with self._status_lock:
                self._crawlers[key] = crawler

            crawler.start(
                category=category,
                max_pages=max_pages or cfg.get("max_pages", 3),  # 默认 3 页（防风控）
                page_size=page_size or cfg.get("page_size", 50),
                incremental=(
                    incremental
                    if incremental is not None
                    else cfg.get("miniapps", {}).get(miniapp_id, {}).get("incremental", True)
                ),
            )

            # 等待爬虫线程完成
            import time as _time

            while crawler.running:
                _time.sleep(1)

        def _cleanup(err: str | None = None):
            if err:
                self._append_log(key, f"爬虫异常: {err}")
            with self._status_lock:
                self._status[key]["running"] = False
                self._status[key]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def _run_wrapper():
            try:
                _run()
            except Exception as e:
                _cleanup(str(e))
            else:
                _cleanup()

        t = threading.Thread(target=_run_wrapper, daemon=True)
        t.start()
        return True

    def stop_wechat_miniapp(self, miniapp_id: str = "cokuai"):
        """停止小程序爬虫"""
        key = self._miniapp_key(miniapp_id)
        crawler = self._crawlers.get(key)
        if crawler and hasattr(crawler, "stop"):
            self._append_log(key, "发送停止信号…")
            crawler.stop()

    # ── 牛小号 爬虫（独立，直写 market_prices.db，不与微信小程序爬虫共用）───
    def start_niuxiaohao(
        self,
        max_records: int = 0,
        start_date: str = "",
        end_date: str = "",
    ) -> bool:
        """启动 牛小号 报盘爬虫（线程内运行）"""
        name = "niuxiaohao"
        with self._status_lock:
            if self._status[name]["running"]:
                return False
            self._status[name]["running"] = True
            self._status[name]["last_result"] = None

        def _run():
            import sys

            from backend.src.apps.business_crawler.infrastructure.anti_crawl import RequestBudget
            from backend.src.apps.business_crawler.infrastructure.crawlers.niuxiaohao import NiuxiaohaoCrawler

            # 任务级预算 — 150 次硬上限（含酷快）
            RequestBudget.reset()
            RequestBudget.configure(total_budget=140)

            crawler = NiuxiaohaoCrawler(
                max_records=max_records,
                start_date=start_date,
                end_date=end_date,
            )
            self._crawlers[name] = crawler

            # 重定向 stdout，把 print() 输出转发到 _append_log()
            class _LogWriter:
                def __init__(self, scheduler, crawler_name):
                    self._scheduler = scheduler
                    self._name = crawler_name
                    self._buffer = ""

                def write(self, text):
                    if text and text != "\n":
                        self._buffer += text
                        if "\n" in self._buffer:
                            lines = self._buffer.split("\n")
                            for line in lines[:-1]:
                                if line.strip():
                                    self._scheduler._append_log(self._name, line.strip())
                            self._buffer = lines[-1]

                def flush(self):
                    if self._buffer.strip():
                        self._scheduler._append_log(self._name, self._buffer.strip())
                        self._buffer = ""

            old_stdout = sys.stdout
            sys.stdout = _LogWriter(self, name)

            try:
                result = crawler.run()
                with self._status_lock:
                    self._status[name]["last_result"] = result
            except Exception as e:
                import traceback as _tb

                _tb_lines = _tb.format_exc()
                self._append_log(name, f"爬虫异常: {e}")
                for _ln in _tb_lines.splitlines():
                    self._append_log(name, _ln)
                with self._status_lock:
                    self._status[name]["last_result"] = {
                        "success": False,
                        "error": str(e),
                    }
            finally:
                sys.stdout = old_stdout
                with self._status_lock:
                    self._status[name]["running"] = False
                    self._status[name]["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return True

    def stop_niuxiaohao(self):
        """停止 牛小号 爬虫"""
        name = "niuxiaohao"
        crawler = self._crawlers.get(name)
        if crawler:
            crawler.stop_flag = True
            self._append_log(name, "发送停止信号…")

    # ── Cattle Global 数据采集调度 ────────────────────────────

    def setup_cattle_global_jobs(self) -> None:
        """从 config.json 的 cattle_global.sources 读取配置并注册定时任务。

        为每个 enabled=true 的源注册 schedule 任务：
        - daily: schedule.every().day.at("09:00").do(...)
        - weekly: schedule.every().monday.at("08:00").do(...)
        - monthly: 使用 _schedule_monthly_job 辅助
        """
        cfg = load_config()
        cg_cfg = cfg.get("cattle_global", {})
        sources_cfg = cg_cfg.get("sources", {})

        if not cg_cfg.get("enabled", False):
            logger.info("Cattle Global scheduling is disabled in config")
            return

        day_map: dict[str, int] = {
            "monday": 0,
            "tuesday": 1,
            "wednesday": 2,
            "thursday": 3,
            "friday": 4,
            "saturday": 5,
            "sunday": 6,
        }

        # Shipping 数据源名称（用于路由到 _run_shipping_fetch）
        _shipping_sources: set[str] = {"cicfi", "scfi", "ccfi", "bdi", "bdti"}

        registered = 0
        for source_name, source_cfg in sources_cfg.items():
            if not source_cfg.get("enabled", True):
                continue

            schedule_type = source_cfg.get("schedule", "daily")
            job_time = source_cfg.get("time", "09:00")

            # 选择 job 函数：shipping 源用 _run_shipping_fetch，否则用 _run_cattle_job
            is_shipping = source_name.lower() in _shipping_sources
            if is_shipping:
                job_func = self._run_shipping_fetch
            else:
                job_func = self._run_cattle_job

            try:
                if schedule_type == "daily":
                    schedule.every().day.at(job_time).do(job_func, source_name=source_name)
                    logger.info("Cattle Global daily job: %s at %s", source_name, job_time)
                    registered += 1

                elif schedule_type == "weekly":
                    day_name = source_cfg.get("day", "monday")
                    _day_num = day_map.get(day_name.lower(), 0)
                    job = schedule.every()
                    job = getattr(job, day_name.lower())
                    job.at(job_time).do(job_func, source_name=source_name)
                    logger.info(
                        "Cattle Global weekly job: %s every %s at %s",
                        source_name,
                        day_name,
                        job_time,
                    )
                    registered += 1

                elif schedule_type == "monthly":
                    day_of_month = source_cfg.get("day_of_month", 1)
                    _schedule_monthly_cattle_job(source_name, day_of_month, job_time, job_func)
                    logger.info(
                        "Cattle Global monthly job: %s day %d at %s",
                        source_name,
                        day_of_month,
                        job_time,
                    )
                    registered += 1

                else:
                    logger.warning(
                        "Cattle Global unknown schedule type '%s' for %s",
                        schedule_type,
                        source_name,
                    )

            except Exception as exc:
                logger.error("Cattle Global failed to register job for %s: %s", source_name, exc)

        logger.info("Cattle Global registered %d scheduled jobs", registered)

    def _run_shipping_fetch(self, source_name: str) -> None:
        """执行单个 Shipping 数据源采集任务（通过 cattle_global Collector）。

        流程：
        1. 记录开始日志
        2. 通过 COLLECTOR_REGISTRY 获取对应采集器
        3. 执行采集并记录结果
        4. 异常时 logging.ERROR
        """
        import asyncio

        started_at = datetime.utcnow()
        self._append_log(f"shipping:{source_name}", f"Starting fetch for {source_name}")
        logger.info("Shipping: starting fetch for %s", source_name)

        rows_inserted = 0

        try:
            result = asyncio.run(self._run_shipping_async(source_name))
            rows_inserted = result.get("rows_inserted", 0)

            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds()
            self._append_log(
                f"shipping:{source_name}",
                f"Completed: {rows_inserted} rows, {duration:.1f}s",
            )
            logger.info(
                "Shipping: fetch completed for %s: %d rows, %.1fs",
                source_name,
                rows_inserted,
                duration,
            )

        except Exception as exc:
            datetime.utcnow()  # completed_at
            logger.exception("Shipping: fetch failed for %s", source_name)
            self._append_log(
                f"shipping:{source_name}",
                f"Failed: {type(exc).__name__}: {exc}",
            )

    async def _run_shipping_async(self, source_name: str) -> dict:
        """异步执行 Shipping 数据采集（通过 cattle_global Collector）。

        从 COLLECTOR_REGISTRY 获取对应采集器，调用 _fetch_external 完成采集。

        Args:
            source_name: 数据源名称（小写，如 cicfi/scfi/ccfi/bdi/bdti）

        Returns:
            {"status": str, "rows_inserted": int, "error": str | None}
        """
        from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import COLLECTOR_REGISTRY

        if source_name not in COLLECTOR_REGISTRY:
            return {
                "status": "failed",
                "rows_inserted": 0,
                "error": f"Unknown shipping source: {source_name}",
            }

        try:
            collector_cls = COLLECTOR_REGISTRY[source_name]
            collector = collector_cls()
            fetch_result = await collector._fetch_external(full_refresh=False)

            return {
                "status": "success" if fetch_result.success else "failed",
                "rows_inserted": fetch_result.rows_inserted,
                "error": None if fetch_result.success else f"{fetch_result.rows_errors} errors",
            }
        except Exception as exc:
            return {
                "status": "failed",
                "rows_inserted": 0,
                "error": str(exc),
            }

    def _run_cattle_job(self, source_name: str) -> None:
        """执行单个 Cattle Global 数据源采集任务。

        流程：
        1. 记录开始日志
        2. 调用同步采集函数 _run_cattle_sync（内部以 asyncio.run 执行领域层 fetch_source）
        3. 记录结束日志 + 写入 crawl_log
        4. 异常时 logging.ERROR + 写入 crawl_log (status=failed)
        """
        started_at = datetime.utcnow()
        self._append_log(f"cattle_global:{source_name}", f"Starting fetch for {source_name}")
        logger.info("Cattle Global: starting fetch for %s", source_name)

        rows_inserted = 0
        error_message: str | None = None
        status = "success"

        try:
            # 同步采集函数（内部以 asyncio.run 执行领域层 fetch_source）
            result = self._run_cattle_sync(source_name)
            rows_inserted = result.get("rows_inserted", 0)
            status = result.get("status", "success")
            error_message = result.get("error")

            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds()
            self._append_log(
                f"cattle_global:{source_name}",
                f"Completed: {rows_inserted} rows, {duration:.1f}s",
            )
            logger.info(
                "Cattle Global: fetch completed for %s: %d rows, %.1fs",
                source_name,
                rows_inserted,
                duration,
            )

        except Exception as exc:
            completed_at = datetime.utcnow()
            status = "failed"
            error_message = str(exc)
            logger.exception("Cattle Global: fetch failed for %s", source_name)
            self._append_log(
                f"cattle_global:{source_name}",
                f"Failed: {type(exc).__name__}: {exc}",
            )

        # 写入 crawl_log
        try:
            self._save_cattle_crawl_log(
                source_name=source_name,
                status=status,
                rows_inserted=rows_inserted,
                error_message=error_message,
                started_at=started_at,
                completed_at=completed_at,
            )
        except Exception as exc:
            logger.warning("Cattle Global: failed to save crawl_log for %s: %s", source_name, exc)

    def _run_cattle_sync(self, source_name: str) -> dict:
        """同步执行 Cattle Global 数据采集。

        由 schedule 库的专属同步线程经 _run_cattle_job 调用，
        内部以 asyncio.run() 执行领域层 CattleGlobalDomainService.fetch_source。
        需要创建独立的 DB Session 和领域服务。

        Args:
            source_name: 数据源名称

        Returns:
            {"status": str, "rows_inserted": int, "error": str | None}
        """
        import asyncio

        from backend.src.apps.crawler.cattle_global.domain.services import CattleGlobalDomainService
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
            SqlCrawlCheckpointRepository,
            SqlDataQueryRepository,
            SqlDataSourceRepository,
            SqlFetchTaskRepository,
        )
        from backend.src.db.engine import get_sync_session

        session = get_sync_session()
        try:
            source_repo = SqlDataSourceRepository(session)
            task_repo = SqlFetchTaskRepository(session)
            checkpoint_repo = SqlCrawlCheckpointRepository(session)
            query_repo = SqlDataQueryRepository(session=session)

            service = CattleGlobalDomainService(
                session=session,
                source_repo=source_repo,
                task_repo=task_repo,
                checkpoint_repo=checkpoint_repo,
                query_repo=query_repo,
            )

            task = asyncio.run(service.fetch_source(source_name))

            rows_inserted = task.rows_fetched
            status = "success" if task.status.value == "completed" else "failed"
            error = task.error_message

            return {
                "status": status,
                "rows_inserted": rows_inserted,
                "error": error,
            }

        except Exception as exc:
            return {
                "status": "failed",
                "rows_inserted": 0,
                "error": str(exc),
            }
        finally:
            session.close()

    def _save_cattle_crawl_log(
        self,
        source_name: str,
        status: str,
        rows_inserted: int,
        error_message: str | None,
        started_at: datetime,
        completed_at: datetime,
    ) -> None:
        """写入 crawl_log 到 cattle_global.db。

        Args:
            source_name: 数据源名称
            status: "success" / "failed" / "skipped"
            rows_inserted: 插入行数
            error_message: 错误信息
            started_at: 开始时间
            completed_at: 完成时间
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import (
            CrawlLogRepository,
        )
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.crawl_log import CrawlStatus

        session = get_sync_session()
        try:
            repo = CrawlLogRepository(session)
            crawl_status = CrawlStatus.SUCCESS if status == "success" else CrawlStatus.FAILED

            import asyncio as _asyncio

            _asyncio.run(
                repo.save_log(
                    source_name=source_name,
                    table_name="all",
                    status=crawl_status,
                    rows_inserted=rows_inserted,
                    error_message=error_message,
                    started_at=started_at,
                    completed_at=completed_at,
                )
            )
        except Exception as exc:
            logger.warning("Failed to save crawl_log: %s", exc)
        finally:
            session.close()

    def get_niuxiaohao_stats(self) -> dict:
        """获取 牛小号 爬虫统计（含 market_prices + wechat_oa）"""

        stats = {"total": 0, "products": 0, "today": 0, "last_update": None, "wechat_oa": 0}
        try:
            conn = sqlite3.connect(MARKET_PRICES_DB, timeout=30)
            row = conn.execute("SELECT COUNT(*) FROM products WHERE data_source='niuxiaohao'").fetchone()
            total_products = int(row[0]) if row and row[0] is not None else 0
            row = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code=pr.sku_code WHERE pr.data_source='niuxiaohao'"
            ).fetchone()
            total_prices = int(row[0]) if row and row[0] is not None else 0
            today = datetime.now().strftime("%m月%d日")
            row = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code=pr.sku_code WHERE pr.data_source='niuxiaohao' AND p.date=?",
                (today,),
            ).fetchone()
            today_count = int(row[0]) if row and row[0] is not None else 0
            row = conn.execute(
                "SELECT MAX(p.date) FROM prices p JOIN products pr ON p.sku_code=pr.sku_code WHERE pr.data_source='niuxiaohao'"
            ).fetchone()
            last = row[0] if row else None
            conn.close()
            stats = {
                "total": total_prices,
                "products": total_products,
                "today": today_count,
                "last_update": last,
                "wechat_oa": 0,
            }
        except Exception:
            logger.exception("Unexpected error in scheduler")

            pass

        # wechat_oa DB 统计
        try:
            oa_conn = sqlite3.connect(str(WECHAT_OA_DB), timeout=30)
            row = oa_conn.execute(
                "SELECT COUNT(*) FROM wechat_oa_prices WHERE source_miniapp='niuxiaohao'"
            ).fetchone()
            oa_count = int(row[0]) if row and row[0] is not None else 0
            oa_conn.close()
            stats["wechat_oa"] = oa_count
        except Exception:
            logger.exception("Unexpected error in scheduler")

            pass

        return stats


def _schedule_monthly_cattle_job(
    source_name: str,
    day_of_month: int,
    job_time: str,
    job_func: callable,
) -> None:
    """为每月指定日期注册定时任务。

    schedule 库不原生支持 monthly on day N，用 daily + 日期判断模拟。

    Args:
        source_name: 数据源名称
        day_of_month: 每月第几天（1-28）
        job_time: 执行时间 "HH:MM"
        job_func: 任务函数
    """

    def _monthly_wrapper() -> None:
        """仅在每月指定日期执行。"""
        today = datetime.now()
        if today.day == day_of_month:
            job_func(source_name=source_name)
        else:
            logger.debug(
                "Cattle Global: skipping %s (today=%d, scheduled=%d)",
                source_name,
                today.day,
                day_of_month,
            )

    schedule.every().day.at(job_time).do(_monthly_wrapper)


# 全局单例
crawler_scheduler = CrawlerScheduler()
