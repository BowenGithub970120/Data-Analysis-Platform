"""GEE NDVI Proxy Handler — 植被代理指数数据查询。

⚠️ 数据治理（2026-08-24）：表 gee_ndvi_proxy 内的 ndvi/evi/soil_moisture
为 NASA POWER 土壤湿度换算的代理值（非 MODIS 卫星实测），仅 temperature/
precipitation 为真实数据。API 保留但调用方须知晓代理性质。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)


class GeeNdviHandler:
    """GEE NDVI 数据查询处理器。

    通过 sqlite3 直连源 DB 查询植被指数数据。
    """

    def __init__(self, source_db_path: str) -> None:
        self._source_db_path = source_db_path

    def get_regions(self) -> list[str]:
        """获取已采集的牧区列表。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            cur = conn.execute("SELECT DISTINCT region FROM gee_ndvi_proxy ORDER BY region")
            result = [row[0] for row in cur.fetchall()]
            conn.close()
            return result
        except Exception as exc:
            logger.warning("GeeNdviHandler.get_regions: %s", exc)
            return []

    def get_ndvi_series(
        self,
        region: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """查询 NDVI 时序数据。

        Args:
            region: 牧区过滤（如 "brazil_cerrado"），不传返回全部
            start_date: 起始日期
            end_date: 结束日期

        Returns:
            {"success": True, "data": [...], "regions": [...], "total": int}
        """
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            query = "SELECT * FROM gee_ndvi_proxy WHERE 1=1"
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
            logger.exception("GeeNdviHandler.get_ndvi_series: %s", exc)
            return {"success": False, "data": [], "regions": [], "total": 0, "error": str(exc)}

    def get_ndvi_anomaly(
        self,
        region: str | None = None,
        months: int = 12,
    ) -> dict[str, Any]:
        """查询 NDVI 距平数据（最近 N 个月）。

        Args:
            region: 牧区过滤
            months: 最近月份数

        Returns:
            {"success": True, "data": [{"region": str, "date": str, "ndvi": float, "ndvi_anomaly": float}], ...}
        """
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            query = """
                SELECT region, date, ndvi, ndvi_anomaly
                FROM gee_ndvi_proxy
                WHERE ndvi_anomaly IS NOT NULL
                  AND date >= date('now', ?)
            """
            params: list[Any] = [f"-{months} months"]

            if region:
                query += " AND region = ?"
                params.append(region)

            query += " ORDER BY date DESC, region"

            cur = conn.execute(query, params)
            rows = [dict(row) for row in cur.fetchall()]
            conn.close()

            return {
                "success": True,
                "data": rows,
                "total": len(rows),
            }

        except Exception as exc:
            logger.exception("GeeNdviHandler.get_ndvi_anomaly: %s", exc)
            return {"success": False, "data": [], "total": 0, "error": str(exc)}

    def get_ndvi_summary(self) -> dict[str, Any]:
        """获取 NDVI 汇总统计（各牧区最新值 + 趋势）。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            # 各牧区最新 NDVI + 30 日均值
            cur = conn.execute(
                """
                SELECT
                    region,
                    date,
                    ndvi,
                    ndvi_anomaly,
                    soil_moisture,
                    ROUND(AVG(ndvi) OVER (
                        PARTITION BY region
                        ORDER BY date
                        ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
                    ), 4) AS ndvi_30d_avg
                FROM gee_ndvi_proxy
                WHERE date = (SELECT MAX(date) FROM gee_ndvi_proxy WHERE region = g.region)
                ORDER BY region
            """.replace("g.region", "gee_ndvi_proxy.region")
            )
            rows = [dict(row) for row in cur.fetchall()]
            conn.close()

            return {
                "success": True,
                "data": rows,
                "total": len(rows),
            }

        except Exception as exc:
            logger.exception("GeeNdviHandler.get_ndvi_summary: %s", exc)
            return {"success": False, "data": [], "total": 0, "error": str(exc)}
