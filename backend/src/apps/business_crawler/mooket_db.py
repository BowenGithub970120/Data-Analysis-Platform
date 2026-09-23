"""
牧集爬虫 - 数据库操作模块
- 数据库初始化（建表、索引、列兼容）
- 产品/价格去重与保存
- 文本/数值工具函数
"""

import contextlib
import logging
import re
import sqlite3
import time
from datetime import datetime

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    return re.sub(r"\s+", "", (text or "").strip())


def to_float(text: str) -> float | None:
    if text is None:
        return None
    cleaned = text.replace("+", "").replace("%", "").strip()
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def normalize_mmdd(mmdd: str) -> str:
    """页面日期形如 04/02，统一转 YYYY-MM-DD"""
    mmdd = (mmdd or "").strip()
    if not mmdd:
        return ""
    year = datetime.now().year
    try:
        dt = datetime.strptime(f"{year}/{mmdd}", "%Y/%m/%d")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return mmdd


def split_feeding_product(raw_name: str) -> tuple[str, str]:
    text = (raw_name or "").strip()
    if "-" in text:
        feeding_mode, product_name = text.split("-", 1)
        return feeding_mode.strip(), product_name.strip()
    return "", text


def retry_sqlite(op_name: str, db_path: str, fn, max_retries: int = 5):
    """带重试的 SQLite 写操作，应对并发锁冲突（WAL mode）"""
    last_err = None
    for attempt in range(max_retries):
        conn = sqlite3.connect(db_path, timeout=30)
        try:
            conn.execute("PRAGMA busy_timeout=15000")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("BEGIN IMMEDIATE")
            result = fn(conn)
            conn.commit()
            return result
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower():
                last_err = e
                wait = 0.5 * (2**attempt)
                logger.warning(
                    "%s 数据库锁定，第 %d/%d 次重试 (等待 %.1fs): %s", op_name, attempt + 1, max_retries, wait, e
                )
                with contextlib.suppress(Exception):
                    conn.rollback()
                conn.close()
                time.sleep(wait)
            else:
                raise
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_db")
            with contextlib.suppress(Exception):
                conn.rollback()
            raise
        finally:
            with contextlib.suppress(Exception):
                conn.close()
    raise sqlite3.OperationalError(f"{op_name} 失败（{max_retries} 次重试后仍被锁定）: {last_err}")


def init_db(products_db_path: str, prices_db_path: str):
    """初始化产品表和价格表"""
    products_conn = sqlite3.connect(products_db_path, timeout=30)
    products_conn.execute("PRAGMA journal_mode=WAL")
    products_conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL UNIQUE,
            data_source TEXT NOT NULL,
            product_category TEXT,
            origin TEXT NOT NULL,
            feeding_mode TEXT,
            product_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    # 兼容已存在数据库：补充新字段 product_category, data_source
    cols = [row[1] for row in products_conn.execute("PRAGMA table_info(products)").fetchall()]
    if "product_category" not in cols:
        products_conn.execute("ALTER TABLE products ADD COLUMN product_category TEXT")
    if "data_source" not in cols:
        products_conn.execute("ALTER TABLE products ADD COLUMN data_source TEXT DEFAULT '牧集数据'")

    products_conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_mooket_products_product_category ON products(product_category)"
    )
    products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_origin ON products(origin)")
    products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_feeding_mode ON products(feeding_mode)")
    products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_updated_at ON products(updated_at)")
    products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_data_source ON products(data_source)")
    products_conn.commit()
    products_conn.close()

    prices_conn = sqlite3.connect(prices_db_path, timeout=30)
    prices_conn.execute("PRAGMA journal_mode=WAL")
    prices_conn.execute(
        """
        CREATE TABLE IF NOT EXISTS prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL,
            factory_code TEXT,
            date TEXT NOT NULL,
            supply_type TEXT,
            price_type TEXT,
            price REAL,
            change_value REAL,
            change_ratio REAL,
            compare_date TEXT,
            currency_type TEXT DEFAULT 'CNY',
            grade TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    prices_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_prices_sku_code ON prices(sku_code)")
    prices_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_prices_date ON prices(date)")
    prices_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_prices_supply_type ON prices(supply_type)")
    prices_conn.commit()
    prices_conn.close()


def dedup_products(db_path: str) -> int:
    """产品表去重：按 sku_code 分组，保留最早记录"""
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        cur = conn.cursor()
        cur.execute("""
            DELETE FROM products WHERE rowid NOT IN (
                SELECT MIN(rowid) FROM products
                GROUP BY sku_code, COALESCE(product_category,''),
                         origin, COALESCE(feeding_mode,''), product_name
            )
        """)
        removed = cur.rowcount
        conn.commit()
        return removed
    finally:
        conn.close()


def dedup_prices(db_path: str) -> int:
    """价格表去重：按 sku_code + factory_code + date + price_type + price 分组"""
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        cur = conn.cursor()
        cur.execute("""
            DELETE FROM prices WHERE rowid NOT IN (
                SELECT MIN(rowid) FROM prices
                GROUP BY sku_code, factory_code, date,
                         COALESCE(price_type,''), COALESCE(price,0)
            )
        """)
        removed = cur.rowcount
        conn.commit()
        return removed
    finally:
        conn.close()


def price_exists(conn: sqlite3.Connection, item: dict, price: float | None) -> bool:
    """基于 prices 表自身字段去重：sku_code + factory_code + date + price_type + price"""
    row = conn.execute(
        """
        SELECT 1 FROM prices
        WHERE COALESCE(sku_code, '') = ?
          AND COALESCE(factory_code, '') = ?
          AND COALESCE(date, '') = ?
          AND COALESCE(price_type, '') = ?
          AND COALESCE(price, 0) = COALESCE(?, 0)
        LIMIT 1
        """,
        (
            item.get("sku_code", ""),
            item.get("factory_code", ""),
            item.get("date", ""),
            item.get("price_type", ""),
            price,
        ),
    ).fetchone()
    return row is not None


def save_products(db_path: str, items: list[dict]) -> int:
    if not items:
        return 0

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _do_save(conn: sqlite3.Connection) -> int:
        cur = conn.cursor()
        inserted = 0
        for item in items:
            cur.execute(
                """
                INSERT INTO products (
                    sku_code, data_source, product_category, origin,
                    feeding_mode, product_name, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sku_code) DO NOTHING
                """,
                (
                    item.get("sku_code", ""),
                    item.get("data_source", "牧集数据"),
                    item.get("product_category", ""),
                    item.get("origin", ""),
                    item.get("feeding_mode", ""),
                    item.get("product_name", ""),
                    now,
                    now,
                ),
            )
            if cur.rowcount > 0:
                inserted += 1
        return inserted

    return retry_sqlite("save_products(products)", db_path, _do_save)


def save_prices(db_path: str, items: list[dict]) -> int:
    if not items:
        return 0

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _do_save(conn: sqlite3.Connection) -> int:
        cur = conn.cursor()
        inserted = 0
        for item in items:
            price = item.get("price")
            change_value = item.get("change_value")
            if price is not None:
                price = float(price) * 1000
            if change_value is not None:
                change_value = float(change_value) * 1000

            if price_exists(conn, item, price):
                continue

            cur.execute(
                """
                INSERT INTO prices (
                    sku_code, factory_code, date, supply_type, price_type,
                    price, change_value, change_ratio, compare_date,
                    currency_type, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.get("sku_code", ""),
                    item.get("factory_code", ""),
                    item.get("date", ""),
                    item.get("supply_type", "现货"),
                    item.get("price_type", ""),
                    price,
                    change_value,
                    item.get("change_ratio"),
                    item.get("compare_date", ""),
                    item.get("currency_type", "CNY"),
                    now,
                ),
            )
            if cur.rowcount > 0:
                inserted += 1
        return inserted

    return retry_sqlite("save_prices(prices)", db_path, _do_save)
