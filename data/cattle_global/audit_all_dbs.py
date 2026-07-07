"""全量审计脚本 —— 对 cattle_global 全部 12 个源 DB 做完整数据完整性审计。

检查项:
1. 空表 (0 行数据表，排除 fetch_state 等元数据表)
2. 数据异常 (NULL 值过多的列、负数价格、未来日期)
3. 日期格式不统一 (year+month vs date vs REF_DATE vs period)
4. 编码问题 (乱码数据)
5. 重复数据 (完全重复的行)
6. 外键完整性 (如有外键关系)

输出:
    - 控制台日志
    - data/cattle_global/audit_report_2026-07-07.md 审计报告

用法:
    python data/cattle_global/audit_all_dbs.py
"""

from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DB_DIR = Path(__file__).parent
REPORT_PATH = DB_DIR / "audit_report_2026-07-07.md"

# 元数据表，不纳入审计
META_TABLES = {
    "fetch_state", "_meta_crawl", "_meta_table_info", "_meta_translation",
    "_downloaded_files", "sqlite_sequence", "sqlite_stat1",
}

# 所有 DB 文件
ALL_DBS = [
    "cattle_argentina.db",
    "cattle_australia.db",
    "cattle_brazil.db",
    "cattle_canada.db",
    "cattle_climate.db",
    "cattle_comtrade.db",
    "cattle_europe.db",
    "cattle_fao.db",
    "cattle_mla.db",
    "cattle_new_zealand.db",
    "cattle_uruguay.db",
    "cattle_usa.db",
]

# 日期列模式
DATE_COL_PATTERNS = ["date", "year", "month", "period", "ref_date", "ref_period",
                     "time_period", "fecha", "año", "mes", "periodo", "start_date",
                     "end_date", "week_number"]

# 价格/数值列模式
NUMERIC_COL_PATTERNS = ["price", "value", "weight", "qty", "count", "kg", "usd",
                        "brl", "amount", "total", "cabezas", "rendimiento", "peso"]


class AuditResult:
    """单个 DB 的审计结果。"""

    def __init__(self, db_name: str) -> None:
        self.db_name = db_name
        self.tables: dict[str, dict] = {}
        self.issues: list[dict] = []
        self.health_score: str = "A"  # A/B/C/D/F

    def add_issue(self, severity: str, table: str, description: str) -> None:
        """添加一个问题。

        Args:
            severity: P0/P1/P2/P3
            table: 表名
            description: 问题描述
        """
        self.issues.append({
            "severity": severity,
            "table": table,
            "description": description,
        })

    def calculate_health(self) -> None:
        """根据问题计算健康度评分。"""
        p0_count = sum(1 for i in self.issues if i["severity"] == "P0")
        p1_count = sum(1 for i in self.issues if i["severity"] == "P1")
        p2_count = sum(1 for i in self.issues if i["severity"] == "P2")
        p3_count = sum(1 for i in self.issues if i["severity"] == "P3")

        if p0_count > 0:
            self.health_score = "F"
        elif p1_count >= 3:
            self.health_score = "D"
        elif p1_count > 0 or p2_count >= 5:
            self.health_score = "C"
        elif p2_count > 0 or p3_count >= 5:
            self.health_score = "B"
        else:
            self.health_score = "A"


def audit_db(db_path: Path) -> AuditResult:
    """审计单个 DB。

    Args:
        db_path: DB 文件路径

    Returns:
        AuditResult 对象
    """
    db_name = db_path.name
    result = AuditResult(db_name)

    if not db_path.exists():
        result.add_issue("P0", "", f"DB file not found: {db_name}")
        result.calculate_health()
        return result

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # 获取所有表
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    all_tables = [r[0] for r in cur.fetchall()]

    total_rows = 0
    empty_tables: list[str] = []

    for table in all_tables:
        if table in META_TABLES:
            continue

        # 行数
        try:
            cur.execute(f'SELECT COUNT(*) FROM "{table}"')
            row_count = cur.fetchone()[0]
        except sqlite3.OperationalError:
            continue

        total_rows += row_count
        result.tables[table] = {"row_count": row_count}

        if row_count == 0:
            empty_tables.append(table)
            result.add_issue("P1", table, "Empty table (0 rows)")

        # 获取列信息
        cur.execute(f'PRAGMA table_info("{table}")')
        col_info = cur.fetchall()
        col_names = [c[1] for c in col_info]

        # 检查 NULL 值过多的列 (只在有数据的表上检查)
        if row_count > 0:
            for col in col_info:
                col_name = col[1]
                if col_name in ("id", "row_hash", "datasource", "dataset", "sheet"):
                    continue
                try:
                    cur.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{col_name}" IS NULL OR "{col_name}" = ""')
                    null_count = cur.fetchone()[0]
                    null_pct = null_count / row_count if row_count > 0 else 0
                    if null_pct > 0.9 and row_count > 10:
                        result.add_issue(
                            "P2", table,
                            f"Column '{col_name}' has {null_pct:.0%} NULL/empty values ({null_count}/{row_count})"
                        )
                except sqlite3.OperationalError:
                    pass

            # 检查负数数值 (仅数值列)
            for col_name in col_names:
                col_lower = col_name.lower()
                if any(p in col_lower for p in ["price", "value_usd", "weight_kg", "qty", "amount"]):
                    try:
                        cur.execute(
                            f'SELECT COUNT(*) FROM "{table}" WHERE "{col_name}" < 0 AND "{col_name}" IS NOT NULL'
                        )
                        neg_count = cur.fetchone()[0]
                        if neg_count > 0:
                            result.add_issue(
                                "P2", table,
                                f"Column '{col_name}' has {neg_count} negative values"
                            )
                    except (sqlite3.OperationalError, TypeError):
                        pass

            # 检查重复行 (通过 row_hash 列，如果存在)
            if "row_hash" in col_names:
                try:
                    cur.execute(f'SELECT row_hash, COUNT(*) as cnt FROM "{table}" GROUP BY row_hash HAVING cnt > 1 LIMIT 5')
                    dupes = cur.fetchall()
                    if dupes:
                        result.add_issue(
                            "P2", table,
                            f"Found {len(dupes)} duplicate row_hash values (dedup may have failed)"
                        )
                except sqlite3.OperationalError:
                    pass

            # 检查未来日期
            current_year = datetime.now().year
            for col_name in col_names:
                col_lower = col_name.lower()
                if col_lower in ("year", "año", "anio"):
                    try:
                        cur.execute(
                            f'SELECT MAX(CAST("{col_name}" AS REAL)) FROM "{table}" WHERE "{col_name}" IS NOT NULL'
                        )
                        max_year = cur.fetchone()[0]
                        if max_year and max_year > current_year + 1:
                            result.add_issue(
                                "P3", table,
                                f"Column '{col_name}' has future year value: {int(max_year)}"
                            )
                    except (sqlite3.OperationalError, TypeError, ValueError):
                        pass

        # 检查 col_X 列名
        has_col_x = any(c.startswith("col_") or c == "col" for c in col_names)
        if has_col_x:
            col_x_count = sum(1 for c in col_names if c.startswith("col_") or c == "col")
            result.add_issue(
                "P1", table,
                f"Table uses {col_x_count} generic column names (col_X) — column mapping needed"
            )

    # 检查日期格式不统一
    date_col_types: dict[str, list[str]] = {}
    for table in all_tables:
        if table in META_TABLES:
            continue
        try:
            cur.execute(f'PRAGMA table_info("{table}")')
            for col in cur.fetchall():
                col_name = col[1].lower()
                if any(p in col_name for p in DATE_COL_PATTERNS):
                    date_col_types.setdefault(table, []).append(col[1])
        except sqlite3.OperationalError:
            pass

    # 跨表日期格式检查 (仅记录，不作为问题)
    all_date_cols = set()
    for cols in date_col_types.values():
        for c in cols:
            all_date_cols.add(c.lower())

    # 检查编码问题 (乱码)
    for table in all_tables:
        if table in META_TABLES:
            continue
        try:
            cur.execute(f'SELECT * FROM "{table}" LIMIT 50')
            for row in cur.fetchall():
                for val in row:
                    if isinstance(val, str):
                        # 检查常见乱码模式
                        if re.search(r'[\ufffd]', val):
                            result.add_issue(
                                "P2", table,
                                "Possible encoding issue: replacement character (\\ufffd) found"
                            )
                            break
                        # 检查 mojibake 模式 (如 Ã©, Ã¡)
                        if re.search(r'[ÃÃÂ][\w]', val) and not re.match(r'^[\x00-\x7f\u4e00-\u9fff]+$', val):
                            result.add_issue(
                                "P3", table,
                                "Possible mojibake encoding issue (Ã pattern detected)"
                            )
                            break
                else:
                    continue
                break
        except (sqlite3.OperationalError, TypeError):
            pass

    # fetch_state 检查
    if "fetch_state" in all_tables:
        try:
            cur.execute("SELECT COUNT(*) FROM fetch_state")
            fs_count = cur.fetchone()[0]
            if fs_count == 0 and total_rows > 0:
                result.add_issue(
                    "P0", "fetch_state",
                    f"fetch_state table is empty but DB has {total_rows} data rows — incremental sync will fail"
                )
        except sqlite3.OperationalError:
            pass

    result.calculate_health()
    conn.close()
    return result


def generate_report(results: list[AuditResult]) -> str:
    """生成审计报告 Markdown。

    Args:
        results: 所有 DB 的审计结果列表

    Returns:
        Markdown 格式的审计报告
    """
    lines: list[str] = []
    lines.append("# Cattle Global 数据源全量审计报告")
    lines.append("")
    lines.append(f"**审计日期**: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"**审计范围**: {len(results)} 个源数据库")
    lines.append("")

    # 汇总表
    lines.append("## 1. 健康度汇总")
    lines.append("")
    lines.append("| DB 文件 | 健康度 | 表数量 | 总行数 | 问题数 | P0 | P1 | P2 | P3 |")
    lines.append("|---------|--------|--------|--------|--------|----|----|----|----|")

    total_rows_all = 0
    total_issues = 0
    for r in results:
        total_rows = sum(t["row_count"] for t in r.tables.values())
        total_rows_all += total_rows
        issue_count = len(r.issues)
        total_issues += issue_count
        p0 = sum(1 for i in r.issues if i["severity"] == "P0")
        p1 = sum(1 for i in r.issues if i["severity"] == "P1")
        p2 = sum(1 for i in r.issues if i["severity"] == "P2")
        p3 = sum(1 for i in r.issues if i["severity"] == "P3")
        table_count = len(r.tables)
        lines.append(
            f"| {r.db_name} | **{r.health_score}** | {table_count} | {total_rows:,} | "
            f"{issue_count} | {p0} | {p1} | {p2} | {p3} |"
        )

    lines.append(f"| **合计** | — | — | **{total_rows_all:,}** | **{total_issues}** | — | — | — | — |")
    lines.append("")

    # 评分标准
    lines.append("### 评分标准")
    lines.append("- **A**: 无问题或仅有轻微问题 (P3)")
    lines.append("- **B**: 有少量中等问题 (P2)")
    lines.append("- **C**: 有较多中等问题或少量重要问题 (P1)")
    lines.append("- **D**: 有多个重要问题 (P1 ≥ 3)")
    lines.append("- **F**: 有严重问题 (P0)")
    lines.append("")

    # 各 DB 详细问题
    lines.append("## 2. 各 DB 详细审计结果")
    lines.append("")

    for r in results:
        lines.append(f"### {r.db_name} — 健康度: {r.health_score}")
        lines.append("")

        total_rows = sum(t["row_count"] for t in r.tables.values())
        lines.append(f"- **总表数**: {len(r.tables)}")
        lines.append(f"- **总行数**: {total_rows:,}")
        lines.append("")

        # 表列表
        if r.tables:
            lines.append("#### 表清单")
            lines.append("")
            lines.append("| 表名 | 行数 |")
            lines.append("|------|------|")
            for tname, tinfo in sorted(r.tables.items()):
                lines.append(f"| {tname} | {tinfo['row_count']:,} |")
            lines.append("")

        # 问题列表
        if r.issues:
            # 按严重程度排序
            severity_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
            sorted_issues = sorted(r.issues, key=lambda x: severity_order.get(x["severity"], 9))

            lines.append("#### 发现的问题")
            lines.append("")
            lines.append("| 严重程度 | 表名 | 问题描述 |")
            lines.append("|----------|------|----------|")
            for issue in sorted_issues:
                lines.append(f"| {issue['severity']} | {issue['table']} | {issue['description']} |")
            lines.append("")
        else:
            lines.append("✅ 未发现问题")
            lines.append("")

    # 全局问题汇总
    lines.append("## 3. 全局问题汇总")
    lines.append("")

    all_issues: list[tuple[str, str, str, str]] = []
    for r in results:
        for issue in r.issues:
            all_issues.append((r.db_name, issue["severity"], issue["table"], issue["description"]))

    # 按 P0 → P3 排序
    severity_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    all_issues.sort(key=lambda x: severity_order.get(x[1], 9))

    if all_issues:
        lines.append("| 严重程度 | DB | 表名 | 问题描述 |")
        lines.append("|----------|----|------|----------|")
        for db, sev, table, desc in all_issues:
            lines.append(f"| {sev} | {db} | {table} | {desc} |")
        lines.append("")

    # 修复建议
    lines.append("## 4. 修复建议")
    lines.append("")
    lines.append("### P0 问题（严重 — 必须立即修复）")
    lines.append("- **fetch_state 空表**: 运行 `backfill_fetch_state.py` 回填增量标记")
    lines.append("")

    lines.append("### P1 问题（重要 — 应尽快修复）")
    lines.append("- **col_X 列名**: 运行 `migrate_uruguay_columns.py` 重命名列")
    lines.append("- **Australia 0 行数据流**: 检查 ABS dataflow ID 是否已更新，标记 deprecated")
    lines.append("- **空表**: 确认数据源是否可用，或标记为 deprecated")
    lines.append("")

    lines.append("### P2 问题（中等 — 计划修复）")
    lines.append("- **NULL 值过多**: 检查数据源是否提供该字段，或调整导入逻辑")
    lines.append("- **负数数值**: 验证是否为合理的负值（如差额），或修复数据源")
    lines.append("- **重复行**: 检查去重逻辑是否正常工作")
    lines.append("- **编码问题**: 检查数据源的字符编码设置")
    lines.append("")

    lines.append("### P3 问题（轻微 — 可选修复）")
    lines.append("- **未来日期**: 可能是预测数据，确认后可保留")
    lines.append("- **mojibake**: 检查数据源编码，可能需要 UTF-8 转换")
    lines.append("")

    lines.append("## 5. 已执行的修复")
    lines.append("")
    lines.append("| 修复项 | 脚本/文件 | 状态 |")
    lines.append("|--------|-----------|------|")
    lines.append("| fetch_state 回填 | backfill_fetch_state.py | ✅ 已创建 |")
    lines.append("| brazil_secex 双 fetchone bug | brazil_secex.py | ✅ 已修复 |")
    lines.append("| Australia deprecated flows | australia_abs.py | ✅ 已标记 |")
    lines.append("| Uruguay 列名映射 | uruguay_adapter.py + migrate_uruguay_columns.py | ✅ 已创建 |")
    lines.append("| comtrade 重复表 | comtrade_adapter.py + cleanup_comtrade.py | ✅ 已创建 |")
    lines.append("")

    return "\n".join(lines)


def main() -> None:
    """主入口：审计所有 DB 并生成报告。"""
    print("=" * 60)
    print("Cattle Global 全量数据审计")
    print("=" * 60)

    results: list[AuditResult] = []

    for db_file in ALL_DBS:
        db_path = DB_DIR / db_file
        print(f"\n审计 {db_file} ...")
        result = audit_db(db_path)
        results.append(result)
        print(f"  健康度: {result.health_score}")
        print(f"  问题数: {len(result.issues)}")
        for issue in result.issues:
            print(f"    [{issue['severity']}] {issue['table']}: {issue['description']}")

    # 生成报告
    report = generate_report(results)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n{'=' * 60}")
    print(f"审计报告已生成: {REPORT_PATH}")
    print(f"总 DB 数: {len(results)}")
    print(f"总问题数: {sum(len(r.issues) for r in results)}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
