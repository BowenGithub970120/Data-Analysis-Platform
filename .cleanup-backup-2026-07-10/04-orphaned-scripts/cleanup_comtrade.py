"""清理 comtrade 重复表 —— 将 `trade` 表数据合并到 `comtrade_trade` 后删除 `trade` 表。

背景:
    cattle_comtrade.db 有两个结构相同的表:
    - comtrade_trade (7,525 rows) — 主表，由 adapter 写入
    - trade (46 rows) — 旧表，由早期版本 adapter 写入

    两个表 schema 完全一致:
    reporter_code, reporter_name, year, hs_code, hs_name, flow, qty_kg, value_usd, row_hash

    修复后 adapter 统一使用 `comtrade_trade` 表名。

用法:
    python data/cattle_global/cleanup_comtrade.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "cattle_comtrade.db"


def cleanup_comtrade() -> None:
    """合并 trade 表到 comtrade_trade，然后删除 trade 表。"""
    if not DB_PATH.exists():
        logger.error("DB not found: %s", DB_PATH)
        return

    # 备份
    backup_path = DB_PATH.with_suffix(".db.bak_comtrade")
    import shutil
    shutil.copy2(str(DB_PATH), str(backup_path))
    logger.info("Backup created: %s", backup_path.name)

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    cur = conn.cursor()

    # 确认两个表都存在
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('trade', 'comtrade_trade')")
    tables = [r[0] for r in cur.fetchall()]

    if "trade" not in tables:
        logger.info("trade table does not exist, nothing to clean up.")
        conn.close()
        return

    if "comtrade_trade" not in tables:
        logger.info("comtrade_trade table does not exist, renaming trade → comtrade_trade")
        conn.execute("ALTER TABLE trade RENAME TO comtrade_trade")
        conn.commit()
        logger.info("Done: trade renamed to comtrade_trade")
        conn.close()
        return

    # 获取行数
    cur.execute("SELECT COUNT(*) FROM trade")
    trade_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM comtrade_trade")
    comtrade_count = cur.fetchone()[0]
    logger.info("Before: trade=%d rows, comtrade_trade=%d rows", trade_count, comtrade_count)

    # 将 trade 表中不在 comtrade_trade 中的行插入 comtrade_trade
    # 使用 row_hash 作为去重键
    conn.execute("""
        INSERT OR IGNORE INTO comtrade_trade
            (reporter_code, reporter_name, year, hs_code, hs_name, flow, qty_kg, value_usd, row_hash)
        SELECT reporter_code, reporter_name, year, hs_code, hs_name, flow, qty_kg, value_usd, row_hash
        FROM trade
    """)

    cur.execute("SELECT COUNT(*) FROM comtrade_trade")
    merged_count = cur.fetchone()[0]
    new_rows = merged_count - comtrade_count
    logger.info("Merged %d new rows from trade into comtrade_trade", new_rows)

    # 删除 trade 表
    conn.execute("DROP TABLE IF EXISTS trade")
    conn.commit()

    # 确认
    cur.execute("SELECT COUNT(*) FROM comtrade_trade")
    final_count = cur.fetchone()[0]
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='trade'")
    trade_exists = cur.fetchone() is not None

    logger.info("After: comtrade_trade=%d rows, trade table exists=%s", final_count, trade_exists)
    logger.info("Cleanup complete. trade table dropped.")

    conn.close()


if __name__ == "__main__":
    cleanup_comtrade()
