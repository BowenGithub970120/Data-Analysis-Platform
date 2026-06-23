"""
微信小程序价格数据 - SQLite 数据库初始化脚本
创建 wechat_miniapp.db，包含 mini_programs / wechat_miniapp_prices / mini_program_crawl_logs 三张表
"""

import os
import sqlite3
from pathlib import Path

DB_DIR = Path(__file__).resolve().parent.parent / "database" / "data"
DB_PATH = DB_DIR / "wechat_miniapp.db"


def init_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    # 1. mini_programs — 小程序配置表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mini_programs (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            appid TEXT,
            description TEXT DEFAULT '',
            auth_config TEXT DEFAULT '{}',
            enabled INTEGER DEFAULT 1,
            crawl_interval INTEGER DEFAULT 60,
            max_articles INTEGER DEFAULT 500,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # 2. wechat_miniapp_prices — 价格数据表（raw_data JSONB 兜底）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS wechat_miniapp_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_miniapp TEXT,
            product_name TEXT,
            product_category TEXT,
            origin TEXT,
            part TEXT,
            price REAL,
            price_min REAL,
            price_max REAL,
            price_unit TEXT,
            price_type TEXT,
            quantity TEXT,
            quantity_unit TEXT,
            published_date TEXT,
            article_url TEXT,
            article_title TEXT,
            raw_data TEXT DEFAULT '{}',
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            UNIQUE(source_miniapp, product_name, price, published_date)
        )
    """)

    # 迁移：已存在的表补 price_min / price_max 列
    try:
        cursor.execute("ALTER TABLE wechat_miniapp_prices ADD COLUMN price_min REAL")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE wechat_miniapp_prices ADD COLUMN price_max REAL")
    except sqlite3.OperationalError:
        pass

    # 3. mini_program_crawl_logs — 爬取日志表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mini_program_crawl_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            miniapp_id TEXT,
            status TEXT DEFAULT 'running',
            log_line TEXT,
            level TEXT DEFAULT 'INFO',
            created_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # 索引
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_miniapp_prices_source
        ON wechat_miniapp_prices(source_miniapp, published_date)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_miniapp_prices_product
        ON wechat_miniapp_prices(product_name, product_category)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_miniapp_logs_miniapp
        ON mini_program_crawl_logs(miniapp_id, created_at)
    """)

    conn.commit()
    conn.close()
    print(f"[OK] 微信小程序数据库初始化完成: {DB_PATH}")


if __name__ == "__main__":
    init_db()
