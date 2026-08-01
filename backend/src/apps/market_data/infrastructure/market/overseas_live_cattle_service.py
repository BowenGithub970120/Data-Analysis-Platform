import logging
import sqlite3
from typing import Any

from backend.utils.db_path import get_db_path

logger = logging.getLogger(__name__)

OVERSEAS_DB_PATH = get_db_path("overseas_live_cattle.db")


def get_connection():
    return sqlite3.connect(OVERSEAS_DB_PATH)


def insert_or_update_cepea_prices(records: list[dict[str, Any]]) -> int:
    """
    批量插入或更新 CEPEA 巴西活牛价格数据
    records: [{'date': 'YYYY-MM-DD', 'price_brl': float, 'price_usd': float}]

    使用 INSERT ... ON CONFLICT(date) DO UPDATE 替代 INSERT OR REPLACE，
    避免 REPLACE（= DELETE + INSERT）的副作用：
    - 不会重置 created_at 列
    - 不会分配新主键 ID
    - 不会触发 DELETE 触发器
    """
    if not records:
        return 0

    conn = get_connection()
    try:
        cursor = conn.cursor()

        # 使用 ON CONFLICT 做真正的 UPSERT，保留已有行的 rowid 和其他列
        sql = """
            INSERT INTO cepea_brazil_prices (date, price_brl, price_usd)
            VALUES (?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                price_brl = excluded.price_brl,
                price_usd = excluded.price_usd
        """

        values = [(r["date"], r.get("price_brl"), r.get("price_usd")) for r in records]

        cursor.executemany(sql, values)
        conn.commit()
        rowcount = cursor.rowcount
        return rowcount
    except Exception as e:
        logger.exception("Failed to insert CEPEA prices")
        raise e
    finally:
        conn.close()


def query_cepea_prices(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """
    查询 CEPEA 巴西活牛价格数据
    """
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        sql = "SELECT date, price_brl, price_usd FROM cepea_brazil_prices WHERE 1=1"
        params = []

        if start_date:
            sql += " AND date >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND date <= ?"
            params.append(end_date)

        sql += " ORDER BY date ASC"

        cursor.execute(sql, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]
    except Exception:
        logger.exception("Failed to query CEPEA prices")
        return []
    finally:
        conn.close()


def insert_or_update_cme_prices(records: list[dict[str, Any]]) -> int:
    """
    批量插入或更新 CME 活牛期货价格数据
    records: [{'date': 'YYYY-MM-DD', 'price': float, 'volume': int}]

    使用 INSERT ... ON CONFLICT(date) DO UPDATE 替代 INSERT OR REPLACE，
    避免 REPLACE（= DELETE + INSERT）的副作用：
    - 不会重置 created_at 列
    - 不会分配新主键 ID
    - 不会触发 DELETE 触发器
    """
    if not records:
        return 0

    conn = get_connection()
    try:
        cursor = conn.cursor()

        sql = """
            INSERT INTO cme_live_cattle_prices (date, price, volume)
            VALUES (?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                price = excluded.price,
                volume = excluded.volume
        """

        values = [(r["date"], r.get("price"), r.get("volume")) for r in records]

        cursor.executemany(sql, values)
        conn.commit()
        rowcount = cursor.rowcount
        return rowcount
    except Exception as e:
        logger.exception("Failed to insert CME prices")
        raise e
    finally:
        conn.close()


def query_cme_prices(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """
    查询 CME 活牛期货价格数据
    """
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        sql = "SELECT date, price, volume FROM cme_live_cattle_prices WHERE 1=1"
        params = []

        if start_date:
            sql += " AND date >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND date <= ?"
            params.append(end_date)

        sql += " ORDER BY date ASC"

        cursor.execute(sql, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]
    except Exception:
        logger.exception("Failed to query CME prices")
        return []
    finally:
        conn.close()
