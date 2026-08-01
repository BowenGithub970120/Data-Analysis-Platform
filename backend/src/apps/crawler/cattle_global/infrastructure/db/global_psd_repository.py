"""全球 PS&D 仓储层。

职责:
- 原始 PS&D 数据的 upsert / 查询
- 拉取日志的写入 / 查询
- 10 国（非中国）/ 2 商品的元数据查询

不负责:
- API 调用(由 puller.py 负责)
- 派生指标计算(由前端 calculator 负责)
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from .global_psd_db import get_connection, init_schema

logger = logging.getLogger(__name__)


class GlobalPsdRepository:
    """全球 PS&D 仓储。

    所有方法都是 stateless,每次调用都新建短生命周期连接。
    适合 admin API / 拉取任务这种低频场景。
    """

    def __init__(self) -> None:
        self._initialized = False

    def _ensure_init(self) -> None:
        """首次访问时初始化 schema(幂等)。"""
        if not self._initialized:
            init_schema()
            self._initialized = True

    # ━━━ 国家 / 商品元数据 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def list_countries(self) -> list[dict[str, Any]]:
        """列出 10 个目标国家(按 region 排序,EU 排第一便于前端展示)。"""
        self._ensure_init()
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT iso_code, name_zh, name_en, region, is_eu, psd_code, data_source
                FROM psd_countries
                ORDER BY
                    CASE region
                        WHEN 'South America' THEN 1
                        WHEN 'North America' THEN 2
                        WHEN 'Oceania' THEN 3
                        WHEN 'Europe' THEN 4
                        WHEN 'Asia' THEN 5
                        ELSE 9
                    END,
                    iso_code
                """
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def list_commodities(self) -> list[dict[str, Any]]:
        """列出支持的商品(目前仅 Beef and Veal)。"""
        self._ensure_init()
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT code, name_zh, name_en, unit
                FROM psd_commodities
                ORDER BY code
                """
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ━━━ 原始数据 upsert / 查询 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def delete_all(self, commodity_code: str = "0111000") -> int:
        """清空指定商品的全部原始记录（用于 full_refresh）。

        Args:
            commodity_code: 商品代码(默认 0111000 = Beef and Veal)

        Returns:
            删除的行数
        """
        self._ensure_init()
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM psd_raw WHERE commodity_code = ?", (commodity_code,))
            deleted = cur.rowcount
            conn.commit()
            return deleted
        finally:
            conn.close()

    def upsert_raw(
        self,
        records: list[dict[str, Any]],
        commodity_code: str = "0111000",
    ) -> tuple[int, int]:
        """批量 upsert 原始 PS&D 记录。

        Args:
            records: list of dict,每条包含:
                - country_code: ISO 2-letter (US/BR/...)
                - market_year: int (2020/2021/...)
                - attribute_id: int (88/90/86/130/94)
                - attribute_label: str (Production/Imports/Exports/...)
                - value: float | None
                - unit_id: int | None
                - unit_desc: str | None
                - source: str ("USDA FAS PS&D")
            commodity_code: 商品代码(默认 0111000 = Beef and Veal)

        Returns:
            (inserted_count, updated_count)
        """
        self._ensure_init()
        if not records:
            return 0, 0

        conn = get_connection()
        try:
            cur = conn.cursor()
            inserted = 0
            updated = 0
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")

            # 批量预查已存在的记录 key，用于正确计数（单次查询，避免逐行 SELECT）
            placeholders = ",".join("(?, ?, ?, ?)" for _ in records)
            check_params: list[Any] = []
            for rec in records:
                check_params.extend(
                    [
                        rec["country_code"],
                        commodity_code,
                        rec["market_year"],
                        rec["attribute_label"],
                    ]
                )
            existing_keys: set[tuple] = set()
            if records:
                rows = cur.execute(
                    f"""
                    SELECT country_code, commodity_code, market_year, attribute_label
                    FROM psd_raw
                    WHERE (country_code, commodity_code, market_year, attribute_label) IN ({placeholders})
                    """,
                    check_params,
                ).fetchall()
                existing_keys = {(r[0], r[1], r[2], r[3]) for r in rows}

            for rec in records:
                key = (
                    rec["country_code"],
                    commodity_code,
                    rec["market_year"],
                    rec["attribute_label"],
                )
                cur.execute(
                    """
                    INSERT INTO psd_raw
                        (country_code, commodity_code, market_year, attribute_id, attribute_label,
                         unit_id, unit_desc, value, source, is_forecast, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(country_code, commodity_code, market_year, attribute_label)
                    DO UPDATE SET
                        value = excluded.value,
                        attribute_id = excluded.attribute_id,
                        unit_id = excluded.unit_id,
                        unit_desc = excluded.unit_desc,
                        source = excluded.source,
                        is_forecast = excluded.is_forecast,
                        fetched_at = excluded.fetched_at
                    """,
                    (
                        rec["country_code"],
                        commodity_code,
                        rec["market_year"],
                        rec.get("attribute_id"),
                        rec["attribute_label"],
                        rec.get("unit_id"),
                        rec.get("unit_desc"),
                        rec.get("value"),
                        rec.get("source", "USDA FAS PS&D"),
                        rec.get("is_forecast", 0),
                        now,
                    ),
                )
                if key in existing_keys:
                    updated += 1
                else:
                    inserted += 1

            conn.commit()
            return inserted, updated
        except Exception:
            logger.exception("Unexpected error in global_psd_repository")

            conn.rollback()
            raise
        finally:
            conn.close()

    def get_raw_by_country(
        self,
        iso_code: str,
        commodity_code: str = "0111000",
    ) -> list[dict[str, Any]]:
        """获取某国某商品的全部原始 PS&D 记录(按年+指标排序)。"""
        self._ensure_init()
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT country_code, commodity_code, market_year, attribute_id, attribute_label,
                       unit_id, unit_desc, value, source, is_forecast, fetched_at
                FROM psd_raw
                WHERE country_code = ? AND commodity_code = ?
                ORDER BY market_year DESC, attribute_label
                """,
                (iso_code.upper(), commodity_code),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_years_for_country(
        self,
        iso_code: str,
        commodity_code: str = "0111000",
    ) -> list[int]:
        """获取某国某商品有数据的年份(降序)。"""
        self._ensure_init()
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT market_year FROM psd_raw
                WHERE country_code = ? AND commodity_code = ?
                ORDER BY market_year DESC
                """,
                (iso_code.upper(), commodity_code),
            ).fetchall()
            return [r["market_year"] for r in rows]
        finally:
            conn.close()

    def get_count_summary(
        self,
        iso_code: str,
        commodity_code: str = "0111000",
    ) -> dict[str, int]:
        """获取某国某商品的数据概览(用于前端 status 卡片)。"""
        self._ensure_init()
        conn = get_connection()
        try:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(DISTINCT market_year) AS years,
                    COUNT(DISTINCT attribute_label) AS attributes,
                    MAX(fetched_at) AS last_fetched
                FROM psd_raw
                WHERE country_code = ? AND commodity_code = ?
                """,
                (iso_code.upper(), commodity_code),
            ).fetchone()
            return {
                "total": row["total"] or 0,
                "years": row["years"] or 0,
                "attributes": row["attributes"] or 0,
                "last_fetched": row["last_fetched"],
            }
        finally:
            conn.close()

    def get_all_summary(self, commodity_code: str = "0111000") -> dict[str, Any]:
        """获取全球(10 国,非中国)总览。"""
        self._ensure_init()
        conn = get_connection()
        try:
            total = conn.execute(
                "SELECT COUNT(*) AS n FROM psd_raw WHERE commodity_code = ?",
                (commodity_code,),
            ).fetchone()["n"]
            countries_with_data = conn.execute(
                """
                SELECT COUNT(DISTINCT country_code) AS n
                FROM psd_raw WHERE commodity_code = ?
                """,
                (commodity_code,),
            ).fetchone()["n"]
            last_fetch = conn.execute(
                """
                SELECT MAX(fetched_at) AS t
                FROM psd_raw WHERE commodity_code = ?
                """,
                (commodity_code,),
            ).fetchone()["t"]
            return {
                "total_records": total,
                "countries_with_data": countries_with_data,
                "last_fetched": last_fetch,
            }
        finally:
            conn.close()

    # ━━━ 拉取日志 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def add_pull_log(
        self,
        *,
        trigger: str,
        status: str,
        countries_attempted: int = 0,
        countries_succeeded: int = 0,
        records_inserted: int = 0,
        records_updated: int = 0,
        error_message: str | None = None,
        duration_seconds: float | None = None,
    ) -> int:
        """写入一条拉取日志,返回 log id。"""
        self._ensure_init()
        conn = get_connection()
        try:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            cur = conn.execute(
                """
                INSERT INTO psd_pull_log
                (pull_at, trigger, status, countries_attempted, countries_succeeded,
                 records_inserted, records_updated, error_message, duration_seconds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    trigger,
                    status,
                    countries_attempted,
                    countries_succeeded,
                    records_inserted,
                    records_updated,
                    error_message,
                    duration_seconds,
                ),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()

    def get_pull_log(self, limit: int = 20) -> list[dict[str, Any]]:
        """读取最近 N 条拉取日志(降序)。"""
        self._ensure_init()
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT id, pull_at, trigger, status, countries_attempted, countries_succeeded,
                       records_inserted, records_updated, error_message, duration_seconds
                FROM psd_pull_log
                ORDER BY pull_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_latest_pull_log(self) -> dict[str, Any] | None:
        """读取最近一条拉取日志。"""
        logs = self.get_pull_log(limit=1)
        return logs[0] if logs else None
