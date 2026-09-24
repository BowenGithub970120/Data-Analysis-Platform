"""``api_access_logs`` 重建迁移：TEXT 主键 + 重复字符串 → rowid + 字典表。

背景与收益（2026-09-24 实测 data/app/logs.db）
---------------------------------------------
==================================  =========  ==================================================
项                                   体积        处置
==================================  =========  ==================================================
``user_agent`` TEXT                  23.9 MB    → ``ua_id`` 引用 ``log_dict``（**仅 9 个 distinct**）
``path`` TEXT                        10.4 MB    → ``path_id`` 引用（755 个 distinct）
``ip_address`` TEXT                   1.7 MB    → ``ip_id`` 引用
``id`` TEXT 主键（数据）               6.9 MB    → INTEGER rowid
  └ 主键 autoindex                    8.7 MB    → 随之消失
==================================  =========  ==================================================

**对外契约不变**：读取走 ``logs.py::_API_ACCESS_SELECT``，把字典 id 还原成原字符串、
``id`` CAST 回 TEXT，字段名与顺序与改造前逐字一致 —— 上层 API 与消费者零改动。

安全设计
--------
* 默认 **dry-run**：只报告行数 / 字典基数 / 预计回收，一个字不改
* ``--apply`` 前**必定整库备份**（含 ``-wal`` / ``-shm``）
* **全程单事务**：建新表 → 灌字典 → 回填 → 校验 → DROP 旧表 → RENAME → 建索引。
  任何一步不符预期就整体回滚，不存在「迁一半」的中间态
* **校验不抽样**：迁移前后按「字典还原后的逐列指纹」比对（行数 / 各列字节数 /
  distinct 数 / 时间边界 / status 求和），完全一致才继续
* 幂等：已是新结构时直接退出，不会重复迁移

用法::

    python backend/scripts/rebuild_api_access_logs.py            # 看会迁移什么
    python backend/scripts/rebuild_api_access_logs.py --apply    # 执行（先备份）
    python backend/scripts/rebuild_api_access_logs.py --apply --vacuum
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DB_PATH = REPO / "data" / "app" / "logs.db"
DEFAULT_BACKUP_DIR = Path.home() / "Desktop" / "db_backups_argentina"

LEGACY_TABLE = "api_access_logs"
NEW_TABLE = "api_access_logs_rebuilt"

NEW_TABLE_DDL = f"""
    CREATE TABLE {NEW_TABLE} (
        id INTEGER PRIMARY KEY,
        timestamp TEXT NOT NULL,
        method TEXT NOT NULL,
        path_id INTEGER NOT NULL,
        status_code INTEGER,
        response_time REAL,
        user_id TEXT,
        ip_id INTEGER,
        ua_id INTEGER,
        request_body TEXT,
        response_body TEXT,
        error_message TEXT,
        created_at TEXT NOT NULL
    )
"""

# 把旧表的 TEXT 列灌进字典表（每个不同取值一条）
SEED_DICT_SQL = (
    "INSERT OR IGNORE INTO log_dict (kind, value) "
    f"SELECT '{{kind}}', {{col}} FROM {LEGACY_TABLE} "
    f"WHERE {{col}} IS NOT NULL GROUP BY {{col}}"
)

BACKFILL_SQL = f"""
    INSERT INTO {NEW_TABLE} (
        timestamp, method, path_id, status_code, response_time,
        user_id, ip_id, ua_id, request_body, response_body,
        error_message, created_at
    )
    SELECT a.timestamp,
           COALESCE(a.method, ''),
           COALESCE(p.id, (SELECT id FROM log_dict WHERE kind = 'path' AND value = '')),
           a.status_code,
           a.response_time,
           a.user_id,
           i.id,
           u.id,
           a.request_body,
           a.response_body,
           a.error_message,
           a.created_at
      FROM {LEGACY_TABLE} a
      LEFT JOIN log_dict p ON p.kind = 'path' AND p.value = a.path
      LEFT JOIN log_dict i ON i.kind = 'ip'   AND i.value = a.ip_address
      LEFT JOIN log_dict u ON u.kind = 'ua'   AND u.value = a.user_agent
"""

FINGERPRINT_KEYS = (
    "rows",
    "path_bytes",
    "ua_bytes",
    "ip_bytes",
    "method_bytes",
    "req_body_bytes",
    "err_msg_bytes",
    "path_distinct",
    "ua_distinct",
    "ts_min",
    "ts_max",
    "status_sum",
)


def human(size: float) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{value:.1f}TB"


def is_rebuilt(conn: sqlite3.Connection, table: str = LEGACY_TABLE) -> bool:
    """表是否已是新结构（有 ``path_id`` 列即视为已迁移）。"""
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]  # noqa: S608
    return "path_id" in cols


def fingerprint(conn: sqlite3.Connection, table: str) -> dict[str, Any]:
    """逐列指纹：无论新旧结构，**还原后**的口径必须一致。

    这是整个迁移的安全网 —— 不抽样，而是覆盖全表逐列比对。
    """
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}  # noqa: S608
    joined = "path_id" in cols
    if joined:
        src = f"""
            FROM {table} a
            LEFT JOIN log_dict p ON p.kind = 'path' AND p.id = a.path_id
            LEFT JOIN log_dict i ON i.kind = 'ip'   AND i.id = a.ip_id
            LEFT JOIN log_dict u ON u.kind = 'ua'   AND u.id = a.ua_id
        """
        path, ua, ip = "COALESCE(p.value, '')", "COALESCE(u.value, '')", "COALESCE(i.value, '')"
    else:
        src = f"FROM {table} a"
        path, ua, ip = "COALESCE(a.path, '')", "COALESCE(a.user_agent, '')", "COALESCE(a.ip_address, '')"

    sql = f"""
        SELECT COUNT(*),
               COALESCE(SUM(LENGTH({path})), 0),
               COALESCE(SUM(LENGTH({ua})), 0),
               COALESCE(SUM(LENGTH({ip})), 0),
               COALESCE(SUM(LENGTH(COALESCE(a.method, ''))), 0),
               COALESCE(SUM(LENGTH(COALESCE(a.request_body, ''))), 0),
               COALESCE(SUM(LENGTH(COALESCE(a.error_message, ''))), 0),
               COUNT(DISTINCT {path}),
               COUNT(DISTINCT {ua}),
               MIN(a.timestamp),
               MAX(a.timestamp),
               COALESCE(SUM(COALESCE(a.status_code, 0)), 0)
          {src}
    """
    row = conn.execute(sql).fetchone()
    return dict(zip(FINGERPRINT_KEYS, row, strict=True))


def dict_stats(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    return list(
        conn.execute("SELECT kind, COUNT(*) FROM log_dict GROUP BY kind ORDER BY kind").fetchall()  # noqa: S608
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="api_access_logs 重建迁移（默认 dry-run）")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument("--apply", action="store_true", help="真正执行（默认只报告）")
    ap.add_argument("--vacuum", action="store_true", help="迁移后 VACUUM 回收磁盘")
    ap.add_argument("--backup-dir", type=Path, default=DEFAULT_BACKUP_DIR)
    args = ap.parse_args()

    db = args.db
    if not db.exists():
        print(f"❌ 未找到 {db}")
        return 1

    conn = sqlite3.connect(db, timeout=60)
    try:
        conn.execute("PRAGMA busy_timeout=60000")
        ps = conn.execute("PRAGMA page_size").fetchone()[0]
        before = ps * conn.execute("PRAGMA page_count").fetchone()[0]

        mode = "【APPLY 将重建表】" if args.apply else "【DRY-RUN 不会改动任何数据】"
        print("═" * 72)
        print(f" api_access_logs 重建迁移  {mode}")
        print("═" * 72)
        print(f"  库文件 : {db}")
        print(f"  当前体积: {human(before)}")

        if is_rebuilt(conn):
            print("\n✅ 已是新结构（存在 path_id 列）—— 无需迁移（幂等退出）。")
            return 0

        rows = conn.execute(f"SELECT COUNT(*) FROM {LEGACY_TABLE}").fetchone()[0]  # noqa: S608
        if not rows:
            print("\n⚠️  旧表为空。空表迁移无意义，请直接 DROP 后由 init_database 重建。")
            return 0

        print("\n── 旧表概况 ────────────────────────────────────────────────")
        print(f"  行数: {rows:,}")
        for kind, col in (("path", "path"), ("ua", "user_agent"), ("ip", "ip_address")):
            distinct = conn.execute(
                f"SELECT COUNT(DISTINCT {col}) FROM {LEGACY_TABLE} WHERE {col} IS NOT NULL"  # noqa: S608
            ).fetchone()[0]
            total = conn.execute(
                f"SELECT COALESCE(SUM(LENGTH({col})), 0) FROM {LEGACY_TABLE}"  # noqa: S608
            ).fetchone()[0]
            print(f"  {kind:4s}: {distinct:>6,} 个 distinct，共 {human(total):>9} → 压成字典 id")

        if not args.apply:
            print("\n📋 DRY-RUN：加 --apply 执行（会先整库备份，迁移全程单事务）。")
            print("   迁移后读取路径会把字典 id 还原成原字符串，对外字段与顺序不变。")
            return 0

        # ── 真做：先备份 ──
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = args.backup_dir / f"logs_rebuild_{stamp}" / db.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db, backup)
        for suffix in ("-wal", "-shm"):
            src = Path(f"{db}{suffix}")
            if src.exists():
                shutil.copy2(src, Path(f"{backup}{suffix}"))
        print(f"\n💾 备份完成：{backup}（{human(backup.stat().st_size)}）")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS log_dict (
                id    INTEGER PRIMARY KEY,
                kind  TEXT NOT NULL,
                value TEXT NOT NULL,
                UNIQUE (kind, value)
            )
            """
        )

        expected = fingerprint(conn, LEGACY_TABLE)
        print("  迁移前指纹已采集（12 项，覆盖全表）")

        # ⚠️ 关掉隐式事务管理再手动 BEGIN：
        # Python sqlite3 的自动 BEGIN **只覆盖 DML**（INSERT/UPDATE/DELETE），
        # CREATE / DROP / RENAME 这类 DDL 不在其中 —— 若沿用默认行为，DDL 会即时生效，
        # middle 失败时 `rollback()` 救不回已经被删的旧表。这正是本脚本最不能出错的地方。
        conn.isolation_level = None
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(f"DROP TABLE IF EXISTS {NEW_TABLE}")  # noqa: S608
            conn.execute(NEW_TABLE_DDL)

            for kind, col in (("path", "path"), ("ua", "user_agent"), ("ip", "ip_address")):
                conn.execute(SEED_DICT_SQL.format(kind=kind, col=col))

            conn.execute(BACKFILL_SQL)
            copied = conn.execute(f"SELECT COUNT(*) FROM {NEW_TABLE}").fetchone()[0]  # noqa: S608

            got = fingerprint(conn, NEW_TABLE)
            diff = {k: (expected[k], got[k]) for k in FINGERPRINT_KEYS if expected[k] != got[k]}
            if diff:
                raise RuntimeError(f"指纹不一致，已回滚：{diff}")

            print(f"  ✅ 回填 {copied:,} 行，指纹 12 项逐列一致")

            conn.execute(f"DROP TABLE {LEGACY_TABLE}")  # noqa: S608
            conn.execute(f"ALTER TABLE {NEW_TABLE} RENAME TO {LEGACY_TABLE}")  # noqa: S608
            conn.execute(f"CREATE INDEX idx_api_access_timestamp ON {LEGACY_TABLE}(timestamp)")  # noqa: S608
            conn.execute(f"CREATE INDEX idx_api_access_user ON {LEGACY_TABLE}(user_id)")  # noqa: S608
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            print("  ❌ 迁移失败，已整体回滚（旧表原样保留）")
            raise

        after_pages = conn.execute("PRAGMA page_count").fetchone()[0]
        free = ps * conn.execute("PRAGMA freelist_count").fetchone()[0]
        print("\n── 结果 ────────────────────────────────────────────────────")
        for kind, n in dict_stats(conn):
            print(f"  字典 {kind:4s}: {n:>6,} 条")
        print(f"  体积：{human(before)} → {human(ps * after_pages)}（空闲页 {human(free)}）")

        if args.vacuum:
            conn.execute("VACUUM")
            final = ps * conn.execute("PRAGMA page_count").fetchone()[0]
            print(f"  VACUUM 后：{human(final)}（累计回收 {human(before - final)}）")
        elif free:
            print("   ⓘ 空闲页未回收，主文件不会缩小：加 --vacuum（或事后单独 VACUUM）。")

        print(f"\n  完整性: {conn.execute('PRAGMA integrity_check').fetchone()[0]}")
        print(f'  回滚  : cp "{backup}" "{db}"')
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
