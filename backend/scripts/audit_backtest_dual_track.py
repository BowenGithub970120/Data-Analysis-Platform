"""Q0-2：回测结果双轨存储审计（只读，ADR-052 / Q2-1 的输入）。

背景（2026-10-25 审查坐实）：
  活路径 A（legacy）：/api/v1/backtrader/* → backtest_service.py →
      backend/src/db/backtest_history.py → ``backtest_history`` 表
  活路径 B（DDD）：  /api/v1/backtest/* → backtest/api/controllers.py →
      SQLAlchemyBacktestRepository → ``quant_backtests`` 家族表
  两表同在 data/app/unified.db，两条写路径并存。

本脚本**只读**（sqlite3 ``mode=ro`` URI，零写入、零建表、零迁移），
产出两轨事实数据：行数、日期分布、状态分布、策略覆盖面、明细表孤儿率。
静态调用面（前端端点消费）不在本脚本职责内——由审计报告以 grep 证据登记。

用法::

    python backend/scripts/audit_backtest_dual_track.py            # 打到 stdout
    python backend/scripts/audit_backtest_dual_track.py --out X.md # 落盘

数据目录解析：``ART_DATA_DIR`` 有值时以其为根，否则用仓库内 ``data/``
（与 backend.src.shared.core.paths 同规则）。审计目标就是真实数据目录，
因此**运行时不应设置 ART_DATA_DIR**；设置了就会审计那个根（测试场景）。
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

TABLES = {
    "A_legacy": "backtest_history",
    "B_ddd_main": "quant_backtests",
    "B_ddd_orders": "quant_backtest_orders",
    "B_ddd_positions": "quant_backtest_positions",
}


def resolve_unified_db() -> Path:
    """解析 unified.db 路径（与 paths.py 同规则：ART_DATA_DIR 优先）。"""
    root = Path(os.environ["ART_DATA_DIR"]) if os.environ.get("ART_DATA_DIR") else REPO / "data"
    return root / "app" / "unified.db"


def connect_ro(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        print(f"[audit] unified.db 不存在：{db_path}", file=sys.stderr)
        raise SystemExit(2)
    uri = f"file:{db_path.as_posix()}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    return row is not None


def columns_of(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def pick(columns: list[str], *candidates: str) -> str | None:
    for c in candidates:
        if c in columns:
            return c
    return None


def scalar(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> object:
    return conn.execute(sql, params).fetchone()[0]


def audit_table(conn: sqlite3.Connection, label: str, table: str) -> list[str]:
    """返回该表的 markdown 事实行；表不存在时明确报告（不静默跳过）。"""
    if not table_exists(conn, table):
        return [f"| {label} | `{table}` | **表不存在** | - | - | - |"]

    cols = columns_of(conn, table)
    total = scalar(conn, f"SELECT COUNT(*) FROM {table}")
    facts = [f"| {label} | `{table}` | {total} |"]

    strat_col = pick(cols, "strategy_id", "strategy_name")
    if strat_col:
        n_strat = scalar(conn, f"SELECT COUNT(DISTINCT {strat_col}) FROM {table}")
        facts.append(f"| {label} 策略覆盖面 | `{table}.{strat_col}` | {n_strat} 个不同策略 |")

    date_col = pick(cols, "start_date", "created_at", "created_date", "fitted_at")
    if date_col:
        lo, hi = conn.execute(f"SELECT MIN({date_col}), MAX({date_col}) FROM {table}").fetchone()
        facts.append(f"| {label} 日期范围 | `{table}.{date_col}` | {lo} → {hi} |")

    status_col = pick(cols, "status")
    if status_col:
        rows = conn.execute(
            f"SELECT {status_col}, COUNT(*) FROM {table} GROUP BY {status_col} ORDER BY 2 DESC"
        ).fetchall()
        dist = "，".join(f"{s or 'NULL'}×{n}" for s, n in rows)
        facts.append(f"| {label} 状态分布 | `{table}.{status_col}` | {dist} |")

    metric_cols = [c for c in ("total_return", "sharpe_ratio", "final_value") if c in cols]
    if metric_cols:
        cond = " AND ".join(f"{c} IS NULL" for c in metric_cols)
        n_null = scalar(conn, f"SELECT COUNT(*) FROM {table} WHERE {cond}")
        facts.append(f"| {label} 核心指标全 NULL | {metric_cols} | {n_null} 行 |")

    return facts


def audit_orphans(conn: sqlite3.Connection) -> list[str]:
    """明细表（orders/positions）是否有引不到主表的孤儿行。"""
    out: list[str] = []
    for label, table, fk in (
        ("orders", "quant_backtest_orders", "backtest_id"),
        ("positions", "quant_backtest_positions", "backtest_id"),
    ):
        if not table_exists(conn, table) or not table_exists(conn, "quant_backtests"):
            out.append(f"| {label} 孤儿率 | 表缺失，无法计算 | - |")
            continue
        cols = columns_of(conn, table)
        if fk not in cols:
            out.append(f"| {label} 孤儿率 | `{table}` 无 `{fk}` 列 | - |")
            continue
        total = scalar(conn, f"SELECT COUNT(*) FROM {table}")
        orphan = scalar(
            conn,
            f"SELECT COUNT(*) FROM {table} t LEFT JOIN quant_backtests b ON t.{fk} = b.id WHERE b.id IS NULL",
        )
        pct = f"{orphan / total:.1%}" if total else "n/a"
        out.append(f"| {label} 孤儿率 | `{table}.{fk}` → `quant_backtests.id` | {orphan}/{total}（{pct}） |")
    return out


def audit_overlap(conn: sqlite3.Connection) -> list[str]:
    """两轨策略覆盖面重叠（id 语义不同——A 是字符串 history_*，B 是自增整数，无法按 id join）。"""
    out: list[str] = []
    if not table_exists(conn, "backtest_history") or not table_exists(conn, "quant_backtests"):
        return ["| 两轨重叠 | 至少一表缺失 | - |"]
    a_strat = {
        r[0] for r in conn.execute("SELECT DISTINCT strategy_id FROM backtest_history WHERE strategy_id IS NOT NULL")
    }
    b_strat = {
        r[0] for r in conn.execute("SELECT DISTINCT strategy_id FROM quant_backtests WHERE strategy_id IS NOT NULL")
    }
    both = a_strat & b_strat
    only_a = a_strat - b_strat
    only_b = b_strat - a_strat
    out.append(f"| 两轨策略重叠 | A∩B={len(both)}，仅 A={len(only_a)}，仅 B={len(only_b)} |")
    if both:
        sample = sorted(both)[:5]
        out.append(f"| 重叠策略样例 | {', '.join(sample)} |")
    return out


def build_report(db_path: Path) -> str:
    today = date.today().isoformat()
    lines: list[str] = [
        "# 回测结果双轨存储审计（Q0-2，只读）",
        "",
        f"- 审计日期：{today}",
        f"- 数据源：`{db_path}`（只读）",
        "- 口径：行数/分布取 SQL 实测；前端调用面以 grep 证据登记（见报告正文）",
        "",
        "## 1. 两轨事实数据",
        "",
        "| 维度 | 对象 | 值 |",
        "|---|---|---|",
    ]
    conn = connect_ro(db_path)
    try:
        for label, table in TABLES.items():
            lines.extend(audit_table(conn, label, table))
        lines.append("")
        lines.append("## 2. 明细表孤儿率（B 轨内部一致性）")
        lines.append("")
        lines.append("| 维度 | 关联 | 值 |")
        lines.append("|---|---|---|")
        lines.extend(audit_orphans(conn))
        lines.append("")
        lines.append("## 3. 两轨策略覆盖面重叠")
        lines.append("")
        lines.append("| 维度 | 值 |")
        lines.append("|---|---|")
        lines.extend(audit_overlap(conn))
    finally:
        conn.close()
    lines += [
        "",
        "## 4. 结论输入（供 ADR-052 / Q2-1 消费）",
        "",
        "- 记录源候选：A 轨（`backtest_history`）数据重力与前端活路径见 grep 证据；",
        "- B 轨明细表孤儿率决定 `quant_backtest_orders/positions` 是降级为详情表还是归档；",
        "- 仅 A / 仅 B 策略清单决定映射层的兼容范围。",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="回测结果双轨存储审计（只读）")
    ap.add_argument("--out", default=None, help="输出 markdown 路径（默认 stdout）")
    args = ap.parse_args(argv)

    db_path = resolve_unified_db()
    report = build_report(db_path)

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8")
        print(f"[audit] 报告已写入：{out}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
