#!/usr/bin/env python3
"""全库「版本权威」盘点（**G02.5 / 只读**，安全审计 SHOULD-07）。

## 它回答什么问题

ADR-036 引入 `schema_migrations` 作为唯一的 schema 版本权威之后，
**"一个库里存在两套版本权威"** 就成了必须可见的风险（安全审计 §8.3）：
两套记账各说各话，会让「这个库现在是第几版」变得**比没有迁移框架时更难判断**。

本脚本遍历 `data/**/*.db`，对每个库报告三类权威标记：

1. `alembic_version` 表（历史遗留的 Alembic 机制；已实证全仓**无** `alembic.ini`、
   无 `alembic/` 目录、无任何读写者 ⇒ 死机制，但表还在：`data/app/unified.db`）
2. `schema_migrations` 表（ADR-036 新权威）
3. 非零 `PRAGMA user_version`

## 它**不**做什么

- **只读**：全部以 `file:<path>?mode=ro` 打开，不写任何库。
- **不处置**：发现并存权威时只报告；处置（DROP 遗留表 / 基线导入）必须走人工决策。
- runner 侧的**硬护栏**在 `backend/src/db/migrations/runner.py::_foreign_version_authority`
  （写 `schema_migrations` 前检测到并存权威即拒绝 apply）—— 本脚本是它的"看得见的清单"。

用法::

    python backend/scripts/check_version_authority.py            # 人类可读
    python backend/scripts/check_version_authority.py --json     # 机器可读
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA_DIR = REPO / "data"

#: 被视为「另一套版本权威」的表名（与 runner.FOREIGN_VERSION_TABLES 保持一致）。
FOREIGN_VERSION_TABLES = ("alembic_version",)

SKIP_DIR_NAMES = frozenset({"_tmp", "_backups", "backups", "cache", "training_locks", "__pycache__"})


def collect(data_dir: Path) -> list[dict]:
    """只读收集每个库的版本权威标记。永不抛异常（单库失败记为 error 条目）。"""
    out: list[dict] = []
    for p in sorted(data_dir.rglob("*.db")):
        if any(part in SKIP_DIR_NAMES or part.startswith(".") for part in p.relative_to(data_dir).parts[:-1]):
            continue
        entry: dict = {
            "path": p.as_posix(),
            "size_bytes": p.stat().st_size,
            "alembic_version": None,
            "schema_migrations_max": None,
            "schema_migrations_count": 0,
            "user_version": 0,
            "conflicts": [],
            "error": None,
        }
        try:
            conn = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
            try:
                for table in FOREIGN_VERSION_TABLES:
                    hit = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
                    if hit:
                        rows = conn.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608 - 表名是常量
                        entry["alembic_version"] = rows
                        entry["conflicts"].append(f"{table} 表")
                mig = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
                ).fetchone()
                if mig:
                    cnt, mx = conn.execute("SELECT COUNT(*), MAX(version) FROM schema_migrations").fetchone()
                    entry["schema_migrations_count"], entry["schema_migrations_max"] = cnt, mx
                entry["user_version"] = conn.execute("PRAGMA user_version").fetchone()[0]
                if entry["user_version"]:
                    entry["conflicts"].append(f"PRAGMA user_version={entry['user_version']}")
            finally:
                conn.close()
        except sqlite3.Error as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        out.append(entry)
    return out


def verdict_of(entry: dict) -> str:
    """给每个库一句判定。"""
    if entry["error"]:
        return f"读取失败：{entry['error']}"
    if entry["conflicts"]:
        return "⛔ 并存版本权威（G04/runner 会拒绝 apply）：" + "、".join(entry["conflicts"])
    if entry["schema_migrations_count"]:
        return f"✅ 已纳入迁移框架（{entry['schema_migrations_count']} 条，最新 {entry['schema_migrations_max']}）"
    return "— 无版本权威（未纳入迁移，现状）"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="全库版本权威盘点（只读）")
    ap.add_argument("--data-dir", default="", help="数据目录（默认 data/，测试用）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    data_dir = Path(args.data_dir) if args.data_dir else DATA_DIR
    entries = collect(data_dir)

    if args.json:
        print(json.dumps(entries, ensure_ascii=False, indent=2))
        return 0

    flagged = [e for e in entries if e["conflicts"] or e["error"]]
    print("═" * 72)
    print(f" 版本权威盘点 —— {data_dir.as_posix()}（共 {len(entries)} 个库，只读）")
    print("═" * 72)
    for e in entries:
        if e["conflicts"] or e["error"] or e["schema_migrations_count"]:
            print(f"\n {e['path']}")
            print(f"    {verdict_of(e)}")
    print(
        f"\n 合计：{len(entries)} 库，其中 {len(flagged)} 个存在并存权威/异常，"
        f"{sum(1 for e in entries if e['schema_migrations_count'])} 个已纳入迁移框架。"
    )
    print(" 处置原则：runner 侧已有硬护栏（检测到并存权威即拒绝 apply）；")
    print(" 遗留表的 DROP/基线导入必须人工决策，本脚本不做任何写操作。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
