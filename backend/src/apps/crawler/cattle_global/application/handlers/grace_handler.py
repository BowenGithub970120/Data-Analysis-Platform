"""GRACE Handler — 地下水储量数据查询。"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)


class GraceHandler:
    """GRACE 地下水数据查询处理器。"""

    def __init__(self, source_db_path: str) -> None:
        self._source_db_path = source_db_path

    def get_regions(self) -> list[str]:
        """获取已采集的牧区列表。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            cur = conn.execute("SELECT DISTINCT region FROM grace_tws ORDER BY region")
            result = [row[0] for row in cur.fetchall()]
            conn.close()
            return result
        except Exception as exc:
            logger.warning("GraceHandler.get_regions: %s", exc)
            return []

    def get_tws_series(
        self,
        region: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """查询 TWS 异常时序数据。

        Returns:
            {"success": True, "data": [...], "regions": [...], "total": int}
        """
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            query = "SELECT * FROM grace_tws WHERE 1=1"
            params: list[Any] = []

            if region:
                query += " AND region = ?"
                params.append(region)
            if start_date:
                query += " AND date >= ?"
                params.append(start_date)
            if end_date:
                query += " AND date <= ?"
                params.append(end_date)

            query += " ORDER BY date DESC, region"

            cur = conn.execute(query, params)
            rows = [dict(row) for row in cur.fetchall()]
            conn.close()

            return {
                "success": True,
                "data": rows,
                "regions": self.get_regions(),
                "total": len(rows),
            }

        except Exception as exc:
            logger.exception("GraceHandler.get_tws_series: %s", exc)
            return {"success": False, "data": [], "regions": [], "total": 0, "error": str(exc)}

    def get_tws_summary(self) -> dict[str, Any]:
        """获取 TWS 汇总统计（各牧区最新值 + 12月趋势）。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            cur = conn.execute("""
                SELECT
                    g.region,
                    g.date,
                    g.tws_anomaly_cm,
                    ROUND(AVG(g2.tws_anomaly_cm), 4) AS tws_12m_avg
                FROM grace_tws g
                LEFT JOIN grace_tws g2
                    ON g.region = g2.region
                    AND g2.date >= date(g.date, '-11 months')
                    AND g2.date <= g.date
                WHERE g.date = (SELECT MAX(date) FROM grace_tws WHERE region = g.region)
                GROUP BY g.region
                ORDER BY g.region
            """)
            rows = [dict(row) for row in cur.fetchall()]
            conn.close()

            return {
                "success": True,
                "data": rows,
                "total": len(rows),
            }

        except Exception as exc:
            logger.exception("GraceHandler.get_tws_summary: %s", exc)
            return {"success": False, "data": [], "total": 0, "error": str(exc)}

    def get_tws_trend(self, region: str, months: int = 60) -> dict[str, Any]:
        """计算 TWS 趋势（线性回归斜率）。

        正斜率 = 地下水恢复中，负斜率 = 地下水持续消耗。
        """
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            cur = conn.execute(
                """SELECT date, tws_anomaly_cm
                   FROM grace_tws
                   WHERE region = ?
                     AND date >= date('now', ?)
                   ORDER BY date""",
                (region, f"-{months} months"),
            )
            rows = cur.fetchall()
            conn.close()

            if len(rows) < 3:
                return {
                    "success": True,
                    "data": [],
                    "region": region,
                    "slope_cm_per_year": None,
                    "total": 0,
                }

            # 简单线性回归
            dates = list(range(len(rows)))
            values = [r["tws_anomaly_cm"] for r in rows if r["tws_anomaly_cm"] is not None]

            if len(values) < 3:
                return {"success": True, "data": [], "region": region, "slope_cm_per_year": None, "total": 0}

            n = len(values)
            x_mean = sum(dates[:n]) / n
            y_mean = sum(values) / n

            numerator = sum((dates[i] - x_mean) * (values[i] - y_mean) for i in range(n))
            denominator = sum((dates[i] - x_mean) ** 2 for i in range(n))

            slope_per_month = numerator / denominator if denominator != 0 else 0
            slope_per_year = round(slope_per_month * 12, 4)

            return {
                "success": True,
                "data": [dict(r) for r in rows],
                "region": region,
                "slope_cm_per_year": slope_per_year,
                "trend": "improving" if slope_per_year > 0.5 else "declining" if slope_per_year < -0.5 else "stable",
                "total": len(rows),
            }

        except Exception as exc:
            logger.exception("GraceHandler.get_tws_trend: %s", exc)
            return {
                "success": False,
                "data": [],
                "region": region,
                "slope_cm_per_year": None,
                "total": 0,
                "error": str(exc),
            }
