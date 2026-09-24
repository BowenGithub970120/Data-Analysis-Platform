"""logs.db 体积治理：截断超长请求/响应体 + 清理冗余索引（存量）。

与 ``prune_logs.py`` 的分工
--------------------------
============  ==========================  ==============================
脚本           管的维度                     运行方式
============  ==========================  ==============================
``prune_logs``  时间（保留期）                可挂定时，持续跑
``shrink_logs`` **体积（单行体积 + 索引）**   一次性治理，幂等，可重跑
============  ==========================  ==============================

保留期治不了这个库（2026-09-24 实测：删 19.6% 的行只换回 10.6% 空间），因为
体积来自**留存行的平均体积**和**索引**，不是行数。本脚本处理的就是这两块。

它做两件事
----------
1. **截断超限的 ``request_body`` / ``response_body``**
   实测最刺眼的一条：200,781 行访问日志里只有 **7 行**的 ``request_body`` 超过
   64KB，却占了 **22.1MB**（接近全库 15%），全部来自 ``/api/v1/market-insight/user-state``
   的整包状态同步。上限与 ``logs.py::MAX_LOGGED_BODY_CHARS`` 保持一致（单一真相点，
   由 ``test_logs_body_limit_contract.py`` 锁死）。截断标记里带原始长度，便于回捞。
2. **DROP 冗余索引**
   库里存在「同一列上两个索引」的历史遗留（例如 ``idx_system_logs_created`` 与
   ``idx_system_logs_created_at`` 都是 ``created_at``），代码侧已不再创建前者。
   **DROP 有覆盖保护**：只有确认存在同列的另一个等价索引时才删，避免把唯一索引删掉。

安全约定（与 ``prune_logs.py`` 一致）
------------------------------------
* 默认 **dry-run**，一个字不改
* ``--apply`` 才动手，且**动手前必定整库备份**（含 ``-wal`` / ``-shm``）
* 内存型表全部走 SQL 原地 UPDATE，不重建表（不碰 TEXT 主键这类大改）
* ``--vacuum`` 可选回收磁盘；不做也会明确报告空闲页
* 体积一律按 ``page_count × page_size`` 报告，**不看 os.stat**（DELETE/UPDATE 期间
  有回滚日志，stat 是瞬间态，会得出误导结论）

用法::

    python backend/scripts/shrink_logs.py                  # 看会截断多少行、删哪些索引
    python backend/scripts/shrink_logs.py --limit 4096     # 换个截断上限再看
    python backend/scripts/shrink_logs.py --apply          # 确认后执行（先备份）
    python backend/scripts/shrink_logs.py --apply --vacuum # 顺带回收磁盘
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

# 与 logs.py::MAX_LOGGED_BODY_CHARS 必须一致 —— 由契约测试锁死，别单独改这里。
# 刻意不 import 运行时代码：运维脚本保持**纯标准库、可独立运行**（同 prune_logs.py）。
DEFAULT_BODY_LIMIT = 2048

# 与 logs.py::TRUNCATION_MARKER_PREFIX 必须一致（同一个字符串两处实现，
# 靠 test_logs_shrink_contract.py 锁死；不一致会让"按标记筛选被截断行"失效）。
TRUNCATION_MARKER_PREFIX = "…[truncated, original="

# (表名, 列名)：需要按体积上限治理的正文列
BODY_COLUMNS: tuple[tuple[str, str], ...] = (
    ("api_access_logs", "request_body"),
    ("api_access_logs", "response_body"),
)

# 冗余索引 → (被删索引名, 必须存在的等价索引名, 依据)
# 「必须存在的等价索引」是 DROP 的**前置条件**：等价索引不在就跳过，宁可不删。
REDUNDANT_INDEXES: tuple[tuple[str, str, str], ...] = (
    (
        "idx_system_logs_created",
        "idx_system_logs_created_at",
        "同为 system_logs(created_at)；代码侧 logs_repository.py 只创建 _created_at",
    ),
    (
        "idx_operation_logs_created",
        "idx_operation_logs_created_at",
        "同为 operation_logs(created_at)",
    ),
    (
        "idx_operation_logs_user",
        "idx_operation_logs_user_email",
        "同为 operation_logs(user_email)",
    ),
)

TRUNCATE_SQL = """
    UPDATE {table}
       SET {column} = substr({column}, 1, ?) || ? || length({column}) || ' chars]'
     WHERE length({column}) > ?
       AND instr({column}, ?) = 0
"""


def truncate_params(limit: int) -> tuple[int, str, int, str]:
    """``TRUNCATE_SQL`` 的参数（顺序与占位符一一对应）。

    ``instr({column}, ?) = 0`` 是**幂等保护**：截断后的行长度仍大于上限
    （2,048 字符 + 标记约 36 字符），若不排除已带标记的行，重复执行会叠出
    ``…[truncated…[truncated…`` 的嵌套标记。2026-09-24 实测发现，已修。
    """
    return (limit, TRUNCATION_MARKER_PREFIX, limit, TRUNCATION_MARKER_PREFIX)


def human(size: float) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{value:.1f}TB"


def db_pages(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """返回 ``(page_size, page_count, freelist_count)``。理由同 prune_logs.py。"""
    ps = conn.execute("PRAGMA page_size").fetchone()[0]
    pc = conn.execute("PRAGMA page_count").fetchone()[0]
    fl = conn.execute("PRAGMA freelist_count").fetchone()[0]
    return ps, pc, fl


def survey_bodies(conn: sqlite3.Connection, limit: int) -> list[tuple[str, str, int, int, int]]:
    """每条正文列返回 ``(表, 列, 超限行数, 可回收字节, 最大长度)``。

    统计口径与 ``TRUNCATE_SQL`` **完全一致**（同样排除已带标记的行）。否则会报出
    「可截断 39 行」而实际一行都不动 —— 这类「报告与行为不一致」比不做更糟。
    """
    out = []
    for table, column in BODY_COLUMNS:
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if not exists:
            continue
        cols = [c[1] for c in conn.execute(f"PRAGMA table_info({table})")]  # noqa: S608
        if column not in cols:
            continue
        rows, reclaim, longest = conn.execute(
            f"SELECT COUNT(*), "  # noqa: S608
            f"       COALESCE(SUM(length({column}) - ?), 0), "
            f"       COALESCE(MAX(length({column})), 0) "
            f"  FROM {table} "
            f" WHERE length({column}) > ? "
            f"   AND instr({column}, ?) = 0",
            (limit, limit, TRUNCATION_MARKER_PREFIX),
        ).fetchone()
        out.append((table, column, rows, reclaim, longest))
    return out


def survey_indexes(conn: sqlite3.Connection) -> list[tuple[str, str, str]]:
    """返回可 DROP 的 ``(索引名, 等价索引名, 依据)``；等价索引不存在的自动跳过。"""
    present = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'")
    }
    return [(name, keeper, why) for name, keeper, why in REDUNDANT_INDEXES if name in present and keeper in present]


def main() -> int:
    ap = argparse.ArgumentParser(description="logs.db 体积治理（默认 dry-run）")
    ap.add_argument("--db", type=Path, default=DB_PATH, help="logs.db 路径")
    ap.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_BODY_LIMIT,
        help=f"正文列字符上限（默认 {DEFAULT_BODY_LIMIT}，与 logs.py 一致）",
    )
    ap.add_argument("--apply", action="store_true", help="真正执行（默认只报告）")
    ap.add_argument("--vacuum", action="store_true", help="处理完 VACUUM 回收磁盘")
    ap.add_argument("--backup-dir", type=Path, default=DEFAULT_BACKUP_DIR, help="备份目录")
    args = ap.parse_args()

    if args.limit < 64:
        print("❌ --limit 太小（<64），截断后无法定位问题报文")
        return 2
    db = args.db
    if not db.exists():
        print(f"❌ 未找到 {db}")
        return 1

    mode = "【APPLY 将真实修改】" if args.apply else "【DRY-RUN 不会改动任何数据】"
    print("═" * 72)
    print(f" logs.db 体积治理  {mode}")
    print("═" * 72)
    print(f"  库文件   : {db}")
    print(f"  正文上限 : {args.limit} 字符（logs.py::MAX_LOGGED_BODY_CHARS）")

    conn = sqlite3.connect(db, timeout=30)
    try:
        ps, before_pages, before_free = db_pages(conn)
        before = ps * before_pages
        print(f"  当前体积 : {human(before)}（{before_pages:,} 页 × {ps}B，空闲 {human(ps * before_free)}）")
        print()

        bodies = survey_bodies(conn, args.limit)
        indexes = survey_indexes(conn)

        print("── ① 超限正文 ─────────────────────────────────────────────")
        total_rows = total_reclaim = 0
        if not bodies:
            print("   ⏭ 目标表/列不存在")
        for table, column, rows, reclaim, longest in bodies:
            total_rows += rows
            total_reclaim += reclaim
            mark = "⚠️" if rows else "✅"
            print(
                f"   {mark} {table}.{column:14s} 超限 {rows:>6,} 行"
                f"  可回收 {human(reclaim):>9}  最长 {longest:>12,} 字符"
            )

        print("\n── ② 冗余索引 ─────────────────────────────────────────────")
        if not indexes:
            print("   ✅ 无可安全删除的冗余索引")
        for name, keeper, why in indexes:
            size = conn.execute("SELECT COALESCE(SUM(pgsize),0) FROM dbstat WHERE name=?", (name,)).fetchone()[0]
            print(f"   🗑  {name:32s} ≈{human(size):>8}  (保留 {keeper})")
            print(f"       依据：{why}")

        found = [(n, k, w) for n, k, w in REDUNDANT_INDEXES if n not in {i[0] for i in indexes}]
        if found:
            print("   ⏭ 以下冗余索引因「等价索引不存在」被跳过（避免删掉唯一索引）：")
            for name, keeper, _ in found:
                print(f"      {name}（等待 {keeper}）")

        print()
        if not total_rows and not indexes:
            print("✅ 无可治理项（幂等：说明此前已处理过）。")
            print("   若要继续瘦身，只剩「TEXT 主键改 INTEGER」这类需重建表的大改（见 ADR-035）。")
            if before_free:
                print(f"   ⓘ 另有 {human(ps * before_free)} 空闲页未回收（`--apply --vacuum` 可回收）。")
            return 0

        if not args.apply:
            print(
                f"📋 DRY-RUN：截断 {total_rows:,} 行（可回收 ≈{human(total_reclaim)}），删除 {len(indexes)} 个冗余索引。"
            )
            print(f"   确认后加 --apply；执行前会整库备份到 {args.backup_dir}")
            return 0

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = args.backup_dir / f"logs_shrink_{stamp}" / db.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db, backup)
        for suffix in ("-wal", "-shm"):
            src = Path(f"{db}{suffix}")
            if src.exists():
                shutil.copy2(src, Path(f"{backup}{suffix}"))
        print(f"💾 备份完成：{backup}（{human(backup.stat().st_size)}）")

        truncated = 0
        for table, column, rows, _, _ in bodies:
            if not rows:
                continue
            cur = conn.execute(TRUNCATE_SQL.format(table=table, column=column), truncate_params(args.limit))
            truncated += cur.rowcount if cur.rowcount > 0 else rows
        if truncated:
            print(f"✂️  已截断 {truncated:,} 行正文")

        dropped = 0
        for name, _keeper, _why in indexes:
            conn.execute(f"DROP INDEX IF EXISTS {name}")  # noqa: S608
            dropped += 1
        if dropped:
            print(f"🗑  已删除 {dropped} 个冗余索引")
        conn.commit()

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
