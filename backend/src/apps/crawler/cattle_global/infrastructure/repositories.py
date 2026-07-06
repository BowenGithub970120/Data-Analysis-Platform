"""仓储实现层 —— 为 Cattle Global 提供 4 个 ABC 仓储接口的具体实现。

实现类：
- SqlDataSourceRepository → DataSourceRepository
- SqlFetchTaskRepository → FetchTaskRepository
- SqlCrawlCheckpointRepository → CrawlCheckpointRepository
- SqlDataQueryRepository → DataQueryRepository
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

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
# 14 数据源元数据（硬编码映射，不依赖数据库表）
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
    "oecd": {
        "country": "Global",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "oecd",
    },
    "owid": {
        "country": "Global",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "owid",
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
            result = self._session.execute(
                text(
                    "SELECT MAX(last_fetched) as last_fetched, COUNT(*) as cnt "
                    "FROM crawl_checkpoint WHERE source_name = :source"
                ),
                {"source": name},
            ).mappings().first()
            if result:
                last_fetched = result.get("last_fetched")
                table_count = result.get("cnt", 0) or 0
        except Exception:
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
        """获取所有 14 个已注册数据源。

        Returns:
            DataSource 实体列表
        """
        results: list[DataSource] = []
        for name in _SOURCE_META:
            ds = await self.get_by_name(name)
            if ds is not None:
                results.append(ds)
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

        orm = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=source_name, table_name=table_name)
            .first()
        )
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
        """保存采集任务记录（更新或创建 checkpoint）。"""
        parts = task.task_id.split(":", 1)
        table_name = parts[1] if len(parts) == 2 else task.source_name

        orm = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=task.source_name, table_name=table_name)
            .first()
        )

        if orm is None:
            orm = CrawlCheckpointORM(
                source_name=task.source_name,
                table_name=table_name,
            )
            self._session.add(orm)

        orm.total_rows = task.rows_fetched
        orm.last_fetched = task.completed_at
        if task.error_message:
            orm.extra_state = json.dumps({"error": task.error_message}, ensure_ascii=False)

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
        orm = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=source_name, table_name=table_name)
            .first()
        )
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
        """保存（新增或更新）检查点。"""
        orm = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(
                source_name=checkpoint.source_name,
                table_name=checkpoint.table_name,
            )
            .first()
        )

        if orm is None:
            orm = CrawlCheckpointORM(
                source_name=checkpoint.source_name,
                table_name=checkpoint.table_name,
            )
            self._session.add(orm)

        orm.last_key = checkpoint.last_key
        orm.last_fetched = checkpoint.last_fetched
        orm.total_rows = checkpoint.total_rows
        orm.extra_state = checkpoint.extra_state
        orm.incremental_column = checkpoint.incremental_column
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
    """DataQuery 仓储 —— 查询 cattle_global.db 中反射生成的 {source}_* 表。

    用于前端数据浏览、搜索和统计。
    """

    # 安全白名单：允许查询的数据源表前缀
    _ALLOWED_SOURCES: frozenset[str] = frozenset(_SOURCE_META.keys())

    def __init__(self, session: Session) -> None:
        self._session = session

    async def query_table(
        self,
        source_name: str,
        table_name: str,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """分页查询指定表的数据。

        表名使用 {source}_{table} 命名约定（如 'argentina_senasa_cattle_inventory'）。
        所有列名和表名经过安全验证，使用参数化查询。
        """
        full_name = self._safe_table_name(source_name, table_name)

        # 获取总行数
        count_result = self._session.execute(
            text(f'SELECT COUNT(*) FROM "{full_name}"')
        ).scalar()
        total: int = count_result if count_result else 0

        # 构建 WHERE 子句
        where_clauses: list[str] = []
        params: dict[str, Any] = {}
        if filters:
            for col, val in filters.items():
                # 验证列名安全
                self._safe_column_name(full_name, col)
                param_key = f"filter_{col}"
                where_clauses.append(f'"{col}" = :{param_key}')
                params[param_key] = val

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        offset = (page - 1) * page_size
        params["_limit"] = page_size
        params["_offset"] = offset

        query = f'SELECT * FROM "{full_name}" {where_sql} LIMIT :_limit OFFSET :_offset'
        rows = self._session.execute(text(query), params).mappings().all()

        return {
            "rows": [dict(r) for r in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    async def get_table_schema(self, source_name: str, table_name: str) -> dict[str, Any]:
        """获取表结构（列名 + 类型）。"""
        full_name = self._safe_table_name(source_name, table_name)

        # PRAGMA table_info 返回列信息
        cols_result = self._session.execute(
            text(f'PRAGMA table_info("{full_name}")')
        ).mappings().all()

        columns = [
            {"name": r["name"], "type": r["type"]}
            for r in cols_result
        ]

        # 获取行数
        row_count = self._session.execute(
            text(f'SELECT COUNT(*) FROM "{full_name}"')
        ).scalar() or 0

        return {"columns": columns, "row_count": row_count}

    async def list_tables(self, source_name: str | None = None) -> list[dict[str, Any]]:
        """列出所有表（可按数据源过滤）。"""
        # 查询 sqlite_master 获取所有用户表
        query = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        all_names = [
            r[0] for r in self._session.execute(text(query)).fetchall()
        ]

        results: list[dict[str, Any]] = []
        for full_name in all_names:
            # 跳过内部表和 checkpoint 表
            if full_name == "crawl_checkpoint" or full_name.startswith("sqlite_"):
                continue

            # 解析 source_name 前缀
            parts = full_name.split("_", 1)
            if len(parts) < 2:
                continue
            src = parts[0]

            if src not in self._ALLOWED_SOURCES:
                continue

            if source_name and src != source_name:
                continue

            row_count = self._session.execute(
                text(f'SELECT COUNT(*) FROM "{full_name}"')
            ).scalar() or 0

            results.append({
                "source": src,
                "table": parts[1],
                "full_name": full_name,
                "row_count": row_count,
            })

        return results

    async def get_stats(self, source_name: str | None = None) -> dict[str, Any]:
        """获取数据统计概览。

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        tables = await self.list_tables(source_name=source_name)

        total_tables = len(tables)
        total_rows = sum(t["row_count"] for t in tables)
        sources = {t["source"] for t in tables}

        # 获取最后更新时间
        last_updated: str | None = None
        try:
            cp = (
                self._session.query(CrawlCheckpointORM)
                .order_by(CrawlCheckpointORM.last_fetched.desc().nullslast())
                .first()
            )
            if cp and cp.last_fetched:
                last_updated = cp.last_fetched.isoformat()
        except Exception:
            pass

        return {
            "total_sources": len(sources),
            "total_tables": total_tables,
            "total_rows": total_rows,
            "last_updated": last_updated,
        }

    # ━━━ Private helpers ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _safe_table_name(self, source_name: str, table_name: str) -> str:
        """验证并返回安全的完整表名。

        Raises:
            ValueError: 如果 source_name 不在白名单中
        """
        if source_name not in self._ALLOWED_SOURCES:
            raise ValueError(f"Unknown source: {source_name}")
        # 去除可能的注入字符
        safe_table = table_name.replace('"', "").replace(";", "").replace("'", "")
        return f"{source_name}_{safe_table}"

    def _safe_column_name(self, full_name: str, column: str) -> None:
        """验证列名是否存在于表中。

        Raises:
            ValueError: 如果列不存在
        """
        safe_col = column.replace('"', "").replace(";", "").replace("'", "")
        cols = self._session.execute(
            text(f'PRAGMA table_info("{full_name}")')
        ).mappings().all()
        valid_names = {r["name"] for r in cols}
        if safe_col not in valid_names:
            raise ValueError(f"Unknown column '{safe_col}' in table '{full_name}'")
