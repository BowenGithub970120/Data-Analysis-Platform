"""WASDECollector — USDA WASDE 月度供需报告采集器。

数据源：USDA World Agricultural Supply and Demand Estimates (WASDE)。
通过 USDA ERS / FAS 公开 API 获取全球主要农产品供需预估数据。

覆盖范围（v2.1 扩展）：
  商品: Corn/Soybeans/Soybean Meal/Wheat + Sorghum/Barley/Oats + Beef/Pork/Broilers
  地区: World, United States, Brazil, Argentina, China, European Union
  指标: Production/Consumption/Exports/Imports/Ending Stocks
       + Yield/Area Harvested (谷物) + Feed Use (谷物) + Farm Price + Stocks-to-Use Ratio

输出表（cattle_climate.db）：
  wasde_data (date, commodity, region, metric, value, unit)
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WASDE 表 DDL（v2.1: 新增 region 列）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

WASDE_DDL = """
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
"""

WASDE_MIGRATE_DDL = """
    -- v2.1 迁移：为旧表添加 region 列（如果不存在）
    -- SQLite 不支持 ADD COLUMN IF NOT EXISTS，用 try/except 包裹
"""


class WasdeCollector(BaseCollector):
    """USDA WASDE 月度供需报告采集器。

    采集方式：USDA WASDE API → DataFrame → 写入 cattle_climate.db
    输出表：wasde_data
    频率：月度（每月 10-12 日发布）
    品种：10 种商品（谷物 + 肉类）
    """

    source_name: str = "wasde"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = ["wasde_data"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA WASDE API 拉取供需数据并写入源 DB。

        遍历所有商品 × 地区组合，按维度拉取数据。
        v2.2: 60 组合（10 商品 × 6 地区）并发拉取 + Semaphore 限流，
        替代原串行遍历（实测串行 ~288s → 并发预期 ~30s）。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_wasde import (
            SUPPORTED_COMMODITIES,
            WASDE_REGIONS,
            fetch_usda_wasde,
        )

        total_inserted = 0
        total_errors = 0

        conn = sqlite3.connect(self._source_db_path)
        conn.execute("PRAGMA journal_mode=WAL")

        # 确保表存在（含 v2.1 region 列）
        self._ensure_schema(conn)

        # fetch_usda_wasde 是同步函数（内部 requests.get + time.sleep 重试），
        # 必须用 asyncio.to_thread 放到线程池执行，避免阻塞 async event loop，
        # 拖垮 fetch-all 中其他源（argentina/brazil/uruguay 等）。
        #
        # 并发化（v2.2）：60 组合（10 商品 × 6 地区）全部并发调度。
        # 用 Semaphore 限制并发度（10），避免一次 60 个同时打 USDA API 触发
        # 限流/429；fetch_usda_wasde 内部无共享可变状态（纯 requests 调用），
        # 可安全在多个 to_thread worker 中并发执行。
        _MAX_CONCURRENCY = 10
        _sem = asyncio.Semaphore(_MAX_CONCURRENCY)

        async def _fetch_one(commodity: str, region: str):
            async with _sem:
                return await asyncio.to_thread(
                    fetch_usda_wasde,
                    commodity=commodity,
                    region=region,
                )

        # 按 SUPPORTED_COMMODITIES × WASDE_REGIONS 顺序构造 60 个组合；
        # gather 结果与输入顺序一致，便于下方 zip 对齐。
        # return_exceptions=True：单组合异常以 Exception 实例出现在对应位置，
        # 不中断整体拉取（等价于原实现的 try/except 单组合计数）。
        _combos = [(c, r) for c in SUPPORTED_COMMODITIES for r in WASDE_REGIONS]
        _results = await asyncio.gather(
            *(_fetch_one(c, r) for c, r in _combos),
            return_exceptions=True,
        )

        # 主协程串行处理结果并写入 sqlite：_insert_rows 复用同一连接，
        # 必须顺序执行，避免 sqlite 并发写；单组合异常单独计 errors。
        for (commodity, region), outcome in zip(_combos, _results, strict=True):
            if isinstance(outcome, Exception):
                logger.warning("WASDE %s/%s failed: %s", commodity, region, outcome)
                total_errors += 1
                continue

            if outcome.empty:
                logger.debug("WASDE: no data for %s / %s, skipping", commodity, region)
                continue

            try:
                count = self._insert_rows(conn, outcome, commodity, region)
            except Exception as exc:
                logger.warning("WASDE %s/%s insert failed: %s", commodity, region, exc)
                total_errors += 1
                continue
            total_inserted += count
            if count > 0:
                logger.info("WASDE %s/%s: %d rows", commodity, region, count)

        try:
            _last = get_last_date(conn, "wasde_data", "date")
            record_fetch_meta(conn, "usda_wasde", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )

        conn.close()

        _success, _success_msg = evaluate_fetch_success(
            inserted=total_inserted,
            skipped=0,
            errors=total_errors,
            full_refresh=full_refresh,
            is_first_fetch=self._is_first_fetch(),
            source_name=self.source_name,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="wasde_data",
            rows_inserted=total_inserted,
            rows_skipped=0,
            rows_errors=total_errors,
            success=_success,
            error_message=_success_msg,
        )

    def _ensure_schema(self, conn: sqlite3.Connection) -> None:
        """确保 wasde_data 表存在且含 region 列。

        向后兼容：如果旧表没有 region 列，尝试 ALTER TABLE 添加。
        """
        conn.execute(WASDE_DDL)
        conn.commit()

        # 检查是否已有 region 列
        cur = conn.execute("PRAGMA table_info(wasde_data)")
        columns = [row[1] for row in cur.fetchall()]
        if "region" not in columns:
            logger.info("WASDE: migrating wasde_data table to v2.1 (adding region column)")
            # 迁移含 RENAME+DROP 破坏性操作，先备份（铁律）
            backup_db(self._source_db_path, "wasde_v2_migration")
            try:
                conn.execute("ALTER TABLE wasde_data ADD COLUMN region TEXT NOT NULL DEFAULT 'World'")
                # 重建唯一约束：需要重建表
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS wasde_data_v2 (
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
                # 迁移数据
                conn.execute("""
                    INSERT OR IGNORE INTO wasde_data_v2 (id, date, commodity, region, metric, value, unit)
                    SELECT id, date, commodity, 'World', metric, value, unit FROM wasde_data
                """)
                # 安全三步切换：备份 → 重命名 → 清理备份
                try:
                    conn.execute("ALTER TABLE wasde_data RENAME TO wasde_data_backup")
                except Exception as _e:
                    logger.warning(
                        "Swallowed exception (non-fatal, observability added): %s",
                        _e,
                        exc_info=True,
                    )  # wasde_data 可能已被删除或不存在
                try:
                    conn.execute("ALTER TABLE wasde_data_v2 RENAME TO wasde_data")
                except Exception as exc_inner:
                    # 回滚：尝试恢复备份
                    logger.error("WASDE: rename v2→wasde_data failed, attempting rollback: %s", exc_inner)
                    try:
                        conn.execute("ALTER TABLE wasde_data_backup RENAME TO wasde_data")
                    except Exception as _e:
                        logger.warning(
                            "Swallowed exception (non-fatal, observability added): %s",
                            _e,
                            exc_info=True,
                        )
                    raise
                try:
                    conn.execute("DROP TABLE IF EXISTS wasde_data_backup")
                except Exception as _e:
                    logger.warning(
                        "Swallowed exception (non-fatal, observability added): %s",
                        _e,
                        exc_info=True,
                    )
                conn.commit()
                logger.info("WASDE: migration complete")
            except Exception as exc:
                logger.warning("WASDE migration failed (may already have region): %s", exc)

    def _insert_rows(
        self,
        conn: sqlite3.Connection,
        df,
        commodity: str,
        region: str,
    ) -> int:
        """将 DataFrame 行插入 wasde_data 表。"""
        count = 0
        for _, row in df.iterrows():
            try:
                conn.execute(
                    """
                    INSERT INTO wasde_data (date, commodity, region, metric, value, unit)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(date, commodity, region, metric) DO UPDATE SET
                        value=excluded.value,
                        unit=excluded.unit
                    """,
                    (
                        row["date"],
                        row["commodity"],
                        row.get("region", region),
                        row["metric"],
                        float(row["value"]) if row["value"] else None,
                        row.get("unit", ""),
                    ),
                )
                count += 1
            except Exception as exc:
                logger.debug("WASDE insert %s/%s: %s", commodity, row.get("date"), exc)

        conn.commit()
        return count
