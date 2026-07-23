"""WASDE Handler — 封装 USDA WASDE 供需报告数据查询。"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)


class WasdeHandler:
    """WASDE 数据查询处理器。

    通过 sqlite3 直连源 DB 查询 WASDE 数据。
    """

    def __init__(self, source_db_path: str) -> None:
        self._source_db_path = source_db_path
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        """确保 wasde_data 表存在（兼容采集器未运行过的场景）。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS wasde_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    commodity TEXT NOT NULL,
                    region TEXT NOT NULL DEFAULT 'World',
                    metric TEXT NOT NULL,
                    value REAL,
                    unit TEXT,
                    UNIQUE(date, commodity, region, metric)
                )
            """)
            conn.commit()
            conn.close()
        except Exception as exc:
            logger.warning("WasdeHandler._ensure_tables: %s", exc)

    def get_commodities(self) -> list[str]:
        """获取已采集的品种列表。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            cur = conn.execute("SELECT DISTINCT commodity FROM wasde_data ORDER BY commodity")
            result = [row[0] for row in cur.fetchall()]
            conn.close()
            return result
        except Exception as exc:
            logger.warning("WasdeHandler.get_commodities: %s", exc)
            return []

    def get_metrics(self, commodity: str) -> list[str]:
        """获取指定品种的指标列表。"""
        try:
            conn = sqlite3.connect(self._source_db_path)
            cur = conn.execute(
                "SELECT DISTINCT metric FROM wasde_data WHERE commodity=? ORDER BY metric",
                (commodity,),
            )
            result = [row[0] for row in cur.fetchall()]
            conn.close()
            return result
        except Exception as exc:
            logger.warning("WasdeHandler.get_metrics: %s", exc)
            return []

    def get_wasde_data(
        self,
        commodity: str | None = None,
        metric: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """查询 WASDE 供需数据。

        Args:
            commodity: 品种过滤（如 "Corn", "Soybeans"），不传返回全部
            metric: 指标过滤（如 "Production", "Ending Stocks"）
            start_date: 起始日期（YYYY-MM-DD）
            end_date: 结束日期（YYYY-MM-DD）

        Returns:
            {"success": True, "data": [...], "commodities": [...], "metrics": [...], "total": int}
        """
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            query = "SELECT date, commodity, region, metric, value, unit FROM wasde_data WHERE 1=1"
            params: list[Any] = []

            if commodity:
                query += " AND commodity = ?"
                params.append(commodity)
            if metric:
                query += " AND metric = ?"
                params.append(metric)
            if start_date:
                query += " AND date >= ?"
                params.append(start_date)
            if end_date:
                query += " AND date <= ?"
                params.append(end_date)

            query += " ORDER BY date DESC, commodity, metric"

            cur = conn.execute(query, params)
            rows = [dict(row) for row in cur.fetchall()]
            conn.close()

            # 获取可用的品种和指标列表
            all_commodities = self.get_commodities()
            all_metrics = self.get_metrics(commodity) if commodity else []

            return {
                "success": True,
                "data": rows,
                "commodities": all_commodities,
                "metrics": all_metrics,
                "total": len(rows),
            }

        except Exception as exc:
            logger.exception("WasdeHandler.get_wasde_data: %s", exc)
            return {"success": False, "data": [], "commodities": [], "metrics": [], "total": 0, "error": str(exc)}

    def get_stock_to_use(self, commodity: str) -> dict[str, Any]:
        """计算库存消费比（Stock-to-Use Ratio）。

        库存消费比 = Ending Stocks / Domestic Consumption
        是衡量供需紧张程度的核心指标。

        Args:
            commodity: 品种名称（如 "Corn", "Soybeans"）

        Returns:
            {"success": True, "data": [{"date": str, "ending_stocks": float, "consumption": float, "ratio": float}]}
        """
        try:
            conn = sqlite3.connect(self._source_db_path)
            conn.row_factory = sqlite3.Row

            # 获取 Ending Stocks (全球总计)
            cur_stocks = conn.execute(
                "SELECT date, value FROM wasde_data WHERE commodity=? AND metric='Ending Stocks' AND region='World' ORDER BY date",
                (commodity,),
            )
            stocks = {row["date"]: row["value"] for row in cur_stocks.fetchall()}

            # 获取 Domestic Consumption (全球总计)
            cur_cons = conn.execute(
                "SELECT date, value FROM wasde_data WHERE commodity=? AND metric='Domestic Consumption' AND region='World' ORDER BY date",
                (commodity,),
            )
            cons = {row["date"]: row["value"] for row in cur_cons.fetchall()}

            conn.close()

            # 计算库存消费比
            result = []
            for date in sorted(set(stocks.keys()) & set(cons.keys())):
                s = stocks[date]
                c = cons[date]
                if s is not None and c is not None and c > 0:
                    ratio = s / c
                else:
                    ratio = None

                result.append(
                    {
                        "date": date,
                        "ending_stocks": s,
                        "consumption": c,
                        "ratio": ratio,
                    }
                )

            return {"success": True, "data": result, "commodity": commodity, "total": len(result)}

        except Exception as exc:
            logger.exception("WasdeHandler.get_stock_to_use: %s", exc)
            return {"success": False, "data": [], "commodity": commodity, "total": 0, "error": str(exc)}
