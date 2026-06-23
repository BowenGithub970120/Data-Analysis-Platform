"""
BaseMiniProgramCrawler — 微信小程序爬虫抽象基类
所有小程序爬虫（酷快、XXX）均继承此类，实现 fetch_prices() 方法。

插件化注册：CRAWLER_REGISTRY 为全局注册表，子类在模块加载时自动注册。
"""

import json
import logging
import sqlite3
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# 全局注册表
CRAWLER_REGISTRY: dict[str, type["BaseMiniProgramCrawler"]] = {}


class BaseMiniProgramCrawler(ABC):
    """小程序爬虫基类

    子类实现:
        miniapp_id: str       — 唯一标识 (如 'cokuai')
        miniapp_name: str     — 显示名称 (如 '酷快')
        miniapp_emoji: str    — UI 图标 (如 '📱')
        default_headers: dict — 默认请求头
        fetch_prices(**kwargs) — 爬取价格数据，yield dict
    """

    miniapp_id: str = ""
    miniapp_name: str = ""
    miniapp_emoji: str = "📱"
    default_headers: dict[str, str] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.miniapp_id:
            CRAWLER_REGISTRY[cls.miniapp_id] = cls

    def __init__(self, db_path: str | Path, config: dict[str, Any] | None = None):
        self.db_path = str(db_path)
        self.config = config or {}
        self.stop_flag = False
        self.running = False
        self.logs: list[str] = []
        self._log_lock = threading.Lock()

    # ---- 数据库 ----
    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _insert_price(self, data: dict[str, Any]) -> bool:
        """插入价格数据，ON CONFLICT 忽略重复"""
        try:
            conn = self._get_conn()
            conn.execute(
                """INSERT OR IGNORE INTO wechat_miniapp_prices
                (source_miniapp, product_name, product_category, origin, part, price,
                 price_min, price_max, price_unit, price_type, quantity, quantity_unit,
                 published_date, article_url, article_title, raw_data,
                 feeding_mode, spec, warehouse, brand, remark)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    data.get("source_miniapp", self.miniapp_id),
                    data.get("product_name"),
                    data.get("product_category"),
                    data.get("origin"),
                    data.get("part"),
                    data.get("price"),
                    data.get("price_min"),
                    data.get("price_max"),
                    data.get("price_unit"),
                    data.get("price_type"),
                    data.get("quantity"),
                    data.get("quantity_unit"),
                    data.get("published_date"),
                    data.get("article_url"),
                    data.get("article_title"),
                    json.dumps(data.get("raw_data", {}), ensure_ascii=False),
                    data.get("feeding_mode"),
                    data.get("spec"),
                    data.get("warehouse"),
                    data.get("brand"),
                    data.get("remark"),
                ),
            )
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.warning(f"[{self.miniapp_id}] 插入价格失败: {e}")
            return False

    def _write_log(self, line: str, level: str = "INFO"):
        ts = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{ts}] [{level}] {line}"
        with self._log_lock:
            self.logs.append(formatted)
            if len(self.logs) > 500:
                self.logs = self.logs[-500:]
        try:
            conn = self._get_conn()
            conn.execute(
                "INSERT INTO mini_program_crawl_logs (miniapp_id, log_line, level) VALUES (?,?,?)",
                (self.miniapp_id, line, level),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

    # ---- 统计 ----
    def get_stats(self) -> dict[str, Any]:
        try:
            conn = self._get_conn()
            total = conn.execute(
                "SELECT COUNT(*) FROM wechat_miniapp_prices WHERE source_miniapp=?",
                (self.miniapp_id,),
            ).fetchone()[0]
            today = conn.execute(
                """SELECT COUNT(*) FROM wechat_miniapp_prices
                WHERE source_miniapp=? AND date(created_at)=date('now','localtime')""",
                (self.miniapp_id,),
            ).fetchone()[0]
            last = conn.execute(
                "SELECT MAX(created_at) FROM wechat_miniapp_prices WHERE source_miniapp=?",
                (self.miniapp_id,),
            ).fetchone()[0]
            conn.close()
            return {"total": total, "today": today, "last_update": last}
        except Exception:
            return {"total": 0, "today": 0, "last_update": None}

    def get_logs(self, limit: int = 200) -> list[str]:
        reversed_logs = list(reversed(self.logs))
        return reversed_logs[-limit:]

    # ---- 运行控制 ----
    def start(self, **kwargs):
        self.stop_flag = False
        self.running = True
        self._write_log(f"启动 {self.miniapp_name} 爬虫")

        def _run():
            count = 0
            try:
                for item in self.fetch_prices(**kwargs):
                    if self.stop_flag:
                        self._write_log("收到停止信号，终止爬取")
                        break
                    if self._insert_price(item):
                        count += 1
                self._write_log(f"爬取完成，共写入 {count} 条价格数据")
            except Exception as e:
                self._write_log(f"爬取异常: {e}", "ERROR")
                logger.exception(f"[{self.miniapp_id}] 爬取异常")
            finally:
                self.running = False

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return t

    def stop(self):
        self.stop_flag = True
        self._write_log("发送停止信号...")

    # ---- 子类实现 ----
    @abstractmethod
    def fetch_prices(self, **kwargs):
        """爬取价格数据，yield dict。子类必须实现。
        dict 字段: product_name, price, price_unit, price_type, product_category,
                   origin, part, quantity, quantity_unit, published_date,
                   article_url, article_title, raw_data
        """
        yield {}
