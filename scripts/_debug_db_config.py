"""查看数据库中已有的公众号配置"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from beef_crawler.db_modules.wechat_db import get_wechat_config

config = get_wechat_config()
print("=== wechat_db config keys ===")
for k, v in config.items():
    if "cookie" in k.lower() or "token" in k.lower():
        print(f"  {k}: {str(v)[:60]}...")
    else:
        print(f"  {k}: {v}")

# 查看是否有其他配置
import sqlite3

db_path = _project_root / "database" / "data" / "beef_cattle.db"
print(f"\n数据库: {db_path}")
if db_path.exists():
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    # 列出表
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cur.fetchall()
    print(f"Tables: {[t[0] for t in tables]}")
    for table_name in [t[0] for t in tables]:
        if (
            "wechat" in table_name.lower()
            or "account" in table_name.lower()
            or "mp" in table_name.lower()
            or "config" in table_name.lower()
        ):
            try:
                cur.execute(f"SELECT * FROM {table_name}")
                rows = cur.fetchall()
                cols = [d[0] for d in cur.description]
                print(f"\n  [{table_name}] cols={cols}")
                for r in rows[:10]:
                    print(f"    {r}")
            except Exception as e:
                print(f"  [{table_name}] error: {e}")
    conn.close()
