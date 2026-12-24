"""Market Insight SQLite 仓储实现 —— 封装裸 SQL 查询为命名方法。"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class MarketInsightRepository:
    """封装对 market_insight.db 的只读查询。"""

    def __init__(self, db_path: Path | str):
        self._db_path = str(db_path)

    # ── model_performance_log 表 ──

    def get_latest_model_results(self) -> list[tuple[Any, ...]]:
        """返回每模型最新训练结果（含 JOIN MAX(id) 子查询）。"""
        with sqlite3.connect(self._db_path) as conn:
            return conn.execute(
                """SELECT m.model_key, m.backtest_mape, m.backtest_rmse,
                          m.data_points, m.run_at
                   FROM model_performance_log m
                   INNER JOIN (SELECT model_key, MAX(id) AS max_id
                               FROM model_performance_log GROUP BY model_key) latest
                   ON m.id = latest.max_id
                   ORDER BY m.backtest_mape"""
            ).fetchall()

    def get_training_progress(self, since_id: int = 0) -> tuple[int, int, list[tuple[str,]]]:
        """返回训练进度三元组：(max_id, new_count, recent_model_keys)。"""
        with sqlite3.connect(self._db_path) as conn:
            # MAX 聚合空集返回 None（row 存在但 row[0] 为 None），需防御
            row = conn.execute("SELECT MAX(id) FROM model_performance_log").fetchone()
            cur_max = int(row[0]) if row and row[0] is not None else 0
            row = conn.execute("SELECT COUNT(*) FROM model_performance_log WHERE id > ?", (since_id,)).fetchone()
            new_cnt = int(row[0]) if row and row[0] is not None else 0
            recent = conn.execute(
                "SELECT DISTINCT model_key FROM model_performance_log WHERE id > ?", (since_id,)
            ).fetchall()
        return cur_max, new_cnt, recent

    # ── market_import_monthly 表 ──

    def count_market_import_rows(self, timeout: float = 30) -> int:
        """返回 market_import_monthly 表的总行数。"""
        with sqlite3.connect(self._db_path, timeout=timeout) as conn:
            row = conn.execute("SELECT COUNT(*) FROM market_import_monthly").fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    def list_region_names(self, timeout: float = 10) -> list[tuple[str,]]:
        """返回 market_import_monthly 表中所有 DISTINCT region_name。"""
        with sqlite3.connect(self._db_path, timeout=timeout) as conn:
            return conn.execute(
                """SELECT DISTINCT region_name FROM market_import_monthly
                   WHERE region_name IS NOT NULL AND region_name != '合计'
                   ORDER BY region_name"""
            ).fetchall()
