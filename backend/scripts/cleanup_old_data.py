"""
DB 残留清理脚本（T6）
=====================================

Usage:
    cd C:\\Users\\Scarcity\\Desktop\\Data-analysis
    python backend/scripts/cleanup_old_data.py

功能：
    1) 清理 crawl_logs 表中 status='error' 且 started_at < '2026-12-24' 的旧记录
       （即只保留最近 ~7 天的 error 日志，避免历史错误堆积）。
       started_at 为 ISO 字符串（'YYYY-MM-DD HH:MM:SS'），字典序比较等价于时间序。
    2) 若 monitor_enterprises_new 表存在，则 DROP 它（旧表残留：init_monitor_db
       已将其 RENAME 为 monitor_enterprises，_new 表为迁移中间产物）。
    3) 输出清理统计：删除了多少条旧 error log、是否删除了旧表。

注意：
    - 该脚本「只写文件、不自动执行」。请在备份数据库后手动运行。
    - 阈值 CUTOFF_DATE 可按 retention 需求调整（默认对齐任务约定的 '2026-12-24'）。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

# ─────────────────────────────────────────────
# 路径与常量
# ─────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # backend/scripts -> 项目根
DB_PATH = PROJECT_ROOT / "data" / "crawler" / "industry_news.db"

# 旧 error log 阈值：只保留 started_at >= 该日期的记录（默认对齐任务约定的近 7 天）
CUTOFF_DATE = "2026-12-24"

OLD_TABLE = "monitor_enterprises_new"


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    )
    return cur.fetchone() is not None


def main() -> int:
    if not DB_PATH.exists():
        print(f"[ERROR] 数据库不存在: {DB_PATH}")
        return 1

    print(f"[INFO] 连接数据库: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))

    # ── 1. 清理旧 error log ──
    if _table_exists(conn, "crawl_logs"):
        cur = conn.execute(
            "DELETE FROM crawl_logs WHERE status = 'error' AND started_at < ?",
            (CUTOFF_DATE,),
        )
        deleted_logs = cur.rowcount
        print(f"[INFO] 已删除 crawl_logs 中 status='error' 且 started_at < {CUTOFF_DATE} 的记录: {deleted_logs} 条")
    else:
        deleted_logs = 0
        print("[WARN] crawl_logs 表不存在，跳过 log 清理。")

    # ── 2. DROP 旧表 monitor_enterprises_new ──
    dropped_old_table = False
    if _table_exists(conn, OLD_TABLE):
        conn.execute(f"DROP TABLE {OLD_TABLE}")
        dropped_old_table = True
        print(f"[INFO] 已删除旧残留表: {OLD_TABLE}")
    else:
        print(f"[INFO] 表 {OLD_TABLE} 不存在，无需删除。")

    conn.commit()

    # ── 3. 输出统计 ──
    print("=" * 50)
    print("[RESULT] 清理完成")
    print(f"  删除旧 error log 条数: {deleted_logs}")
    print(f"  是否删除旧表 {OLD_TABLE}: {'是' if dropped_old_table else '否（不存在）'}")
    print("=" * 50)

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
