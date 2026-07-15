"""MARS 市场数据库操作层。

使用 sqlite3 直连 cattle_usa.db，从 6 张 mars_* 表查询 USDA AMS MARS API 数据。

关键方法：
- get_boxed_beef(start, end) — 箱装牛肉分割肉价格
- get_feeder_cattle(start, end, weight_class) — 育肥牛拍卖价格
- get_hay_prices(start, end, hay_type) — 干草价格
- get_weekly_slaughter(start, end) — 周度屠宰
- get_packer_margins(start, end) — 包装厂利润
- get_feedlot_cost(start, end) — 育肥成本
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from backend.core.config import settings

logger = logging.getLogger(__name__)

# ━━━ 数据库路径 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DB_PATH: Path = settings.DB_PATH_MARS


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期，调用方负责关闭）。"""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


# ━━━ 主类 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class MarsMarketDB:
    """MARS 市场数据库操作类。

    使用 sqlite3 直连 cattle_usa.db，查询 6 张 mars_* 表。
    """

    def __init__(self, db_path: Path | None = None) -> None:
        """初始化数据库操作实例。

        Args:
            db_path: 数据库路径，None 时使用 settings.DB_PATH_MARS
        """
        self._db_path = db_path or DB_PATH

    # ━━━ 箱装牛肉分割肉价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_boxed_beef(
        self,
        start: str | None = None,
        end: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询箱装牛肉分割肉价格（mars_boxed_beef 表）。"""
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = []
            params: list[Any] = []

            if start:
                where_clauses.append("report_date >= ?")
                params.append(start)
            if end:
                where_clauses.append("report_date <= ?")
                params.append(end)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    report_date,
                    cutout_name,
                    cutout_type,
                    price_type,
                    price_dollars_per_cwt,
                    load_count,
                    change_prev_day,
                    change_week_ago,
                    change_year_ago
                FROM mars_boxed_beef
                WHERE {where_sql}
                ORDER BY report_date, cutout_name
                """,
                params,
            )
            rows = cur.fetchall()

            results: list[dict[str, Any]] = []
            for row in rows:
                results.append(
                    {
                        "report_date": row["report_date"],
                        "cutout_name": row["cutout_name"],
                        "cutout_type": row["cutout_type"] or "",
                        "price_type": row["price_type"] or "cutout_value",
                        "price_dollars_per_cwt": float(row["price_dollars_per_cwt"] or 0),
                        "load_count": int(row["load_count"] or 0),
                        "change_prev_day": float(row["change_prev_day"] or 0)
                        if row["change_prev_day"] is not None
                        else None,
                        "change_week_ago": float(row["change_week_ago"] or 0)
                        if row["change_week_ago"] is not None
                        else None,
                        "change_year_ago": float(row["change_year_ago"] or 0)
                        if row["change_year_ago"] is not None
                        else None,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query mars_boxed_beef: %s", exc)
            return []
        finally:
            conn.close()

    # ━━━ 育肥牛拍卖价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_feeder_cattle(
        self,
        start: str | None = None,
        end: str | None = None,
        weight_class: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询育肥牛拍卖价格（mars_feeder_cattle 表）。"""
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = []
            params: list[Any] = []

            if start:
                where_clauses.append("report_date >= ?")
                params.append(start)
            if end:
                where_clauses.append("report_date <= ?")
                params.append(end)
            if weight_class:
                where_clauses.append("weight_class = ?")
                params.append(weight_class)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    report_date,
                    state,
                    weight_class,
                    price_type,
                    price_dollars_per_cwt,
                    head_count,
                    change_prev_week,
                    change_week_ago,
                    change_year_ago
                FROM mars_feeder_cattle
                WHERE {where_sql}
                ORDER BY report_date, weight_class, state
                """,
                params,
            )
            rows = cur.fetchall()

            results: list[dict[str, Any]] = []
            for row in rows:
                results.append(
                    {
                        "report_date": row["report_date"],
                        "state": row["state"] or "",
                        "weight_class": row["weight_class"],
                        "price_type": row["price_type"] or "weighted_avg",
                        "price_dollars_per_cwt": float(row["price_dollars_per_cwt"] or 0),
                        "head_count": int(row["head_count"] or 0),
                        "change_prev_week": float(row["change_prev_week"] or 0)
                        if row["change_prev_week"] is not None
                        else None,
                        "change_week_ago": float(row["change_week_ago"] or 0)
                        if row["change_week_ago"] is not None
                        else None,
                        "change_year_ago": float(row["change_year_ago"] or 0)
                        if row["change_year_ago"] is not None
                        else None,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query mars_feeder_cattle: %s", exc)
            return []
        finally:
            conn.close()

    # ━━━ 干草价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_hay_prices(
        self,
        start: str | None = None,
        end: str | None = None,
        hay_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询干草价格（mars_hay_prices 表）。

        Args:
            start: 起始日期（YYYY-MM-DD），None 表示不限制
            end: 结束日期（YYYY-MM-DD），None 表示不限制
            hay_type: 可选干草类型过滤（如 "Alfalfa"），None 返回全部

        Returns:
            [
                {
                    "report_date": "2024-01-05",
                    "hay_type": "Alfalfa",
                    "hay_class": "Premium",
                    "region": "Midwest",
                    "price_dollars_per_ton": 210.00,
                    "change_prev_week": -5.00,
                    "change_prev_year": 15.00,
                },
                ...
            ]
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = []
            params: list[Any] = []

            if start:
                where_clauses.append("report_date >= ?")
                params.append(start)
            if end:
                where_clauses.append("report_date <= ?")
                params.append(end)
            if hay_type:
                where_clauses.append("hay_type = ?")
                params.append(hay_type)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    report_date,
                    hay_type,
                    hay_class,
                    region,
                    price_dollars_per_ton,
                    change_prev_week,
                    change_prev_year
                FROM mars_hay_prices
                WHERE {where_sql}
                ORDER BY report_date, hay_type, hay_class, region
                """,
                params,
            )
            rows = cur.fetchall()

            results: list[dict[str, Any]] = []
            for row in rows:
                results.append(
                    {
                        "report_date": row["report_date"],
                        "hay_type": row["hay_type"] or "",
                        "hay_class": row["hay_class"] or "",
                        "region": row["region"] or "",
                        "price_dollars_per_ton": float(row["price_dollars_per_ton"] or 0),
                        "change_prev_week": float(row["change_prev_week"] or 0)
                        if row["change_prev_week"] is not None
                        else None,
                        "change_prev_year": float(row["change_prev_year"] or 0)
                        if row["change_prev_year"] is not None
                        else None,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query mars_hay_prices: %s", exc)
            return []
        finally:
            conn.close()

    # ━━━ 周度屠宰 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_weekly_slaughter(
        self,
        start: str | None = None,
        end: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询周度屠宰数据（mars_weekly_slaughter 表）。

        Args:
            start: 起始日期（YYYY-MM-DD），None 表示不限制
            end: 结束日期（YYYY-MM-DD），None 表示不限制

        Returns:
            [
                {
                    "report_date": "2024-01-06",
                    "species": "Cattle",
                    "category": "Steers",
                    "head_count": 450000,
                    "change_prev_week": 5000,
                    "change_prev_year": -12000,
                },
                ...
            ]
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = []
            params: list[Any] = []

            if start:
                where_clauses.append("report_date >= ?")
                params.append(start)
            if end:
                where_clauses.append("report_date <= ?")
                params.append(end)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    report_date,
                    species,
                    category,
                    head_count,
                    change_prev_week,
                    change_prev_year
                FROM mars_weekly_slaughter
                WHERE {where_sql}
                ORDER BY report_date, species, category
                """,
                params,
            )
            rows = cur.fetchall()

            results: list[dict[str, Any]] = []
            for row in rows:
                results.append(
                    {
                        "report_date": row["report_date"],
                        "species": row["species"] or "Cattle",
                        "category": row["category"] or "",
                        "head_count": int(row["head_count"] or 0),
                        "change_prev_week": float(row["change_prev_week"] or 0)
                        if row["change_prev_week"] is not None
                        else None,
                        "change_prev_year": float(row["change_prev_year"] or 0)
                        if row["change_prev_year"] is not None
                        else None,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query mars_weekly_slaughter: %s", exc)
            return []
        finally:
            conn.close()

    # ━━━ 包装厂利润 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_packer_margins(
        self,
        start: str | None = None,
        end: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询包装厂利润数据（mars_packer_margins 表）。

        Args:
            start: 起始日期（YYYY-MM-DD），None 表示不限制
            end: 结束日期（YYYY-MM-DD），None 表示不限制

        Returns:
            [
                {
                    "report_date": "2024-01-05",
                    "margin_type": "Live-to-Cutout",
                    "price_dollars_per_head": 125.50,
                    "change_prev_week": 10.25,
                    "change_prev_year": -5.00,
                },
                ...
            ]
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = []
            params: list[Any] = []

            if start:
                where_clauses.append("report_date >= ?")
                params.append(start)
            if end:
                where_clauses.append("report_date <= ?")
                params.append(end)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    report_date,
                    margin_type,
                    price_dollars_per_head,
                    change_prev_week,
                    change_prev_year
                FROM mars_packer_margins
                WHERE {where_sql}
                ORDER BY report_date, margin_type
                """,
                params,
            )
            rows = cur.fetchall()

            results: list[dict[str, Any]] = []
            for row in rows:
                results.append(
                    {
                        "report_date": row["report_date"],
                        "margin_type": row["margin_type"] or "",
                        "price_dollars_per_head": float(row["price_dollars_per_head"] or 0),
                        "change_prev_week": float(row["change_prev_week"] or 0)
                        if row["change_prev_week"] is not None
                        else None,
                        "change_prev_year": float(row["change_prev_year"] or 0)
                        if row["change_prev_year"] is not None
                        else None,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query mars_packer_margins: %s", exc)
            return []
        finally:
            conn.close()

    # ━━━ 育肥成本 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_feedlot_cost(
        self,
        start: str | None = None,
        end: str | None = None,
    ) -> list[dict[str, Any]]:
        """查询育肥成本数据（mars_feedlot_cost 表）。

        Args:
            start: 起始日期（YYYY-MM-DD），None 表示不限制
            end: 结束日期（YYYY-MM-DD），None 表示不限制

        Returns:
            [
                {
                    "report_date": "2024-01-05",
                    "cost_type": "Total Cost of Gain",
                    "cost_category": "Feed",
                    "cost_dollars_per_head": 450.00,
                    "cost_dollars_per_cwt": 85.50,
                    "change_prev_week": 2.00,
                    "change_prev_year": 12.00,
                },
                ...
            ]
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = []
            params: list[Any] = []

            if start:
                where_clauses.append("report_date >= ?")
                params.append(start)
            if end:
                where_clauses.append("report_date <= ?")
                params.append(end)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    report_date,
                    cost_type,
                    cost_category,
                    cost_dollars_per_head,
                    cost_dollars_per_cwt,
                    change_prev_week,
                    change_prev_year
                FROM mars_feedlot_cost
                WHERE {where_sql}
                ORDER BY report_date, cost_type, cost_category
                """,
                params,
            )
            rows = cur.fetchall()

            results: list[dict[str, Any]] = []
            for row in rows:
                results.append(
                    {
                        "report_date": row["report_date"],
                        "cost_type": row["cost_type"] or "",
                        "cost_category": row["cost_category"] or "",
                        "cost_dollars_per_head": float(row["cost_dollars_per_head"] or 0),
                        "cost_dollars_per_cwt": float(row["cost_dollars_per_cwt"] or 0),
                        "change_prev_week": float(row["change_prev_week"] or 0)
                        if row["change_prev_week"] is not None
                        else None,
                        "change_prev_year": float(row["change_prev_year"] or 0)
                        if row["change_prev_year"] is not None
                        else None,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query mars_feedlot_cost: %s", exc)
            return []
        finally:
            conn.close()
