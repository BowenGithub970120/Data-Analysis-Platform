"""
初始化利润分析数据库
运行方式：python database/init_profit_db.py
支持幂等执行（重复运行安全，会自动迁移旧数据库）
"""

import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.core.config import settings

# 数据库文件路径（统一从中央配置获取，写入 data/app/profit_analysis.db）
DB_PATH = str(settings.DB_DIR_APP / "profit_analysis.db")


def _column_exists(cursor, table: str, column: str) -> bool:
    """检查表中是否存在指定列"""
    cursor.execute(f"PRAGMA table_info({table})")
    columns = [row[1] for row in cursor.fetchall()]
    return column in columns


def init_database():
    """初始化数据库表（幂等，支持迁移）"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    cursor = conn.cursor()

    # ==================== 创建业务记录表 ====================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS profit_business (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     TEXT    NOT NULL,
            user_email  TEXT    NOT NULL,
            user_name   TEXT    NOT NULL DEFAULT '',
            business_data TEXT  NOT NULL,
            create_time TEXT    NOT NULL,
            update_time TEXT    NOT NULL
        )
    """)

    # 迁移：为旧数据库补充 user_name 列（幂等）
    if not _column_exists(cursor, "profit_business", "user_name"):
        cursor.execute("ALTER TABLE profit_business ADD COLUMN user_name TEXT NOT NULL DEFAULT ''")
        print("[OK] Migration: profit_business added user_name column")

    # ==================== 创建草稿表 ====================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS profit_drafts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      TEXT    NOT NULL,
            user_email   TEXT    NOT NULL,
            draft_data   TEXT    NOT NULL,
            current_step INTEGER NOT NULL DEFAULT 0,
            create_time  TEXT    NOT NULL,
            update_time  TEXT    NOT NULL,
            UNIQUE(user_id)
        )
    """)

    # ==================== 创建索引 ====================
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_business_user  ON profit_business(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_business_email ON profit_business(user_email)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_business_time  ON profit_business(create_time DESC)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_drafts_user    ON profit_drafts(user_id)")

    conn.commit()
    conn.close()
    print(f"[OK] Database initialized: {DB_PATH}")


if __name__ == "__main__":
    init_database()
