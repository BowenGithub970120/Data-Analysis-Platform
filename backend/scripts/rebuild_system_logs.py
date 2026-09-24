"""``system_logs`` 重建迁移：TEXT 主键 + 低基数列 → rowid + 字典表。

与 ``rebuild_api_access_logs.py`` **同构**（备份 → 单事务 → 逐列指纹校验 → 换名）。
若将来出现第三张需要重建的表，应先把两者共用的框架抽成公共模块，而不是再复制一份。

背景与收益（2026-09-24 实测 data/app/logs.db，113,598 行）
---------------------------------------------------------
==========================  =========  ==================================================
项                           体积        处置
==========================  =========  ==================================================
``id`` TEXT 主键（数据）       3.9 MB     → INTEGER rowid
  └ 主键 autoindex              4.9 MB     → 随之消失
``log_level`` TEXT             0.75 MB    → ``log_level_id`` 引用（**仅 2 个 distinct**）
``log_type`` TEXT              0.78 MB    → ``log_type_id`` 引用（3 个）
``module`` TEXT                0.91 MB    → ``module_id`` 引用（69 个）
``message`` TEXT               9.57 MB    → **保持 TEXT**（45,280 个不同取值，字典化无收益）
==========================  =========  ==================================================

**对外契约不变**：读取走 ``logs_repository.py::_SYSTEM_LOGS_SELECT`` 投影，把字典 id
还原成原字符串、``id`` CAST 回 TEXT，字段名与顺序与改造前逐字一致。

安全设计（与 api 版完全一致）
----------------------------
* 默认 **dry-run**
* ``--apply`` 前**必定整库备份**（含 ``-wal`` / ``-shm``）
* **全程单事务**（``isolation_level = None`` + 显式 ``BEGIN IMMEDIATE``）——
  Python sqlite3 的隐式事务**不覆盖 DDL**，不这么做的话 ``DROP TABLE`` 会即时生效、
  失败时 rollback 救不回旧表
* **逐列指纹校验（全表不抽样）**
* 幂等：已是新结构时直接退出

用法::

    python backend/scripts/rebuild_system_logs.py            # 看会迁移什么
    python backend/scripts/rebuild_system_logs.py --apply    # 执行（先备份）
    python backend/scripts/rebuild_system_logs.py --apply --vacuum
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

LEGACY_TABLE = "system_logs"
NEW_TABLE = "system_logs_rebuilt"

#: (字典 kind, 旧列名, 是否可空)。`module` / `log_level` 在旧 schema 是 NOT NULL，
#: 缺失时用空串占位（而不是丢弃整条日志）。
DICT_COLUMNS: tuple[tuple[str, str, bool], ...] = (
    ("log_level", "log_level", False),
    ("log_type", "log_type", True),
    ("module", "module", False),
)

NEW_TABLE_DDL = f"""
    CREATE TABLE {NEW_TABLE} (
        id           INTEGER PRIMARY KEY,
        log_level_id INTEGER NOT NULL DEFAULT 0,
        log_type_id  INTEGER,
        module_id    INTEGER NOT NULL DEFAULT 0,
        message      TEXT NOT NULL DEFAULT '',
        stack_trace  TEXT,
        request_id   TEXT,
        user_id      TEXT,
        ip_address   TEXT,
        created_at   TEXT NOT NULL
    )
"""

FINGERPRINT_KEYS = (
    "rows",
    "level_bytes",
    "type_bytes",
    "module_bytes",
    "message_bytes",
    "stack_bytes",
    "request_bytes",
    "user_bytes",
    "ip_bytes",
    "level_distinct",
    "type_distinct",
    "created_min",
    "created_max",
)


def human(size: float) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{value:.1f}TB"


def is_rebuilt(conn: sqlite3.Connection, table: str = LEGACY_TABLE) -> bool:
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]  # noqa: S608
    return "log_level_id" in cols


def fingerprint(conn: sqlite3.Connection, table: str) -> dict[str, Any]:
    """逐列指纹：新旧结构**还原后**的口径必须一致（全表，不抽样）。"""
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}  # noqa: S608
    joined = "log_level_id" in cols
    if joined:
        src = f"""
            FROM {table} s
            LEFT JOIN log_dict l ON l.kind = 'log_level' AND l.id = s.log_level_id
            LEFT JOIN log_dict t ON t.kind = 'log_type'  AND t.id = s.log_type_id
            LEFT JOIN log_dict m ON m.kind = 'module'    AND m.id = s.module_id
        """
        level, ltype, module = "COALESCE(l.value, '')", "t.value", "COALESCE(m.value, '')"
    else:
        src = f"FROM {table} s"
        level, ltype, module = "COALESCE(s.log_level, '')", "s.log_type", "COALESCE(s.module, '')"

    sql = f"""
        SELECT COUNT(*),
               COALESCE(SUM(LENGTH({level})), 0),
               COALESCE(SUM(LENGTH(COALESCE({ltype}, ''))), 0),
               COALESCE(SUM(LENGTH({module})), 0),
               COALESCE(SUM(LENGTH(COALESCE(s.message, ''))), 0),
               COALESCE(SUM(LENGTH(COALESCE(s.stack_trace, ''))), 0),
               COALESCE(SUM(LENGTH(COALESCE(s.request_id, ''))), 0),
               COALESCE(SUM(LENGTH(COALESCE(s.user_id, ''))), 0),
               COALESCE(SUM(LENGTH(COALESCE(s.ip_address, ''))), 0),
               COUNT(DISTINCT {level}),
               COUNT(DISTINCT COALESCE({ltype}, '')),
               MIN(s.created_at),
               MAX(s.created_at)
          {src}
    """
    row = conn.execute(sql).fetchone()
    return dict(zip(FINGERPRINT_KEYS, row, strict=True))


def main() -> int:
    ap = argparse.ArgumentParser(description="system_logs 重建迁移（默认 dry-run）")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--vacuum", action="store_true")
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
        print(f" system_logs 重建迁移  {mode}")
        print("═" * 72)
        print(f"  库文件 : {db}")
        print(f"  当前体积: {human(before)}")

        if is_rebuilt(conn):
            print("\n✅ 已是新结构（存在 log_level_id 列）—— 无需迁移（幂等退出）。")
            return 0

        rows = conn.execute(f"SELECT COUNT(*) FROM {LEGACY_TABLE}").fetchone()[0]  # noqa: S608
        if not rows:
            print("\n⚠️  旧表为空，无需迁移。")
            return 0

        print("\n── 旧表概况 ────────────────────────────────────────────────")
        print(f"  行数: {rows:,}")
        for kind, col, nullable in DICT_COLUMNS:
            d = conn.execute(f"SELECT COUNT(DISTINCT {col}) FROM {LEGACY_TABLE}").fetchone()[0]  # noqa: S608
            total = conn.execute(f"SELECT COALESCE(SUM(LENGTH({col})), 0) FROM {LEGACY_TABLE}").fetchone()[0]  # noqa: S608
            print(f"  {kind:10s}: {d:>6,} 个 distinct，共 {human(total):>9}{'（可空）' if nullable else ''}")

        if not args.apply:
            print("\n📋 DRY-RUN：加 --apply 执行（先整库备份，迁移全程单事务）。")
            return 0

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = args.backup_dir / f"logs_rebuild_sys_{stamp}" / db.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db, backup)
        for suffix in ("-wal", "-shm"):
            src = Path(f"{db}{suffix}")
            if src.exists():
                shutil.copy2(src, Path(f"{backup}{suffix}"))
        print(f"\n💾 备份完成：{backup}（{human(backup.stat().st_size)}）")

        expected = fingerprint(conn, LEGACY_TABLE)
        print("  迁移前指纹已采集（13 项，覆盖全表）")

        # 关掉隐式事务再手动 BEGIN —— Python sqlite3 的自动 BEGIN 不覆盖 DDL，
        # 否则 DROP TABLE 会即时生效，失败时 rollback 救不回旧表。
        conn.isolation_level = None
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(f"DROP TABLE IF EXISTS {NEW_TABLE}")  # noqa: S608
            conn.execute(NEW_TABLE_DDL)

            for kind, col, _nullable in DICT_COLUMNS:
                conn.execute(
                    "INSERT OR IGNORE INTO log_dict (kind, value) "
                    f"SELECT ?, {col} FROM {LEGACY_TABLE} WHERE {col} IS NOT NULL GROUP BY {col}",
                    (kind,),
                )
            # 不可空列需要空串兜底项（旧 schema 里它们的默认值是 ''）
            for kind, _col, nullable in DICT_COLUMNS:
                if not nullable:
                    conn.execute("INSERT OR IGNORE INTO log_dict (kind, value) VALUES (?, '')", (kind,))

            conn.execute(f"""
                INSERT INTO {NEW_TABLE} (
                    log_level_id, log_type_id, module_id, message, stack_trace,
                    request_id, user_id, ip_address, created_at
                )
                SELECT COALESCE(l.id, lf.id),
                       t.id,
                       COALESCE(m.id, mf.id),
                       s.message, s.stack_trace, s.request_id, s.user_id, s.ip_address, s.created_at
                  FROM {LEGACY_TABLE} s
                  LEFT JOIN log_dict l  ON l.kind  = 'log_level' AND l.value  = s.log_level
                  LEFT JOIN log_dict lf ON lf.kind = 'log_level' AND lf.value = ''
                  LEFT JOIN log_dict t  ON t.kind  = 'log_type'  AND t.value  = s.log_type
                  LEFT JOIN log_dict m  ON m.kind  = 'module'    AND m.value  = s.module
                  LEFT JOIN log_dict mf ON mf.kind = 'module'    AND mf.value = ''
            """)

            copied = conn.execute(f"SELECT COUNT(*) FROM {NEW_TABLE}").fetchone()[0]  # noqa: S608
            got = fingerprint(conn, NEW_TABLE)
            diff = {k: (expected[k], got[k]) for k in FINGERPRINT_KEYS if expected[k] != got[k]}
            if diff:
                raise RuntimeError(f"指纹不一致，已回滚：{diff}")
            print(f"  ✅ 回填 {copied:,} 行，指纹 13 项逐列一致")

            conn.execute(f"DROP TABLE {LEGACY_TABLE}")  # noqa: S608
            conn.execute(f"ALTER TABLE {NEW_TABLE} RENAME TO {LEGACY_TABLE}")  # noqa: S608
            conn.execute(f"CREATE INDEX idx_system_logs_created_at ON {LEGACY_TABLE}(created_at DESC)")  # noqa: S608
            conn.execute(f"CREATE INDEX idx_system_logs_level ON {LEGACY_TABLE}(log_level_id)")  # noqa: S608
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            print("  ❌ 迁移失败，已整体回滚（旧表原样保留）")
            raise

        after_pages = conn.execute("PRAGMA page_count").fetchone()[0]
        free = ps * conn.execute("PRAGMA freelist_count").fetchone()[0]
        print("\n── 结果 ────────────────────────────────────────────────────")
        for kind, n in conn.execute("SELECT kind, COUNT(*) FROM log_dict GROUP BY kind ORDER BY kind"):
            print(f"  字典 {kind:10s}: {n:>6,} 条")
        print(f"  体积：{human(before)} → {human(ps * after_pages)}（空闲页 {human(free)}）")

        if args.vacuum:
            conn.execute("VACUUM")
            final = ps * conn.execute("PRAGMA page_count").fetchone()[0]
            print(f"  VACUUM 后：{human(final)}（累计回收 {human(before - final)}）")
        elif free:
            print("   ⓘ 空闲页未回收：加 --vacuum 或事后单独 VACUUM。")

        print(f"\n  完整性: {conn.execute('PRAGMA integrity_check').fetchone()[0]}")
        print(f'  回滚  : cp "{backup}" "{db}"  （同时需 git revert 对应提交）')
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
