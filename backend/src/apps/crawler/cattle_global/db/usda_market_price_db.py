"""USDA 市场价格数据库操作层。

使用 sqlite3 直连 cattle_usa.db，从 usda_lmprs_prices 表查询价格数据，
并通过 exchange_rate 表进行 $/cwt → 元/kg 的单位转换。

关键方法：
- get_prices(start_year, end_year, report_types) — 按年份 + 报告类型过滤
- get_available_years() — 返回有数据的年份列表
- get_report_types() — 返回可用的 report_type 列表
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

# ━━━ 数据库路径 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DB_PATH: Path = settings.DB_PATH_USA


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期，调用方负责关闭）。"""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


# ━━━ 汇率获取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _get_exchange_rate(conn: sqlite3.Connection, year: int) -> float:
    """从 exchange_rate 表获取指定年份的 USD→CNY 汇率。

    Args:
        conn: SQLite 连接
        year: 年份

    Returns:
        汇率值（默认 6.5 兜底）
    """
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT rate FROM exchange_rate WHERE year = ? LIMIT 1",
            (year,),
        )
        row = cur.fetchone()
        if row and row[0]:
            return float(row[0])
    except sqlite3.OperationalError:
        pass  # 表可能不存在
    return 6.5  # 默认汇率兜底


# ━━━ 单位转换 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# $/cwt → 元/kg: 1 cwt = 45.3592 kg
_CWT_TO_KG: float = 45.3592


def _convert_to_yuan_per_kg(price_dollars_per_cwt: float, rate: float) -> float:
    """将 $/cwt 价格转换为 元/kg。

    Args:
        price_dollars_per_cwt: 美元/英担价格
        rate: USD→CNY 汇率

    Returns:
        元/kg 价格
    """
    return price_dollars_per_cwt * rate / _CWT_TO_KG


# ━━━ 主类 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class USDAMarketPriceDB:
    """USDA 市场价格数据库操作类。

    使用 sqlite3 直连 cattle_usa.db，查询 usda_lmprs_prices 表。
    """

    def __init__(self, db_path: Path | None = None) -> None:
        """初始化数据库操作实例。

        Args:
            db_path: 数据库路径，None 时使用 settings.DB_PATH_USA
        """
        self._db_path = db_path or DB_PATH

    # ━━━ 查询方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_prices(
        self,
        start_year: int,
        end_year: int,
        report_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """查询指定年份范围内的 USDA 市场价格数据。

        按 report_type + report_begin_date 聚合，自动进行 $/cwt → 元/kg 转换。

        Args:
            start_year: 起始年份（含）
            end_year: 结束年份（含）
            report_types: 可选，按 report_type 过滤；None 表示返回全部

        Returns:
            [
                {
                    "report_type": "Slaughter Steers",
                    "report_begin_date": "2024-01-01",
                    "report_end_date": "2024-01-07",
                    "price_dollars_per_cwt": 178.50,
                    "price_yuan_per_kg": 25.60,
                },
                ...
            ]
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()

            where_clauses: list[str] = ["strftime('%Y', report_begin_date) BETWEEN ? AND ?"]
            params: list[Any] = [str(start_year), str(end_year)]

            if report_types:
                placeholders = ", ".join(["?"] * len(report_types))
                where_clauses.append(f"report_type IN ({placeholders})")
                params.extend(report_types)

            where_sql = " AND ".join(where_clauses)

            cur.execute(
                f"""
                SELECT
                    report_type,
                    report_begin_date,
                    report_end_date,
                    price_dollars_per_cwt,
                    strftime('%Y', report_begin_date) AS report_year
                FROM usda_lmprs_prices
                WHERE {where_sql}
                ORDER BY report_type, report_begin_date
                """,
                params,
            )
            rows = cur.fetchall()

            # 批量预加载汇率到字典，避免循环内 N+1 查询
            year_rates: dict[int, float] = {}
            try:
                rate_cur = conn.cursor()
                rate_cur.execute("SELECT year, rate FROM exchange_rate")
                for rate_row in rate_cur.fetchall():
                    if rate_row["year"] is not None:
                        year_rates[int(rate_row["year"])] = float(rate_row["rate"] or 6.5)
            except sqlite3.OperationalError:
                pass  # 表可能不存在，使用默认值

            results: list[dict[str, Any]] = []
            for row in rows:
                year = int(row["report_year"])
                rate = year_rates.get(year, 6.5)  # 从字典查汇率，默认 6.5
                dollars = float(row["price_dollars_per_cwt"] or 0)
                yuan_per_kg = round(_convert_to_yuan_per_kg(dollars, rate), 4)

                results.append(
                    {
                        "report_type": row["report_type"],
                        "report_begin_date": row["report_begin_date"],
                        "report_end_date": row["report_end_date"],
                        "price_dollars_per_cwt": dollars,
                        "price_yuan_per_kg": yuan_per_kg,
                    }
                )

            return results

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query usda_lmprs_prices: %s", exc)
            return []
        finally:
            conn.close()

    def get_available_years(self) -> list[int]:
        """返回 usda_lmprs_prices 表中有数据的所有年份（升序）。

        Returns:
            年份列表，如 [2010, 2011, ..., 2024]
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT DISTINCT strftime('%Y', report_begin_date) AS yr
                FROM usda_lmprs_prices
                WHERE report_begin_date IS NOT NULL
                ORDER BY yr
                """
            )
            return [int(row["yr"]) for row in cur.fetchall()]
        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query available years: %s", exc)
            return []
        finally:
            conn.close()

    def get_report_types(self) -> list[str]:
        """返回 usda_lmprs_prices 表中所有可用的 report_type（去重、排序）。

        Returns:
            report_type 列表
        """
        conn = _get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT DISTINCT report_type
                FROM usda_lmprs_prices
                WHERE report_type IS NOT NULL
                ORDER BY report_type
                """
            )
            return [row["report_type"] for row in cur.fetchall()]
        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query report types: %s", exc)
            return []
        finally:
            conn.close()
