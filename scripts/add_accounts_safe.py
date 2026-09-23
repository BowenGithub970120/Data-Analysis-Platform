"""检查现有账号并安全地添加新公众号"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

try:
    from dotenv import load_dotenv

    for _p in [
        _backend_dir / ".env.local",
        _backend_dir / ".env",
        _project_root / ".env.local",
        _project_root / ".env",
    ]:
        if _p.exists():
            load_dotenv(_p)
except ImportError:
    pass

from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_accounts

# 获取现有账号
existing = get_wechat_accounts()
existing_gh_ids = {a["gh_id"] for a in existing}
print(f"现有公众号: {len(existing)} 个")
print("\n现有列表:")
for a in existing:
    print(f"  [{a['id']}] {a['name']} ({a['gh_id']}) enabled={a['enabled']}")

# 要添加的新账号
new_accounts = [
    ("国际冷链", "gh_37ec4a8c28f8"),
    ("临鋆国际", "gh_c17aee80b06d"),
    ("鑫雪进出口", "xinxuetrading"),
    ("中仓国际", "gh_93f70f91ebe0"),
    ("天津宝润德", "tianjinbaorunde"),
    ("上海一骥", "gh_99ad6eacf9c4"),
]

print("\n\n=== 检查与插入 ===")
import sqlite3

db_path = _project_root / "data" / "crawler" / "beef_cattle_articles.db"
conn = sqlite3.connect(str(db_path))
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

new_ids = []
for name, gh_id in new_accounts:
    # 先检查是否存在
    row = cursor.execute("SELECT id, name, gh_id, enabled FROM wechat_accounts WHERE gh_id = ?", (gh_id,)).fetchone()
    if row:
        print(f"[已存在] {name} ({gh_id}) → ID={row['id']}, enabled={row['enabled']}")
        new_ids.append(row["id"])
        # 如果被禁用，重新启用
        if not row["enabled"]:
            cursor.execute("UPDATE wechat_accounts SET enabled=1 WHERE id=?", (row["id"],))
            print("  → 已重新启用")
    else:
        cursor.execute("INSERT INTO wechat_accounts(name, gh_id) VALUES(?, ?)", (name, gh_id))
        new_id = cursor.lastrowid
        print(f"[新添加] {name} ({gh_id}) → ID={new_id}")
        new_ids.append(new_id)

conn.commit()
conn.close()

print(f"\n\n=== 新公众号 ID: {new_ids} ===")
print("\n批量爬取命令:")
print(f"  python scripts/wechat_price_crawler.py --batch --accounts {','.join(str(i) for i in new_ids)}")
