"""从数据库中彻底删除13个独立公众号"""

import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
conn = sqlite3.connect(str(PROJECT_ROOT / "data" / "crawler" / "beef_cattle_articles.db"))
conn.row_factory = sqlite3.Row

target_ids = [752, 753, 754, 755, 756, 757, 758, 759, 760, 761, 762, 763, 764]

# 1. 先确认
print("=== 待删除的公众号 ===")
for tid in target_ids:
    row = conn.execute("SELECT id, name, gh_id FROM wechat_accounts WHERE id=?", (tid,)).fetchone()
    if row:
        print(f"  [ID={row['id']}] {row['name']} ({row['gh_id']})")
    else:
        print(f"  [ID={tid}] 不存在")

# 2. 检查是否有关联数据（crawl_progress, monitor_progress 等）
print("\n=== 检查关联数据 ===")
for table in ["crawl_progress", "crawl_logs", "monitor_progress", "monitor_schedule_config", "spider_crawl_state"]:
    for tid in target_ids:
        try:
            cnt = conn.execute(
                f"SELECT COUNT(*) FROM [{table}] WHERE CAST(account_id AS INTEGER)=?", (tid,)
            ).fetchone()[0]
            if cnt > 0:
                print(f"  {table}.account_id={tid}: {cnt} 条记录")
        except Exception:
            try:
                cnt = conn.execute(f"SELECT COUNT(*) FROM [{table}] WHERE id=?", (tid,)).fetchone()[0]
                if cnt > 0 and table in ["monitor_schedule_config", "spider_crawl_state"]:
                    print(f"  {table}.id={tid}: {cnt} 条记录")
            except Exception:
                pass

# 3. 执行删除
print("\n=== 执行删除 ===")
for tid in target_ids:
    conn.execute("DELETE FROM wechat_accounts WHERE id=?", (tid,))
    print(f"  已删除 ID={tid}")

conn.commit()

# 4. 验证
remaining = conn.execute("SELECT COUNT(*) FROM wechat_accounts").fetchone()[0]
print(f"\n删除后剩余公众号: {remaining} 个")
print("剩余列表:")
for r in conn.execute("SELECT id, name, gh_id FROM wechat_accounts ORDER BY id").fetchall():
    print(f"  [{r['id']}] {r['name']} ({r['gh_id']})")

conn.close()
print("\n清理完成")
