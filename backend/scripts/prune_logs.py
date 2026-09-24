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
* ``--vacuum`` 可选回收磁盘。**DELETE 本身不缩小文件** —— 删掉的页只是进 ``freelist``，
  必须 VACUUM 才归还文件系统；删除期间文件还会**先变大**（回滚日志瞬间态：实测
  176.6MB 的库删完立刻 stat 报 202.3MB，VACUUM 后才落到 148.2MB）。因此本脚本的体积
  一律按 ``page_count × page_size`` 报告，**不看 os.stat**。
* 超期 0 行但给了 ``--apply --vacuum`` 时**仍执行回收**（历史 DELETE 留下的空闲页），
  不会假成功早退 —— 2026-09-24 实测修。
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

定时任务
--------
已注册进项目统一的 APScheduler（`bootstrap/scheduler_init.py::init_logs_retention_scheduler`），
每周日 04:00 跑一次 `--apply --vacuum`。因为要**反复执行**，本脚本自带备份轮转：
只保留最近 `--keep-backups`（默认 3）份 `logs_prune_*` 备份 —— 否则 148MB × 每周
会把磁盘吃光（一年 ≈ 7.5GB）。``logs_shrink_*`` / ``manual_*`` 前缀不受影响。

执行记录
--------
2026-09-24 首跑（用户授权）：删 ``api_access_logs`` 49,020 行 + VACUUM，
**176.6MB → 148.2MB**，备份 2 份在桌面 ``db_backups_argentina/``。

结论：**删掉 19.6% 的行只换回 10.6% 的空间** —— 印证了「体积来自留存行的平均体积，
而不是行数」。保留期只能止损；真正的瘦身要靠根因治理（截断 body / 砍重复索引），
预计再省 50–80MB。本脚本的 3 处改进都来自这次首跑的实测踩坑（见上）。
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


def db_pages(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """返回 ``(page_size, page_count, freelist_count)``。

    用页计数而不是 ``os.stat`` 判断体积。两个理由：

    1. DELETE 期间会生成回滚日志，此时文件大小是**瞬间态** —— 实测 176.6MB 的库
       删完立刻 stat 会报 202.3MB，只看 stat 会得出「删数据把库变大了」的错误结论。
    2. 「空闲页有没有回收」只有 ``freelist_count`` 能回答，stat 完全看不出来。
    """
    ps = conn.execute("PRAGMA page_size").fetchone()[0]
    pc = conn.execute("PRAGMA page_count").fetchone()[0]
    fl = conn.execute("PRAGMA freelist_count").fetchone()[0]
    return ps, pc, fl


BACKUP_PREFIX = "logs_prune_"


def prune_backups(backup_dir: Path, keep: int) -> list[Path]:
    """只保留最近 ``keep`` 份本脚本产生的备份，返回被清理的目录列表。

    **为什么必须做这件事**：每次 ``--apply`` 都会整库备份一份，而这个库有
    148MB。挂上周级定时任务后，一年就是 52 × 148MB ≈ 7.5GB 的白占盘 ——
    定时任务必须有配套的保留策略，否则"自动治理"会变成"自动占盘"。

    安全边界（宁可不删）：
    * 只匹配 ``logs_prune_*`` 前缀 —— 不碰 ``logs_shrink_*``、``manual_*``
      以及用户自己放在同一目录下的任何备份
    * 只处理 ``backup_dir`` 的**直接子目录**
    * ``keep <= 0`` 时直接返回（调用方可用来关闭该行为）
    """
    if keep <= 0 or not backup_dir.is_dir():
        return []
    candidates = sorted(
        (d for d in backup_dir.iterdir() if d.is_dir() and d.name.startswith(BACKUP_PREFIX)),
        key=lambda d: d.name,
    )
    stale = candidates[:-keep] if len(candidates) > keep else []
    for d in stale:
        shutil.rmtree(d, ignore_errors=True)
    return stale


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
    ap.add_argument(
        "--keep-backups",
        type=int,
        default=3,
        help="只保留最近 N 份本脚本产生的备份（0=不清理，默认 3）",
    )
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

    mode = "【APPLY 将真实删除】" if args.apply else "【DRY-RUN 不会改动任何数据】"
    print("═" * 68)
    print(f" logs.db 保留期清理  {mode}")
    print("═" * 68)
    print(f"  库文件   : {db}")
    print(f"  保留策略 : {'统一 ' + str(args.days) + ' 天' if args.days else '各表分档（见下）'}")
    print()

    conn = sqlite3.connect(db, timeout=30)
    try:
        ps, before_pages, before_free = db_pages(conn)
        before = ps * before_pages
        print(f"  当前体积 : {human(before)}（{before_pages:,} 页 × {ps}B，其中空闲 {human(ps * before_free)}）")
        print()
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
        # 「只清理」和「只回收」都要能走到底：超期 0 行但 --vacuum 时，历史 DELETE
        # 留下的空闲页仍需要回收，否则 `--apply --vacuum` 会假成功（2026-09-24 实测）。
        only_vacuum = total_old == 0 and args.apply and args.vacuum and before_free > 0
        if total_old == 0 and not only_vacuum:
            print("✅ 无超期记录。")
            print("   注意：这不代表库没问题——本库体积主要来自单行体积与索引，")
            print("   而非行数。详见脚本头部说明。")
            if before_free:
                print(f"   ⓘ 另有 {human(ps * before_free)} 空闲页未回收（`--apply --vacuum` 可回收，不删任何数据）。")
            return 0

        if not args.apply:
            if total_old:
                print(f"📋 DRY-RUN：将删除 {total_old:,} 行。确认后加 --apply 执行。")
            else:
                print(
                    f"📋 DRY-RUN：无超期行；`--apply --vacuum` 可回收 "
                    f"{human(ps * before_free)} 空闲页（不删任何数据）。"
                )
            print(f"   执行前会自动整库备份到 {args.backup_dir}")
            return 0

        # ── 真删：先备份（铁律：删除前必须有可回滚副本）──
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = args.backup_dir / f"{BACKUP_PREFIX}{stamp}" / db.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db, backup)
        # -wal 里可能有未 checkpoint 的数据，一并复制以保证备份自洽
        for suffix in ("-wal", "-shm"):
            src = Path(f"{db}{suffix}")
            if src.exists():
                shutil.copy2(src, Path(f"{backup}{suffix}"))
        print(f"💾 备份完成：{backup}（{human(backup.stat().st_size)}）")
        stale = prune_backups(args.backup_dir, args.keep_backups)
        if stale:
            print(f"🧽 已清理 {len(stale)} 份过期备份（保留最近 {args.keep_backups} 份）")

        deleted = 0
        for table, (_, old, days) in plan.items():
            if not old:
                continue
            cur = conn.execute(
                f"DELETE FROM {table} WHERE substr(created_at, 1, 10) < date('now', ?)",  # noqa: S608
                (f"-{days} days",),
            )
            # rowcount 比 survey 的估算更诚实：survey 与 DELETE 之间可能有并发写入
            deleted += cur.rowcount if cur.rowcount > 0 else old
        conn.commit()
        print(f"🗑  已删除 {deleted:,} 行" if deleted else "🗑  无超期行，本次只做回收")

        if args.vacuum:
            conn.execute("VACUUM")
            ps, after_pages, after_free = db_pages(conn)
            print("🧹 VACUUM 完成")
        else:
            ps, after_pages, after_free = db_pages(conn)
            if after_free:
                print(
                    f"   ⓘ 空闲页 {human(ps * after_free)} 未回收，主文件不会缩小。"
                    "收尾二选一：重跑 `--apply --vacuum`，或单独对该库执行 VACUUM。"
                )

        print()
        print(f"  体积：{human(before)} → {human(ps * after_pages)}（空闲页 {human(ps * after_free)}）")
        print(f'  回滚：cp "{backup}" "{db}"')
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
