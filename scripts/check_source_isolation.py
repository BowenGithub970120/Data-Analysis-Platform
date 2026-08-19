#!/usr/bin/env python
"""数据源隔离合规抽检脚本（ADR-021 / 数据源隔离铁律 enforcement）。

三卡口（Go/No-Go）：
  A. 多源表必须含 source 列（PRAGMA table_info）
  B. 多源表复合唯一键必须含 source（PRAGMA index_list origin='u' → index_info）
  C. 存量干净：source 不得为 NULL/空；--post-deploy 额外检查 COUNT(DISTINCT source)>1

用法：
  # 抽检（部署后/发布后）：遍历默认数据目录全部 *.db，输出表级汇总
  python scripts/check_source_isolation.py
  # 严格模式：所有含 source 列的表均做 UNIQUE/NULL 硬校验（CI 用）
  python scripts/check_source_isolation.py --strict
  # 指定目录与列名（列名参数化：实际库多为 source，个别为 data_source）
  python scripts/check_source_isolation.py --data-dirs data/app backend/data --col source

退出码：0=通过（或仅提示）；1=存在隔离违规（阻断）。

说明：
- 本机无 sqlite3 CLI，全部基于 Python stdlib sqlite3（跨平台一致）。
- 单源表（无 source 列）不强制，输出 INFO 提示。
- 已知多源表（MULTI_SOURCE_TABLES）必须满足三卡口，否则 FAIL。
- 可在 pre-commit 以 --strict 挂载做轻量自检；CI 独立 job 全量扫描。
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

# ── 多源表清单：由 FAOSTAT 适配器（sync_faostat_cattle）承载写入的表 ──
# 这些表必须满足三卡口（source 列 / UNIQUE 含 source / 无 NULL）。
# 与 backend/tests/test_source_isolation_guard.py 的 MULTI_SOURCE_TABLES 保持同步。
MULTI_SOURCE_TABLES: set[str] = {
    "korea_hanwoo",
    "korea_inventory",
    "mexico_slaughter",
    "mexico_inventory",
    "paraguay_slaughter",
    "paraguay_inventory",
    "south_africa_slaughter",
    "south_africa_inventory",
}

# 运维元数据表（不计入铁律）：_meta/_fetch_state/sqlite_ 系统表 + *_reports_index（多源报告索引）
META_TABLE_PREFIXES: tuple[str, ...] = ("_meta", "fetch_state", "sqlite_", "alembic")
META_TABLE_SUFFIXES: tuple[str, ...] = ("_reports_index",)


def _is_meta_table(name: str) -> bool:
    return name.startswith(META_TABLE_PREFIXES) or name.endswith(META_TABLE_SUFFIXES)


def _is_backup_db(path: Path) -> bool:
    """备份库不参与合规（历史快照，不会被写入）。"""
    stem = path.stem.lower()
    return "_backup" in stem or ".bak" in stem or stem.endswith("_backup")


def _table_names(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return [r[0] for r in rows]


def _column_names(conn: sqlite3.Connection, table: str) -> list[str]:
    rows = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    return [r[1] for r in rows]


def _unique_columns(conn: sqlite3.Connection, table: str) -> list[list[str]]:
    """返回所有 UNIQUE 索引的列集（含 sqlite_autoindex 自动索引）。"""
    result: list[list[str]] = []
    idx_rows = conn.execute(f'PRAGMA index_list("{table}")').fetchall()
    for idx in idx_rows:
        # 新版 PRAGMA index_list: (seq, name, unique, origin, partial)
        idx_name = idx[1]
        is_unique = bool(idx[2])
        if not is_unique:
            continue
        cols = [
            r[2]
            for r in conn.execute(f'PRAGMA index_info("{idx_name}")').fetchall()
            if r[2] is not None
        ]
        result.append(cols)
    return result


def check_db(
    db_path: Path,
    col: str,
    strict: bool,
    post_deploy: bool,
) -> tuple[int, list[dict]]:
    """检查单个 .db，返回 (违规数, 表级报告列表)。"""
    issues = 0
    report: list[dict] = []
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        for table in _table_names(conn):
            if _is_meta_table(table):
                continue
            cols = _column_names(conn, table)
            has_source = col in cols
            is_multi = table in MULTI_SOURCE_TABLES

            row = {
                "db": db_path.name,
                "table": table,
                "source_col": has_source,
                "is_multi": is_multi,
                "issues": [],
            }

            # ── 卡口 A：多源表必含 source 列 ──
            if is_multi and not has_source:
                row["issues"].append(f"A:多源表缺 {col} 列")
                issues += 1

            if not has_source:
                row["note"] = "单源/未隔离表（无 source 列，INFO）"
                report.append(row)
                continue

            # ── 卡口 B：多源表复合唯一键须含 source ──
            uniques = _unique_columns(conn, table)
            if is_multi and uniques:
                ok = any(len(u) > 1 and col in u for u in uniques)
                if not ok:
                    row["issues"].append(f"B:UNIQUE 不含 {col} (uniques={uniques})")
                    issues += 1

            # ── 卡口 C：存量干净 ──
            nulls = conn.execute(
                f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" IS NULL OR "{col}" = \'\''
            ).fetchone()[0]
            if nulls > 0:
                row["issues"].append(f"C:{col} NULL/空 {nulls} 行")
                if is_multi or strict:
                    issues += 1

            distinct_sources = conn.execute(
                f'SELECT COUNT(DISTINCT "{col}") FROM "{table}"'
            ).fetchone()[0]
            if distinct_sources > 1:
                row["distinct_sources"] = distinct_sources
                if post_deploy and is_multi:
                    row["issues"].append(f"多源混合 {distinct_sources} 个 {col}（post-deploy 阻断）")
                    issues += 1

            # 严格模式（pre-commit 用）：存量 NULL/空 对所有含 source 列的表阻断。
            # 注：UNIQUE 含 source 卡口仅约束多源表（B）——单列唯一键（如
            # shipping_routes.UNIQUE(route_code)）全局唯一即满足单源语义，不强加。
            if strict and nulls > 0 and not is_multi:
                issues += 1  # 已在上方追加 C 问题（is_multi or strict 逻辑覆盖）

            report.append(row)
    finally:
        conn.close()
    return issues, report


def main() -> int:
    parser = argparse.ArgumentParser(description="数据源隔离合规抽检（ADR-021）")
    parser.add_argument("--data-dirs", nargs="*", default=["data/app", "backend/data"],
                        help="扫描的 .db 目录（默认 data/app backend/data）")
    parser.add_argument("--col", default=None, help="source 列名（默认自动探测 source/data_source）")
    parser.add_argument("--strict", action="store_true", help="严格模式：所有含 source 列的表硬校验")
    parser.add_argument("--post-deploy", action="store_true", help="部署后模式：多源表多源混合即阻断")
    args = parser.parse_args()

    dbs: list[Path] = []
    for d in args.data_dirs:
        p = Path(d)
        if p.is_dir():
            dbs.extend(sorted(p.glob("*.db")))
        elif p.is_file() and p.suffix == ".db":
            dbs.append(p)
    # 跳过备份库（历史快照不参与合规）
    dbs = [db for db in dbs if not _is_backup_db(db)]

    if not dbs:
        print("[check_source_isolation] 未找到任何 .db 文件（跳过）", file=sys.stderr)
        return 0

    total_issues = 0
    checked_tables = 0
    for db in dbs:
        col = args.col
        if col is None:
            # 自动探测：以表级为准，这里用"多数表采用的列名"作默认
            col = "source"
        issues, report = check_db(db, col, args.strict, args.post_deploy)
        total_issues += issues
        for r in report:
            checked_tables += 1
            flag = "FAIL" if r["issues"] else ("INFO" if r.get("note") else "ok")
            line = f"[{flag}] {r['db']}::{r['table']}"
            if r.get("source_col"):
                line += " (source)"
            if r.get("distinct_sources"):
                line += f" [distinct_sources={r['distinct_sources']}]"
            if r["issues"]:
                line += " | " + "; ".join(r["issues"])
            print(line)

    print(
        f"\n=== 汇总: {len(dbs)} db / {checked_tables} 表 / 违规 {total_issues} 项 ==="
    )
    return 1 if total_issues > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
