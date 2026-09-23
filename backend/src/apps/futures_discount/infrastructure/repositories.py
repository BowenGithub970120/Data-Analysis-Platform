"""期货折价现货模型 - 数据仓库实现"""

from __future__ import annotations

import logging
from typing import Any

from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.core.helpers import get_sqlite_connection

from ..domain.entities import CalculationParams
from ..domain.interfaces import IFuturesDiscountRepository

logger = logging.getLogger(__name__)

# 市场数据 SQLite 数据库路径
MARKET_PRICES_DB = get_db_path("market_prices.db")


def _calc_percentile(values: list[float], pct: float) -> float:
    """计算百分位数（线性插值）

    Args:
        values: 排序后的数值列表
        pct: 百分位值，如 50 表示中位数
    """
    if not values:
        return 0.0
    n = len(values)
    if n == 1:
        return values[0]
    k = (pct / 100.0) * (n - 1)
    f = int(k)
    c = k - f
    if f + 1 < n:
        return values[f] + c * (values[f + 1] - values[f])
    return values[f]


class FuturesDiscountRepository(IFuturesDiscountRepository):
    """数据仓库实现：从必孚/牧集 SQLite 和系统数据库读取数据"""

    # ── 产地 / 部位查询 ──

    def get_data_sources(self, supply_type: str) -> list[str]:
        """获取指定供货类型的数据来源列表（仅牛产品）"""
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "综合价格数据")
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT DISTINCT pr.data_source
                FROM prices p
                JOIN products pr ON p.sku_code = pr.sku_code
                WHERE p.supply_type = ? AND pr.product_category = '牛产品'
                  AND pr.data_source IS NOT NULL AND pr.data_source != ''
                ORDER BY pr.data_source
                """,
                (supply_type,),
            )
            rows = cursor.fetchall()
            conn.close()
            return [r[0] for r in rows]
        except Exception as _exc:
            logger.exception("获取数据来源列表失败")
            return []

    def get_origins(self, supply_type: str, data_sources: list[str] | None = None) -> list[str]:
        """获取指定供货类型的产地列表（仅牛产品）"""
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "综合价格数据")
            cursor = conn.cursor()

            query = """
                SELECT DISTINCT pr.origin
                FROM prices p
                JOIN products pr ON p.sku_code = pr.sku_code
                WHERE p.supply_type = ? AND pr.product_category = '牛产品'
                  AND pr.origin IS NOT NULL AND pr.origin != ''
            """
            params: list[Any] = [supply_type]

            if data_sources:
                placeholders = ",".join(["?"] * len(data_sources))
                query += f" AND pr.data_source IN ({placeholders})"
                params.extend(data_sources)

            query += " ORDER BY pr.origin"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [r[0] for r in rows]
        except Exception as _exc:
            logger.exception("获取产地列表失败")
            return []

    def get_parts(self, supply_type: str, origin: str, data_sources: list[str] | None = None) -> list[str]:
        """获取指定产地+供货类型的部位列表（仅牛产品）"""
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "综合价格数据")
            cursor = conn.cursor()

            query = """
                SELECT DISTINCT pr.product_name
                FROM prices p
                JOIN products pr ON p.sku_code = pr.sku_code
                WHERE p.supply_type = ? AND pr.origin = ? AND pr.product_category = '牛产品'
                  AND pr.product_name IS NOT NULL AND pr.product_name != ''
            """
            params: list[Any] = [supply_type, origin]

            if data_sources:
                placeholders = ",".join(["?"] * len(data_sources))
                query += f" AND pr.data_source IN ({placeholders})"
                params.extend(data_sources)

            query += " ORDER BY pr.product_name"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [r[0] for r in rows]
        except Exception as _exc:
            logger.exception("获取部位列表失败")
            return []

    def get_factory_codes(
        self,
        supply_type: str,
        origin: str,
        part: str,
        data_sources: list[str] | None = None,
    ) -> list[str]:
        """获取指定产地(+部位)+供货类型的厂号列表（仅牛产品）。

        筛选顺序：产地 → 厂号 → 部位。厂号只依赖产地（+供货类型/数据来源），
        不依赖部位；当 part 为空时忽略 product_name 条件，返回该产地全部厂号。
        """
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "综合价格数据")
            cursor = conn.cursor()

            query = """
                SELECT DISTINCT p.factory_code
                FROM prices p
                JOIN products pr ON p.sku_code = pr.sku_code
                WHERE p.supply_type = ? AND pr.origin = ?
                  AND pr.product_category = '牛产品'
                  AND p.factory_code IS NOT NULL AND p.factory_code != ''
            """
            params: list[Any] = [supply_type, origin]

            if part:
                query += " AND pr.product_name = ?"
                params.append(part)

            if data_sources:
                placeholders = ",".join(["?"] * len(data_sources))
                query += f" AND pr.data_source IN ({placeholders})"
                params.extend(data_sources)

            query += " ORDER BY p.factory_code"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [r[0] for r in rows]
        except Exception as _exc:
            logger.exception("获取厂号列表失败")
            return []

    # ── 市场数据查询（百分位取价） ──

    def get_futures_prices(
        self,
        origin: str,
        part: str,
        percentile: float,
        start_date: str,
        end_date: str,
        data_sources: list[str] | None = None,
    ) -> dict[str, float]:
        """获取期货价格（按日期分组后取指定百分位）"""
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "综合价格数据")
            cursor = conn.cursor()

            query = """
                SELECT DATE(p.date) as dt, CAST(p.price as REAL)
                FROM prices p
                JOIN products pr ON p.sku_code = pr.sku_code
                WHERE pr.origin = ? AND pr.product_name = ? AND p.supply_type = '期货'
                  AND DATE(p.date) BETWEEN ? AND ?
            """
            params: list[Any] = [origin, part, start_date, end_date]

            if data_sources:
                placeholders = ",".join(["?"] * len(data_sources))
                query += f" AND pr.data_source IN ({placeholders})"
                params.extend(data_sources)

            query += " ORDER BY dt"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()

            # 按日期分组
            groups: dict[str, list[float]] = {}
            for row in rows:
                dt = str(row[0])
                val = row[1]
                if val is not None:
                    groups.setdefault(dt, []).append(float(val))

            # 每组排序后取百分位
            return {dt: round(_calc_percentile(sorted(vals), percentile), 2) for dt, vals in groups.items()}
        except Exception as _exc:
            logger.exception("获取期货价格失败")
            return {}

    def get_spot_prices(
        self,
        origin: str,
        part: str,
        percentile: float,
        start_date: str,
        end_date: str,
        data_sources: list[str] | None = None,
        factory_code: str | None = None,
    ) -> dict[str, float]:
        """获取现货价格（按日期分组后取指定百分位，两源取并集）"""
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "综合价格数据")
            cursor = conn.cursor()

            query = """
                SELECT DATE(p.date) as dt, CAST(p.price as REAL)
                FROM prices p
                JOIN products pr ON p.sku_code = pr.sku_code
                WHERE pr.origin = ? AND pr.product_name = ? AND p.supply_type = '现货'
                  AND pr.product_category = '牛产品'
                  AND DATE(p.date) BETWEEN ? AND ?
            """
            params: list[Any] = [origin, part, start_date, end_date]

            if data_sources:
                placeholders = ",".join(["?"] * len(data_sources))
                query += f" AND pr.data_source IN ({placeholders})"
                params.extend(data_sources)

            if factory_code:
                query += " AND p.factory_code = ?"
                params.append(factory_code)

            query += " ORDER BY dt"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()

            all_groups: dict[str, list[float]] = {}
            for row in rows:
                dt = str(row[0])
                val = row[1]
                if val is not None:
                    all_groups.setdefault(dt, []).append(float(val))

            # 每组排序后取百分位
            return {dt: round(_calc_percentile(sorted(vals), percentile), 2) for dt, vals in all_groups.items()}
        except Exception as _exc:
            logger.exception("获取现货价格失败")
            return {}

    # ── 汇率：从牧集宏观数据表读取 "美元兑中国人民币汇率" ──

    def get_exchange_rates(self, start_date: str, end_date: str) -> dict[str, float]:
        """按日期范围获取美元兑人民币汇率，从牧集宏观数据"""
        try:
            conn = get_sqlite_connection(MARKET_PRICES_DB, "牧集宏观数据")
            cursor = conn.cursor()
            # 匹配因子名称 "美元兑中国人民币汇率"
            cursor.execute(
                """
                SELECT date, metric_value
                FROM mooket_macro_data
                WHERE (factor_name LIKE '%美元%人民币%汇率%' OR factor_name LIKE '%USDCNY%')
                   AND date BETWEEN ? AND ?
                ORDER BY date
                """,
                (start_date, end_date),
            )
            rows = cursor.fetchall()
            conn.close()
            result: dict[str, float] = {}
            for row in rows:
                dt = str(row[0])
                val = row[1]
                if val is not None and val > 0:
                    result[dt] = float(val)
            return result
        except Exception as _exc:
            logger.exception("从牧集宏观数据获取汇率失败")
            return {}

    # ── 简化：不再需要手动上传管理汇率，全部取自牧集 ──

    def upload_exchange_rates(self, records: list[dict[str, Any]]) -> int:
        """不再需要手动上传"""
        return 0

    def get_latest_exchange_rates(self, limit: int = 10) -> list[dict[str, Any]]:
        """不再需要手动管理"""
        return []

    def get_all_exchange_rates(self, page: int, page_size: int) -> tuple[list[dict[str, Any]], int]:
        """不再需要手动管理"""
        return [], 0

    def add_exchange_rate(self, record: dict[str, Any]) -> dict[str, Any]:
        """不再需要手动管理"""
        return {}

    def update_exchange_rate(self, record_id: int, rate: float) -> dict[str, Any]:
        """不再需要手动管理"""
        return {}

    def delete_exchange_rate(self, record_id: int) -> bool:
        """不再需要手动管理"""
        return False

    def save_user_config(self, user_id: str, config: CalculationParams) -> None:
        """保存用户参数配置 — 由前端 localStorage 实现"""
        pass

    def load_user_config(self, user_id: str) -> CalculationParams | None:
        """加载用户参数配置 — 由前端 localStorage 实现"""
        return None
