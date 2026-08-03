"""
BaseMiniProgramCrawler — 微信小程序爬虫抽象基类
所有小程序爬虫（酷快、XXX）均继承此类，实现 fetch_prices() 方法。

插件化注册：CRAWLER_REGISTRY 为全局注册表，子类在模块加载时自动注册。
"""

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

# 注册表写入/快照锁，防止并发导入时字典变更导致遍历抛出 RuntimeError
_REGISTRY_LOCK = threading.Lock()


# ⚠️ 线程安全契约：任何遍历 CRAWLER_REGISTRY 的代码都必须通过以下快照函数，
# 禁止直接 for ... in CRAWLER_REGISTRY.values()/.items()/.keys()。
# 快照函数持 _REGISTRY_LOCK 复制列表，避免遍历时字典被并发修改。
def snapshot_registry() -> list[type["BaseMiniProgramCrawler"]]:
    """返回注册表值的线程安全快照，避免遍历时字典被并发修改。"""
    with _REGISTRY_LOCK:
        return list(CRAWLER_REGISTRY.values())


def snapshot_registry_items() -> list[tuple[str, type["BaseMiniProgramCrawler"]]]:
    """返回注册表键值对的线程安全快照。"""
    with _REGISTRY_LOCK:
        return list(CRAWLER_REGISTRY.items())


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
            with _REGISTRY_LOCK:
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
        import hashlib
        from datetime import datetime

        try:
            conn = self._get_conn()

            source_miniapp = data.get("source_miniapp", self.miniapp_id)
            data_source = (
                "酷快" if source_miniapp == "cokuai" else "阿巴圭" if source_miniapp == "abagui" else source_miniapp
            )

            date = data.get("published_date", "")

            product_category = ""
            product_name = ""

            if source_miniapp == "abagui":
                article_title = data.get("article_title", "")
                if article_title and " - " in article_title:
                    product_category = article_title.split(" - ")[0]
                else:
                    pos = data.get("product_category", "")
                    if "羊" in pos:
                        product_category = "羊产品"
                    elif "猪" in pos:
                        product_category = "猪产品"
                    else:
                        product_category = "牛产品"
                product_name = data.get("product_category", "")
            else:
                product_category = "牛产品"
                product_name = data.get("product_name", "")

            factory_code = data.get("part", "")
            origin = data.get("origin", "")

            raw_price = data.get("price")
            price = None
            if raw_price is not None:
                if source_miniapp == "cokuai":
                    price = float(raw_price) * 1000
                else:
                    price = float(raw_price)

            currency_type = "RMB"
            feeding_mode = data.get("feeding_mode", "")
            price_type = data.get("price_type", "")

            spec = data.get("spec", "")
            warehouse = data.get("warehouse", "")

            quantity_val = data.get("quantity", "")
            quantity_unit = data.get("quantity_unit", "")
            quantity = f"{quantity_val} {quantity_unit}".strip() if quantity_val else ""

            created_at = datetime.now().isoformat()

            # Generate sku_code
            raw_str = f"{data_source}|{origin}|{product_name}|{feeding_mode}"
            sku_code = "WX_" + hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:12].upper()

            # Insert into products
            conn.execute(
                """
                INSERT OR IGNORE INTO products (
                    sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, created_at),
            )

            # Insert into prices
            conn.execute(
                """
                INSERT INTO prices (
                    sku_code, factory_code, date, supply_type, price_type, price, currency_type, 
                    grade, spec, warehouse, quantity, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    sku_code,
                    factory_code,
                    date,
                    "现货",
                    price_type,
                    price,
                    currency_type,
                    "",
                    spec,
                    warehouse,
                    quantity,
                    created_at,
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
            logger.exception("Unexpected error in base_crawler")

            pass

    # ---- 统计 ----
    def get_stats(self) -> dict[str, Any]:
        try:
            conn = self._get_conn()
            data_source = (
                "酷快" if self.miniapp_id == "cokuai" else "阿巴圭" if self.miniapp_id == "abagui" else self.miniapp_id
            )
            total = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source=?",
                (data_source,),
            ).fetchone()[0]
            today = conn.execute(
                """SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code
                WHERE pr.data_source=? AND date(p.created_at)=date('now','localtime')""",
                (data_source,),
            ).fetchone()[0]
            last = conn.execute(
                "SELECT MAX(p.created_at) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source=?",
                (data_source,),
            ).fetchone()[0]
            conn.close()
            return {"total": total, "today": today, "last_update": last}
        except Exception:
            logger.exception("Unexpected error in base_crawler")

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
