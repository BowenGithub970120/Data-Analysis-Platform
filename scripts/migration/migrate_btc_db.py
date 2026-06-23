"""把 backend/crawlers/beeftochina/beeftochina_prices.db 迁移到 database/data/beeftochina_prices.db"""

import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(BASE, "backend", "crawlers", "beeftochina", "beeftochina_prices.db")
dst = os.path.join(BASE, "database", "data", "beeftochina_prices.db")

print(f"源: {src}")
print(f"目标: {dst}")

os.makedirs(os.path.dirname(dst), exist_ok=True)

src_conn = sqlite3.connect(src)
dst_conn = sqlite3.connect(dst)
dst_conn.execute("PRAGMA journal_mode=WAL")
dst_conn.execute("""
    CREATE TABLE IF NOT EXISTS prices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        供货类型 TEXT NOT NULL,
        产地 TEXT NOT NULL,
        部位 TEXT NOT NULL,
        厂号 TEXT NOT NULL,
        价格 REAL,
        等级 TEXT,
        更新时间 TEXT,
        饲养方式 TEXT,
        货币类型 TEXT DEFAULT 'CNY',
        UNIQUE(供货类型, 产地, 部位, 厂号, 等级, 更新时间, 饲养方式)
    )
""")
dst_conn.execute("CREATE INDEX IF NOT EXISTS idx_utime  ON prices(更新时间)")
dst_conn.execute("CREATE INDEX IF NOT EXISTS idx_origin ON prices(产地)")

rows = src_conn.execute("SELECT 供货类型,产地,部位,厂号,价格,等级,更新时间,饲养方式,货币类型 FROM prices").fetchall()
print(f"源数据: {len(rows)} 条")

inserted = 0
for r in rows:
    try:
        c = dst_conn.execute(
            "INSERT OR IGNORE INTO prices(供货类型,产地,部位,厂号,价格,等级,更新时间,饲养方式,货币类型)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            r,
        )
        if c.rowcount > 0:
            inserted += 1
    except Exception as e:
        print(f"  跳过: {e}")

dst_conn.commit()

total = dst_conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
dates = dst_conn.execute("SELECT DISTINCT 更新时间 FROM prices ORDER BY 更新时间 DESC LIMIT 5").fetchall()

print(f"新增: {inserted} 条")
print(f"生产DB总计: {total} 条")
print(f"最新日期: {[r[0] for r in dates]}")

src_conn.close()
dst_conn.close()
print("迁移完成！")
