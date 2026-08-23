#!/usr/bin/env python3
"""清理 fas_gats_beef_trade 表中混入的 UN Comtrade 行，仅保留 FAS 槽位数据。

背景：
- fas_gats.py 旧版本在无 USDA_FAS_API_KEY 时会降级把 UN Comtrade 数据写进
  cattle_usa.db 的 fas_gats_beef_trade 表（同一张表，原本无来源标记）。
- 修复后（commit 03723792）该表只写 FAS 槽位数据；存量 Comtrade 行需手动清理。

判别器（2026-08-23 更新，避免误删 ERS 回填行）：
- 表含 source 列时（现状）：source='FAS' => FAS 槽位（保留）；source IS NULL/其他 => 待清理。
  （历史 Comtrade 混入行写于 source 列引入之前，均为 NULL。）
- 表不含 source 列时（旧库回退）：reporter_code 形状判别——
  * 3 位数字（M49，如 '840'、'76'）=> Comtrade（删）
  * 4 位数字（ERS GEOGRAPHY_CODE，如 '5800'=韩国；2026-08-23 起 ERS 无 Key 回填行）=> 保留
  * 字母（ISO2，如 'US'、'BR'）=> FAS API（保留）

安全：运行前对目标 DB 做完整文件备份（同目录 *_before_cleanup_<ts>.db）。幂等。

用法：
    python scripts/cleanup_fas_gats_comtrade_rows.py <path/to/cattle_usa.db>
    # 不传路径则打印已知候选路径并退出

注：2026-08-23 已于权威库 data/cattle_global/cattle_usa.db 执行过一次，
删除 37793 行 Comtrade（全表），备份在 data/cattle_global/_backups_fas_gats_comtrade_2026-08-23/。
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
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")]
    return "source" in cols


def _discriminate(conn: sqlite3.Connection) -> tuple[int, int]:
    """返回 (待清理行数, 保留行数)。

    优先 source 列（历史 Comtrade 行为 NULL）；无 source 列时回退 reporter_code 形状：
    3 位数字=M49 Comtrade；4 位数字=ERS GEOGRAPHY_CODE（保留）；字母=ISO2 FAS（保留）。
    """
    if _has_source_col(conn):
        bad = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE source IS NULL OR source <> 'FAS'").fetchone()[0]
        keep = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE source = 'FAS'").fetchone()[0]
        return bad, keep
    # 无 source 列的旧库：仅 3 位数字（M49）判定为 Comtrade
    comtrade = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE reporter_code GLOB '[0-9][0-9][0-9]'").fetchone()[0]
    total = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    return comtrade, total - comtrade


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
        before = _count(conn)
        bad_rows, keep_rows = _discriminate(conn)
        print(f"  清理前: 总行={before} | 待清理={bad_rows} | 保留={keep_rows}")

        if _has_source_col(conn):
            # 现状库：source != 'FAS'（含历史 Comtrade 的 NULL）即为待清理
            conn.execute(f"DELETE FROM {TABLE} WHERE source IS NULL OR source <> 'FAS'")
        else:
            # 旧库回退：仅删 3 位 M49 数字码（Comtrade）；ERS 4 位码与 ISO2 字母码保留
            conn.execute(f"DELETE FROM {TABLE} WHERE reporter_code GLOB '[0-9][0-9][0-9]'")
        conn.commit()

        after = _count(conn)
        print(f"  ✓ 清理完成: {before} -> {after} 行（删除 {before - after} 行待清理数据）")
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
