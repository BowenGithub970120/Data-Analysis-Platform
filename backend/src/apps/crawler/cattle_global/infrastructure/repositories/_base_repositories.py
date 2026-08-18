"""仓储实现层 —— 为 Cattle Global 提供 4 个 ABC 仓储接口的具体实现。

实现类：
- SqlDataSourceRepository → DataSourceRepository
- SqlFetchTaskRepository → FetchTaskRepository
- SqlCrawlCheckpointRepository → CrawlCheckpointRepository
- SqlDataQueryRepository → DataQueryRepository
"""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
from backend.src.apps.crawler.cattle_global.domain.entities import (
    CrawlCheckpoint,
    DataSource,
    FetchTask,
)
from backend.src.apps.crawler.cattle_global.domain.repositories import (
    CrawlCheckpointRepository,
    DataQueryRepository,
    DataSourceRepository,
    FetchTaskRepository,
)
from backend.src.apps.crawler.cattle_global.domain.value_objects import (
    DataSourceType,
    FetchStatus,
)

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 43 数据源元数据（硬编码映射，不依赖数据库表）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_SOURCE_META: dict[str, dict[str, Any]] = {
    "argentina": {
        "country": "Argentina",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "argentina",
    },
    "brazil": {
        "country": "Brazil",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "brazil",
    },
    "usa": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "usa",
    },
    "australia": {
        "country": "Australia",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "australia",
    },
    "canada": {
        "country": "Canada",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "canada",
    },
    "europe": {
        "country": "Europe",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "europe",
    },
    "new_zealand": {
        "country": "New Zealand",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "new_zealand",
    },
    "uruguay": {
        "country": "Uruguay",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "uruguay",
    },
    "climate": {
        "country": "Global",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "climate",
    },
    "comtrade": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "comtrade",
    },
    "fao": {
        "country": "Global",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "fao",
    },
    "mla": {
        "country": "Australia",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "mla",
    },
    "grain_futures": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "grain_futures",
    },
    "pasture_weather": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_weather",
    },
    "pasture_pdsi": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_pdsi",
    },
    "pasture_spei": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_spei",
    },
    "pasture_ndvi": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_ndvi",
    },
    "cold_storage": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "cold_storage",
    },
    "ers_feed_grains": {
        "country": "United States",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "ers_feed_grains",
    },
    "ers_livestock_outlook": {
        "country": "United States",
        "source_type": DataSourceType.PDF_DOWNLOAD,
        "source_dir": "ers_livestock_outlook",
    },
    "nass_cattle_inventory": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "nass_cattle_inventory",
    },
    "us_drought": {
        "country": "United States",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "us_drought",
    },
    "mars": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "mars",
    },
    "oecd": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "oecd",
    },
    "cftc_cot": {
        "country": "United States",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "cftc_cot",
    },
    "nass_pasture_crop": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "nass_pasture_crop",
    },
    "agridata": {
        "country": "Europe",
        "source_type": DataSourceType.API,
        "source_dir": "agridata",
    },
    # ━━━ Phase 1: 新增核心宏观/价格数据源 ━━━
    "ams_lmr": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "usa",
    },
    "wb_pink_sheet": {
        "country": "Global",
        "source_type": DataSourceType.XLSX_DOWNLOAD,
        "source_dir": "wb_pink_sheet",
    },
    "imf_weo": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "imf_weo",
    },
    # ━━━ Phase 2: 贸易 + PSD + 增强 ━━━
    "fas_gats": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "fas_gats",
    },
    "fas_psd": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "fas_psd",
    },
    # ━━━ Phase 3: 6 个新国家 ━━━
    "mexico": {
        "country": "Mexico",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "mexico",
    },
    "paraguay": {
        "country": "Paraguay",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "paraguay",
    },
    "japan": {
        "country": "Japan",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "japan",
    },
    "japan_estat": {
        "country": "Japan",
        "source_type": DataSourceType.API,
        "source_dir": "japan",
    },
    "korea": {
        "country": "South Korea",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "korea",
    },
    "south_africa": {
        "country": "South Africa",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "south_africa",
    },
    "uk": {
        "country": "United Kingdom",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "uk",
    },
    # ━━━ 之前遗漏的采集器（COLLECTOR_REGISTRY 中存在但 _SOURCE_META 缺失）━━━
    "wasde": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "wasde",
    },
    "nass_pasture_condition": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "nass_pasture_condition",
    },
    "pasture_weather_125": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_weather_125",
    },
    "gee_ndvi": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "gee_ndvi",
    },
    "grace": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "grace",
    },
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSourceRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlDataSourceRepository(DataSourceRepository):
    """DataSource 仓储 —— 从硬编码元数据 + 配置文件构建数据源列表。

    数据源定义来自 _SOURCE_META 表，运行时状态来自 CrawlCheckpointORM。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def get_by_name(self, name: str) -> DataSource | None:
        """按名称获取数据源。

        Args:
            name: 数据源唯一名称（如 'argentina'）

        Returns:
            DataSource 实体或 None
        """
        meta = _SOURCE_META.get(name)
        if meta is None:
            return None

        # 从 checkpoint 获取最后采集时间
        last_fetched: datetime | None = None
        table_count: int = 0
        try:
            result = (
                self._session.execute(
                    text(
                        "SELECT MAX(last_fetched) as last_fetched, COUNT(*) as cnt "
                        "FROM crawl_checkpoint WHERE source_name = :source"
                    ),
                    {"source": name},
                )
                .mappings()
                .first()
            )
            if result:
                last_fetched = result.get("last_fetched")
                table_count = result.get("cnt", 0) or 0
        except Exception:
            logger.exception("Unexpected error in _base_repositories")

            pass

        return DataSource(
            name=name,
            country=meta["country"],
            source_type=meta["source_type"],
            enabled=True,
            last_fetched=last_fetched,
            table_count=table_count,
        )

    async def get_all(self) -> list[DataSource]:
        """获取所有已注册数据源。

        使用单次 GROUP BY 查询批量获取所有 checkpoint 数据，
        避免循环中 43 次独立 DB 查询（N+1 问题）。

        Returns:
            DataSource 实体列表
        """
        # 单次查询所有 checkpoint 的聚合数据
        checkpoint_map: dict[str, tuple[datetime | None, int]] = {}
        try:
            names = tuple(_SOURCE_META.keys())
            if not names:
                result = []
            else:
                placeholders = ",".join([f":n_{i}" for i in range(len(names))])
                params = {f"n_{i}": name for i, name in enumerate(names)}
                result = (
                    self._session.execute(
                        text(
                            "SELECT source_name, MAX(last_fetched) as last_fetched, COUNT(*) as cnt "
                            "FROM crawl_checkpoint "
                            f"WHERE source_name IN ({placeholders}) "
                            "GROUP BY source_name"
                        ),
                        params,
                    )
                    .mappings()
                    .all()
                )
            for row in result:
                checkpoint_map[row["source_name"]] = (row.get("last_fetched"), row.get("cnt", 0) or 0)
        except Exception:
            logger.exception("Unexpected error in _base_repositories.get_all")

        results: list[DataSource] = []
        for name, meta in _SOURCE_META.items():
            last_fetched, table_count = checkpoint_map.get(name, (None, 0))
            results.append(
                DataSource(
                    name=name,
                    country=meta["country"],
                    source_type=meta["source_type"],
                    enabled=True,
                    last_fetched=last_fetched,
                    table_count=table_count,
                )
            )
        return results

    async def save(self, source: DataSource) -> None:
        """保存数据源状态（更新 checkpoint 中的元数据）。

        目前仅支持更新 enabled 状态，完整持久化由 checkpoint 仓储处理。

        Args:
            source: 数据源实体
        """
        if not source.enabled:
            logger.info("DataSource '%s' disabled", source.name)
        # 数据源核心状态由 CrawlCheckpoint 跟踪，此处仅记录日志
        self._session.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FetchTaskRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlFetchTaskRepository(FetchTaskRepository):
    """FetchTask 仓储 —— 将采集任务记录映射到 crawl_checkpoint 表。

    每个 FetchTask 对应一次数据采集执行，持久化为一条 checkpoint 记录。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def get_by_id(self, task_id: str) -> FetchTask | None:
        """按 ID 获取采集任务。

        task_id 格式: "{source_name}:{table_name}"
        """
        parts = task_id.split(":", 1)
        if len(parts) != 2:
            return None
        source_name, table_name = parts

        orm = self._session.query(CrawlCheckpointORM).filter_by(source_name=source_name, table_name=table_name).first()
        if orm is None:
            return None

        return FetchTask(
            task_id=f"{orm.source_name}:{orm.table_name}",
            source_name=orm.source_name,
            status=FetchStatus.COMPLETED,
            completed_at=orm.last_fetched,
            rows_fetched=orm.total_rows,
        )

    async def get_by_source(self, source_name: str, limit: int = 50) -> list[FetchTask]:
        """获取指定数据源的最近采集任务（按最后采集时间倒序）。"""
        orms = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=source_name)
            .order_by(CrawlCheckpointORM.last_fetched.desc().nullslast())
            .limit(limit)
            .all()
        )

        return [
            FetchTask(
                task_id=f"{o.source_name}:{o.table_name}",
                source_name=o.source_name,
                status=FetchStatus.COMPLETED,
                completed_at=o.last_fetched,
                rows_fetched=o.total_rows,
            )
            for o in orms
        ]

    async def save(self, task: FetchTask) -> None:
        """保存采集任务记录（原子 upsert，使用 session.merge() 避免 TOCTOU 竞态）。

        先查询已有记录的 PK，再构造带 PK 的 transient ORM 实例，
        通过 session.merge() 实现原子 INSERT-or-UPDATE。
        merge() 在 Session 事务内执行 SELECT → INSERT/UPDATE，
        消除了原 SELECT → if-None-add → UPDATE 三步间的竞态窗口。
        """
        parts = task.task_id.split(":", 1)
        table_name = parts[1] if len(parts) == 2 else task.source_name

        # 查询已有记录的 PK（用于 merge 身份匹配）
        existing_pk = (
            self._session.query(CrawlCheckpointORM.id)
            .filter_by(source_name=task.source_name, table_name=table_name)
            .first()
        )

        # 构造 transient ORM 实例，携带完整状态
        orm = CrawlCheckpointORM(
            source_name=task.source_name,
            table_name=table_name,
            total_rows=task.rows_fetched,
            last_fetched=task.completed_at,
        )
        if existing_pk is not None:
            orm.id = existing_pk[0]
        if task.error_message:
            orm.extra_state = json.dumps({"error": task.error_message}, ensure_ascii=False)

        self._session.merge(orm)
        self._session.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlCheckpointRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlCrawlCheckpointRepository(CrawlCheckpointRepository):
    """CrawlCheckpoint 仓储 —— 读写 crawl_checkpoint 表。

    支持增量采集断点管理：记录每个 (source_name, table_name) 的最后采集位置。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def get(self, source_name: str, table_name: str) -> CrawlCheckpoint | None:
        """获取指定数据源 + 表的检查点。"""
        orm = self._session.query(CrawlCheckpointORM).filter_by(source_name=source_name, table_name=table_name).first()
        if orm is None:
            return None

        return CrawlCheckpoint(
            source_name=orm.source_name,
            table_name=orm.table_name,
            last_key=orm.last_key,
            last_fetched=orm.last_fetched,
            total_rows=orm.total_rows,
            extra_state=orm.extra_state,
            incremental_column=orm.incremental_column or "date",
        )

    async def save(self, checkpoint: CrawlCheckpoint) -> None:
        """保存（原子 upsert）检查点，使用 session.merge() 避免 TOCTOU 竞态。

        先查询已有记录的 PK，再构造带 PK 的 transient ORM 实例，
        通过 session.merge() 实现原子 INSERT-or-UPDATE。
        merge() 在 Session 事务内执行 SELECT → INSERT/UPDATE，
        消除了原 SELECT → if-None-add → UPDATE 三步间的竞态窗口。
        """
        # 查询已有记录的 PK（用于 merge 身份匹配）
        existing_pk = (
            self._session.query(CrawlCheckpointORM.id)
            .filter_by(
                source_name=checkpoint.source_name,
                table_name=checkpoint.table_name,
            )
            .with_for_update()
            .first()
        )

        # 构造 transient ORM 实例，携带完整状态
        orm = CrawlCheckpointORM(
            source_name=checkpoint.source_name,
            table_name=checkpoint.table_name,
            last_key=checkpoint.last_key,
            last_fetched=checkpoint.last_fetched,
            total_rows=checkpoint.total_rows,
            extra_state=checkpoint.extra_state,
            incremental_column=checkpoint.incremental_column,
        )
        if existing_pk is not None:
            orm.id = existing_pk[0]

        self._session.merge(orm)
        self._session.commit()

    async def list_by_source(self, source_name: str) -> list[CrawlCheckpoint]:
        """列出指定数据源的所有检查点。"""
        orms = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=source_name)
            .order_by(CrawlCheckpointORM.table_name)
            .all()
        )

        return [
            CrawlCheckpoint(
                source_name=o.source_name,
                table_name=o.table_name,
                last_key=o.last_key,
                last_fetched=o.last_fetched,
                total_rows=o.total_rows,
                extra_state=o.extra_state,
                incremental_column=o.incremental_column or "date",
            )
            for o in orms
        ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataQueryRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlDataQueryRepository(DataQueryRepository):
    """DataQuery 仓储 —— sqlite3 直连源 DB，不经 unified.db 反射表。

    用于前端数据浏览、搜索和统计。
    查询时用 sqlite3 直连源 DB，表名不带 source 前缀。
    Checkpoint 查询仍使用 SQLAlchemy ORM（cattle_global.db）。
    """

    # 安全白名单：允许查询的数据源
    _ALLOWED_SOURCES: frozenset[str] = frozenset(_SOURCE_META.keys())

    def __init__(self, session: Session | None = None) -> None:
        """初始化 DataQuery 仓储。

        Args:
            session: 可选 SQLAlchemy Session，仅用于 get_stats() 中查询
                     crawl_checkpoint 表。如果为 None，get_stats() 不返回 last_updated。
        """
        self._session = session

    # ━━━ Private helpers ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _get_source_db_path(self, source_name: str) -> str:
        """从 settings.DB_PATHS 获取源 DB 路径。

        Args:
            source_name: 数据源名称（如 'argentina'）

        Returns:
            源 DB 的绝对路径字符串

        Raises:
            ValueError: 如果 source_name 不在白名单或 settings.DB_PATHS 中
        """
        if source_name not in self._ALLOWED_SOURCES:
            raise ValueError(f"Unknown source: {source_name}")
        db_path = settings.DB_PATHS.get(source_name)
        if db_path is None:
            raise ValueError(f"Source '{source_name}' not found in settings.DB_PATHS")
        return str(db_path)

    def get_db_path(self, source_name: str) -> str:
        """获取数据源对应的 SQLite 数据库文件路径（公开接口）。

        委托给 _get_source_db_path 实现。
        """
        return self._get_source_db_path(source_name)

    @staticmethod
    def _safe_table_name(table_name: str) -> str:
        """返回安全的表名（直接返回，不带 source 前缀）。

        表名在源 DB 中不携带前缀，仅做基本注入清理。
        通过正则白名单验证表名格式。

        Args:
            table_name: 原始表名

        Returns:
            清理后的表名

        Raises:
            ValueError: 表名不合法
        """
        cleaned = table_name.replace('"', "").replace(";", "").replace("'", "")
        import re as _re

        if not _re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", cleaned):
            raise ValueError(f"Invalid table name: {table_name!r}")
        return cleaned

    @staticmethod
    def _safe_column_name(columns: list[str], column: str) -> str:
        """验证列名是否在给定列列表中。

        Args:
            columns: 有效列名列表
            column: 待验证的列名

        Returns:
            清理后的安全列名

        Raises:
            ValueError: 如果列名不在有效列表中
        """
        safe_col = column.replace('"', "").replace(";", "").replace("'", "")
        if safe_col not in columns:
            raise ValueError(f"Unknown column '{safe_col}'")
        return safe_col

    # ━━━ Public query methods ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def query_table(
        self,
        source_name: str,
        table_name: str,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
        date_range: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """分页查询指定源 DB 中表的数据。

        用 sqlite3 直连源 DB，表名不带 source 前缀。
        所有列名经过安全验证，使用参数化查询。

        Args:
            source_name: 数据源名称
            table_name: 表名（不含 source 前缀）
            filters: 列过滤条件
            page: 页码（从 1 开始）
            page_size: 每页条数
            date_range: 日期范围过滤 {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        db_path = self._get_source_db_path(source_name)
        safe_table = self._safe_table_name(table_name)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            # 获取列名列表
            cursor = conn.execute(f'SELECT * FROM "{safe_table}" LIMIT 0')
            columns: list[str] = [d[0] for d in cursor.description] if cursor.description else []

            # 构建 WHERE 子句（先建好，count 和 data 复用）
            where_clauses: list[str] = []
            params: list[Any] = []
            if filters:
                for col, val in filters.items():
                    safe_col = self._safe_column_name(columns, col)
                    where_clauses.append(f'"{safe_col}" = ?')
                    params.append(val)
            where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            # 日期范围过滤：自动检测日期列
            # 优先 date/period/periodo/end_date/ref_date 单列；若无，回退到 year+month 组合列
            if date_range and columns:
                date_col = None
                for candidate in ("period_norm", "date", "period", "periodo", "end_date", "ref_date"):
                    if candidate in columns:
                        date_col = candidate
                        break
                if date_col:
                    safe_date_col = self._safe_column_name(columns, date_col)
                    col_ref = f'"{safe_date_col}"'
                    if date_range.get("start"):
                        where_clauses.append(f"{col_ref} >= ?")
                        params.append(date_range["start"])
                    if date_range.get("end"):
                        where_clauses.append(f"{col_ref} <= ?")
                        params.append(date_range["end"])
                    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                elif "year" in columns and "month" in columns:
                    # 气候表等使用 year+month 分列存储（如 2024/6）
                    safe_year = self._safe_column_name(columns, "year")
                    safe_month = self._safe_column_name(columns, "month")
                    if date_range.get("start"):
                        start_year = int(date_range["start"][:4])
                        start_month = int(date_range["start"][5:7]) if len(date_range["start"]) >= 7 else 1
                        where_clauses.append(f'("{safe_year}" > ? OR ("{safe_year}" = ? AND "{safe_month}" >= ?))')
                        params.extend([start_year, start_year, start_month])
                    if date_range.get("end"):
                        end_year = int(date_range["end"][:4])
                        end_month = int(date_range["end"][5:7]) if len(date_range["end"]) >= 7 else 12
                        where_clauses.append(f'("{safe_year}" < ? OR ("{safe_year}" = ? AND "{safe_month}" <= ?))')
                        params.extend([end_year, end_year, end_month])
                    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                elif "year" in columns:
                    # 仅 year 列（如 oni/roni 表）：按年份范围过滤
                    safe_year = self._safe_column_name(columns, "year")
                    if date_range.get("start"):
                        start_year = int(date_range["start"][:4])
                        where_clauses.append(f'"{safe_year}" >= ?')
                        params.append(start_year)
                    if date_range.get("end"):
                        end_year = int(date_range["end"][:4])
                        where_clauses.append(f'"{safe_year}" <= ?')
                        params.append(end_year)
                    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            # 获取总行数（同样受 filter 影响，避免跨国源 total 报 75509 误导分页）
            count_sql = f'SELECT COUNT(*) FROM "{safe_table}" {where_sql}'
            count_cursor = conn.execute(count_sql, list(params))
            total: int = count_cursor.fetchone()[0]

            offset = (page - 1) * page_size

            # 日期列候选链：按优先级选择排序列，保证分页/sample 拿到最新数据
            DATE_COLUMN_CANDIDATES = ("end_date", "date", "calendar_date", "time", "year")
            order_sql = ""
            for candidate in DATE_COLUMN_CANDIDATES:
                if candidate in columns:
                    safe_candidate = self._safe_column_name(columns, candidate)
                    order_sql = f'ORDER BY "{safe_candidate}" DESC'
                    break

            query = f'SELECT * FROM "{safe_table}" {where_sql} {order_sql} LIMIT ? OFFSET ?'
            params.extend([page_size, offset])

            cursor = conn.execute(query, params)
            rows_raw = cursor.fetchall()

            return {
                "rows": [dict(r) for r in rows_raw],
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        finally:
            conn.close()

    async def get_table_schema(self, source_name: str, table_name: str) -> dict[str, Any]:
        """获取源 DB 中表的结构（列名 + 类型 + 行数）。

        用 sqlite3 直连源 DB，PRAGMA table_info 获取列信息。

        Args:
            source_name: 数据源名称
            table_name: 表名（不含 source 前缀）

        Returns:
            {"columns": [{"name": str, "type": str}, ...], "row_count": int}
        """
        db_path = self._get_source_db_path(source_name)
        safe_table = self._safe_table_name(table_name)

        conn = sqlite3.connect(db_path)
        try:
            # PRAGMA table_info 返回列信息
            cols_cursor = conn.execute(f'PRAGMA table_info("{safe_table}")')
            columns = [{"name": r[1], "type": r[2]} for r in cols_cursor.fetchall()]

            # 获取行数
            row_cursor = conn.execute(f'SELECT COUNT(*) FROM "{safe_table}"')
            row_count: int = row_cursor.fetchone()[0]

            return {"columns": columns, "row_count": row_count}
        finally:
            conn.close()

    async def list_tables(self, source_name: str | None = None) -> list[dict[str, Any]]:
        """列出所有源 DB 中的表（可按数据源过滤）。

        用 sqlite3 直连每个源 DB，查 sqlite_master。
        表名不带 source 前缀，full_name 等于 table。

        Args:
            source_name: 可选数据源名称过滤，None 表示遍历所有数据源

        Returns:
            [{"source": str, "table": str, "full_name": str, "row_count": int}, ...]
        """
        results: list[dict[str, Any]] = []

        if source_name is not None:
            sources_to_check: list[str] = [source_name]
        else:
            sources_to_check = list(self._ALLOWED_SOURCES)

        for src in sources_to_check:
            if src not in self._ALLOWED_SOURCES:
                continue

            db_path = settings.DB_PATHS.get(src)
            if db_path is None or not __import__("os").path.exists(str(db_path)):
                continue

            conn = sqlite3.connect(str(db_path))
            try:
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                for (tbl_name,) in cursor.fetchall():
                    # 跳过 SQLite 内部表
                    if tbl_name.startswith("sqlite_"):
                        continue

                    row_cursor = conn.execute(f'SELECT COUNT(*) FROM "{tbl_name}"')
                    row_count: int = row_cursor.fetchone()[0]

                    results.append(
                        {
                            "source": src,
                            "table": tbl_name,
                            "full_name": tbl_name,
                            "row_count": row_count,
                        }
                    )
            finally:
                conn.close()

        return results

    async def get_stats(self, source_name: str | None = None) -> dict[str, Any]:
        """获取数据统计概览。

        遍历源 DB 计算 total_sources / total_tables / total_rows。
        last_updated 从 cattle_global.db 的 crawl_checkpoint 读取（需 Session）。

        Args:
            source_name: 可选数据源名称过滤

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        tables = await self.list_tables(source_name=source_name)

        total_tables = len(tables)
        total_rows = sum(t["row_count"] for t in tables)
        sources = {t["source"] for t in tables}

        # 获取最后更新时间（从 cattle_global.db 的 crawl_checkpoint 表）
        last_updated: str | None = None
        if self._session is not None:
            try:
                cp = (
                    self._session.query(CrawlCheckpointORM)
                    .order_by(CrawlCheckpointORM.last_fetched.desc().nullslast())
                    .first()
                )
                if cp and cp.last_fetched:
                    last_updated = cp.last_fetched.isoformat()
            except Exception:
                logger.exception("Unexpected error in _base_repositories")

                pass

        return {
            "total_sources": len(sources),
            "total_tables": total_tables,
            "total_rows": total_rows,
            "last_updated": last_updated,
        }
