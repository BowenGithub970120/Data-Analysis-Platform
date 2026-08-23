#!/usr/bin/env python3
"""清理 fas_gats_beef_trade 表中混入的 UN Comtrade 行，仅保留 FAS GATS 数据。

背景：
- fas_gats.py 旧版本在无 USDA_FAS_API_KEY 时会降级把 UN Comtrade 数据写进
  cattle_usa.db 的 fas_gats_beef_trade 表（同一张表，无来源标记）。
- 修复后该表只写 FAS 数据（source='FAS'）；存量 Comtrade 行 source 为 NULL。
- 本脚本删除 source IS NULL / != 'FAS' 的行，使表"只含 FAS 数据"。

安全：运行前对目标 DB 做完整文件备份（同目录 *_before_cleanup_<ts>.db）。幂等。

用法：
    python scripts/cleanup_fas_gats_comtrade_rows.py <path/to/cattle_usa.db>
    # 不传路径则打印已知候选路径并退出
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

TABLE = "fas_gats_beef_trade"

CANDIDATES = [
    "backend/data/cattle_usa.db",
    "database/data/cattle_usa.db",
    "data/cattle_global/cattle_usa.db",
]


def _count(conn: sqlite3.Connection) -> int:
    try:
        return conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    except sqlite3.OperationalError:
        return 0


def _has_source_col(conn: sqlite3.Connection) -> bool:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})").fetchall()}
    return "source" in cols


def cleanup(db_path: Path) -> None:
    if not db_path.exists():
        print(f"  ✗ 不存在: {db_path}")
        return

    # 1) 完整备份（铁律：删前先备份）
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = db_path.with_name(f"{db_path.stem}_before_cleanup_{ts}.db")
    shutil.copy2(db_path, backup)
    print(f"  ✓ 备份 -> {backup}")

    conn = sqlite3.connect(str(db_path))
    try:
        if not _has_source_col(conn):
            print(f"  ✗ 表 {TABLE} 尚无 source 列（请先运行一次 fetch_fas_gats 触发 _migrate_schema），跳过")
            return
        before = _count(conn)
        conn.execute(
            f"DELETE FROM {TABLE} WHERE source IS NULL OR source != 'FAS'"
        )
        conn.commit()
        after = _count(conn)
        print(f"  ✓ 清理完成: {before} -> {after} 行（删除 {before - after} 行 Comtrade 存量）")
    finally:
        conn.close()


def main() -> int:
    if len(sys.argv) > 1:
        targets = [Path(sys.argv[1])]
    else:
        print("未指定 DB 路径，已知候选：")
        for c in CANDIDATES:
            p = Path(c)
            mark = " ✓存在" if p.exists() else " （不存在）"
            print(f"  - {c}{mark}")
        print("\n请显式指定权威库路径：")
        print("  python scripts/cleanup_fas_gats_comtrade_rows.py <path/to/cattle_usa.db>")
        return 1

    print(f"清理目标: {targets[0]}")
    cleanup(targets[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
