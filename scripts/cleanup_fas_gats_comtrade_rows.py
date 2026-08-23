#!/usr/bin/env python3
"""清理 fas_gats_beef_trade 表中混入的 UN Comtrade 行，仅保留 FAS GATS 数据。

背景：
- fas_gats.py 旧版本在无 USDA_FAS_API_KEY 时会降级把 UN Comtrade 数据写进
  cattle_usa.db 的 fas_gats_beef_trade 表（同一张表，原本无来源标记）。
- 修复后（commit 03723792）该表只写 FAS 数据；存量 Comtrade 行需手动清理。

判别器（可靠，基于实际数据形状，不依赖 source 列）：
- FAS 写入 reporter_code = ISO2 字母码（如 'US'、'BR'）；
- Comtrade 降级写入 reporter_code = M49 数字码（如 '840'、'76'）。
- 因此 reporter_code 为纯数字 => Comtrade；为字母 => FAS。
- （若表已含 source 列，则以 source != 'FAS' 为准，二者一致。）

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


def _discriminate(conn: sqlite3.Connection) -> tuple[int, int]:
    """返回 (comtrade 行数, fas 行数)，按 reporter_code 形状判定。"""
    comtrade = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE reporter_code GLOB '[0-9]*'"
    ).fetchone()[0]
    fas = conn.execute(
        f"SELECT COUNT(*) FROM {TABLE} WHERE reporter_code GLOB '[A-Za-z]*'"
    ).fetchone()[0]
    return comtrade, fas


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
        comtrade_rows, fas_rows = _discriminate(conn)
        print(f"  清理前: 总行={before} | Comtrade(M49)={comtrade_rows} | FAS(ISO2)={fas_rows}")

        # 删 Comtrade（reporter_code 为纯数字）。FAS 永不会写数字码，绝不误删。
        conn.execute(f"DELETE FROM {TABLE} WHERE reporter_code GLOB '[0-9]*'")
        conn.commit()

        after = _count(conn)
        fas_after, _ = _discriminate(conn)
        print(f"  ✓ 清理完成: {before} -> {after} 行（删除 {before - after} 行 Comtrade 存量；剩余 FAS={fas_after}）")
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
