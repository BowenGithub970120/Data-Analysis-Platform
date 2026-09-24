"""logs.db 保留期清理（P2-6：日志膨胀治理）。

背景与真实诊断
--------------
``data/app/logs.db`` 曾按「日志膨胀，需要轮转」记在案。2026-09-24 实测后修正：

* 文件 **176.6MB**，但 ``PRAGMA freelist_count = 0`` —— **没有碎片空洞**，全是有效页
* 逐表用 ``dbstat`` 拆开后，体积集中在两张表：

  ======================  =========  =========  ==========
  表                      数据       索引       占比
  ======================  =========  =========  ==========
  ``api_access_logs``     104.8MB    26.9MB     **75%**
  ``system_logs``          23.1MB    19.2MB     **24%**
  ``system_monitor_logs``   2.4MB     —          1%
  ======================  =========  =========  ==========

* 数据只覆盖 **2026-08-21 → 2026-09-24（34 天）**，所以「保留 90 天」一条都删不掉 ——
  单靠保留期治不了这个库。真要瘦身得从「谁在往 api_access_logs 写 request_body /
  response_body 全文」和「system_logs 上的 3 个重复时间索引」入手。

因此本脚本的定位是**止损工具**，不是万能药：

* 按表配置**不同保留期**（访问日志短、审计日志长，见 ``RETENTION_DAYS``）
* 默认 **dry-run**，只报告会删多少行，一个字都不动
* 只有显式 ``--apply`` 才真删，且**真删前必定先整库备份**（含 -wal / -shm）
* ``--vacuum`` 可选回收磁盘
* 判定用 ``substr(created_at, 1, 10) < date('now', '-N days')``：只比日期部分，
  ``YYYY-MM-DD`` 与 ``YYYY-MM-DD HH:MM:SS`` / ISO 两种写法都能正确处理

为什么不放进启动流程
--------------------
自动删用户数据是产品行为决策，不是工程细节。工具摆在这儿，什么时候开、
保留多久由人决定（也可挂到定时任务）。默认关闭是刻意的。

用法::

    python backend/scripts/prune_logs.py                     # 看会删什么（各表用自己的保留期）
    python backend/scripts/prune_logs.py --days 30           # 统一覆盖成 30 天再看
    python backend/scripts/prune_logs.py --apply             # 确认后执行（先备份）
    python backend/scripts/prune_logs.py --apply --vacuum    # 顺带回收磁盘
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DB_PATH = REPO / "data" / "app" / "logs.db"
DEFAULT_BACKUP_DIR = Path.home() / "Desktop" / "db_backups_argentina"

# 表名 → 默认保留天数。分档依据：访问/监控是高频运行噪声，审计是合规证据。
RETENTION_DAYS: dict[str, int] = {
    "api_access_logs": 30,
    "system_monitor_logs": 90,
    "system_logs": 90,
    "operation_logs": 180,
    "error_logs": 180,
    "login_logs": 365,
}


def human(size: float) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{value:.1f}TB"


def db_size(path: Path) -> int:
    total = 0
    for suffix in ("", "-wal", "-shm"):
        p = Path(f"{path}{suffix}")
        if p.exists():
            total += p.stat().st_size
    return total


def survey(conn: sqlite3.Connection, table: str, days: int) -> tuple[int, int]:
    """返回 ``(总行数, 超期行数)``。"""
    total = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
    old = conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE substr(created_at, 1, 10) < date('now', ?)",  # noqa: S608
        (f"-{days} days",),
    ).fetchone()[0]
    return total, old


def main() -> int:
    ap = argparse.ArgumentParser(description="logs.db 保留期清理（默认 dry-run）")
    ap.add_argument(
        "--days",
        type=int,
        default=None,
        help="统一覆盖所有表的保留天数（默认各表用 RETENTION_DAYS 里的分档值）",
    )
    ap.add_argument("--apply", action="store_true", help="真正执行删除（默认只报告）")
    ap.add_argument("--vacuum", action="store_true", help="删除后 VACUUM 回收磁盘")
    ap.add_argument("--db", type=Path, default=DB_PATH, help="logs.db 路径")
    ap.add_argument(
        "--backup-dir",
        type=Path,
        default=DEFAULT_BACKUP_DIR,
        help="备份目录（--apply 时必写）",
    )
    args = ap.parse_args()

    if args.days is not None and args.days < 1:
        print("❌ --days 必须 ≥ 1（想清空请用 LogsRepository.clear_* 接口，别用它）")
        return 2

    db = args.db
    if not db.exists():
        print(f"❌ 未找到 {db}")
        return 1

    before = db_size(db)
    mode = "【APPLY 将真实删除】" if args.apply else "【DRY-RUN 不会改动任何数据】"
    print("═" * 68)
    print(f" logs.db 保留期清理  {mode}")
    print("═" * 68)
    print(f"  库文件   : {db}")
    print(f"  当前体积 : {human(before)}")
    print(f"  保留策略 : {'统一 ' + str(args.days) + ' 天' if args.days else '各表分档（见下）'}")
    print()

    conn = sqlite3.connect(db, timeout=30)
    try:
        plan: dict[str, tuple[int, int, int]] = {}
        print(f"  {'表名':22s} {'保留':>5s} {'总行数':>10s} {'超期':>10s}")
        print(f"  {'-' * 22} {'-' * 5} {'-' * 10} {'-' * 10}")
        for table, default_days in RETENTION_DAYS.items():
            days = args.days if args.days is not None else default_days
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            if not exists:
                print(f"  {table:22s} {days:>5d} {'⏭ 表不存在':>10s}")
                continue
            total, old = survey(conn, table, days)
            plan[table] = (total, old, days)
            pct = (old / total * 100) if total else 0
            print(f"  {table:22s} {days:>4d}d {total:>10,} {old:>10,}  ({pct:4.1f}%)")

        total_old = sum(o for _, o, _ in plan.values())
        print()
        if total_old == 0:
            print("✅ 无超期记录。")
            print("   注意：这不代表库没问题——本库体积主要来自单行体积与索引，")
            print("   而非行数。详见脚本头部说明。")
            return 0

        if not args.apply:
            print(f"📋 DRY-RUN：将删除 {total_old:,} 行。确认后加 --apply 执行。")
            print(f"   执行前会自动整库备份到 {args.backup_dir}")
            return 0

        # ── 真删：先备份（铁律：删除前必须有可回滚副本）──
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = args.backup_dir / f"logs_prune_{stamp}" / db.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db, backup)
        # -wal 里可能有未 checkpoint 的数据，一并复制以保证备份自洽
        for suffix in ("-wal", "-shm"):
            src = Path(f"{db}{suffix}")
            if src.exists():
                shutil.copy2(src, Path(f"{backup}{suffix}"))
        print(f"💾 备份完成：{backup}（{human(backup.stat().st_size)}）")

        deleted = 0
        for table, (_, old, days) in plan.items():
            if not old:
                continue
            conn.execute(
                f"DELETE FROM {table} WHERE substr(created_at, 1, 10) < date('now', ?)",  # noqa: S608
                (f"-{days} days",),
            )
            deleted += old
        conn.commit()
        print(f"🗑  已删除 {deleted:,} 行")

        if args.vacuum:
            conn.execute("VACUUM")
            print("🧹 VACUUM 完成")

        print()
        print(f"  体积：{human(before)} → {human(db_size(db))}")
        print(f'  回滚：cp "{backup}" "{db}"')
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
