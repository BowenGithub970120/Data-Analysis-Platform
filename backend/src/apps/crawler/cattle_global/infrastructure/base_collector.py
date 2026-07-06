"""数据采集器基类 —— 所有 14 个数据源采集器的抽象基类。

提供统一接口：
- collect() —— 默认实现：遍历 _TABLES，调用 _collect_table()
- _collect_table() —— 核心方法：读checkpoint → 构建增量SQL → sqlite3读源DB → upsert → save_checkpoint
- _source_db_path —— 通过 settings.DB_PATHS 自动定位源 DB
- _incremental_column —— 增量采集列名（子类可覆盖，默认 "date"）
- save_checkpoint() / get_checkpoint() —— 增量断点管理
- upsert_rows() —— 批量 upsert（基于 row_hash 去重，executemany）
- _compute_row_hash() —— MD5 行哈希

子类只需：
1. 设置 source_name、source_type、_TABLES
2. （可选）覆盖 _incremental_column
3. （可选）覆盖 collect() 以自定义采集流程
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
import time
from abc import ABC
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint, FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """数据采集器基类。

    所有 14 个数据源采集器继承此类，统一：
    - 源 DB 定位（_source_db_path → settings.DB_PATHS）
    - 增量采集逻辑（_collect_table + _build_incremental_where）
    - 数据写入方式（upsert_rows + executemany）
    - 断点管理（save_checkpoint / get_checkpoint）
    - 错误处理模式

    Usage:
        class ArgentinaCollector(BaseCollector):
            source_name = "argentina"
            source_type = DataSourceType.CSV_DOWNLOAD
            _TABLES = ["senasa_cattle_inventory", ...]

        # 子类无需再实现 collect()，基类默认实现已足够。
    """

    source_name: str = ""
    source_type: DataSourceType = DataSourceType.API
    _TABLES: list[str] = []

    # ━━━ 子类可覆盖的属性 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @property
    def _incremental_column(self) -> str:
        """增量采集列名，子类可覆盖。

        默认 "date"，适用于大多数以日期为增量维度的数据源。
        对于无 date 列的表，子类可覆盖为 "rowid"。
        """
        return "date"

    @property
    def _source_db_path(self) -> str:
        """源 SQLite 数据库路径。

        通过 settings.DB_PATHS 自动映射，无需子类硬编码。
        """
        db_path = settings.DB_PATHS.get(self.source_name)
        if db_path is None:
            raise ValueError(
                f"Source '{self.source_name}' not found in settings.DB_PATHS"
            )
        return str(db_path)

    # ━━━ 构造 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def __init__(self, db_session: Session) -> None:
        self._session = db_session

    # ━━━ 采集入口（默认实现，子类可覆盖）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    # ━━━ 外部数据获取钩子（子类可覆盖）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部 API/链接拉取最新数据并写入源 DB。

        子类覆盖此方法以实现：
        - REST API 调用 → 解析 JSON → 写入源 DB
        - CSV/XLSX 文件下载 → 解析 → 写入源 DB
        - 网页爬取 → 数据提取 → 写入源 DB

        默认实现为空操作（假设源 DB 已由外部进程维护）。

        Args:
            full_refresh: 是否全量刷新（忽略增量 checkpoint）

        Returns:
            FetchResult（通常返回 rows_inserted=0 表示跳过）
        """
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=0,
            success=True,
        )

    # ━━━ 采集入口（默认实现，子类可覆盖）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def collect(self, **kwargs: object) -> FetchResult:
        """执行数据采集 —— 先拉外部数据 → 再增量同步到目标 DB。

        流程：
        1. _fetch_external() —— 从外部 API/链接拉取数据写入源 DB
        2. 遍历 _TABLES，逐表 _collect_table() 增量同步到目标 DB

        子类可覆盖以自定义采集流程（如单表采集、自定义参数处理等）。

        Args:
            **kwargs:
                table_name: 单表采集时指定表名，"all" 表示全量
                full_refresh: 是否全量刷新（忽略 checkpoint）

        Returns:
            FetchResult
        """
        table_name = str(kwargs.get("table_name", "all"))
        full_refresh = bool(kwargs.get("full_refresh", False))

        # 阶段 1：从外部拉取数据 → 写入源 DB
        external_result = await self._fetch_external(full_refresh=full_refresh)

        if not external_result.success:
            logger.error(
                "%s: external fetch failed, aborting collect", self.source_name
            )
            return external_result

        # 阶段 2：源 DB → 目标 DB 增量同步
        if table_name != "all":
            return await self._collect_table(table_name, full_refresh=full_refresh)

        total = FetchResult(
            source_name=self.source_name, table_name="all", success=True
        )
        total.rows_inserted += external_result.rows_inserted
        total.rows_skipped += external_result.rows_skipped
        total.rows_errors += external_result.rows_errors
        total.duration_seconds += external_result.duration_seconds

        for tbl in self._TABLES:
            r = await self._collect_table(tbl, full_refresh=full_refresh)
            total.rows_inserted += r.rows_inserted
            total.rows_skipped += r.rows_skipped
            total.rows_errors += r.rows_errors
            total.duration_seconds += r.duration_seconds
            if not r.success:
                total.success = False
        return total

    # ━━━ 核心：单表采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _collect_table(
        self,
        table_name: str,
        *,
        full_refresh: bool = False,
        stop_event: asyncio.Event | None = None,
    ) -> FetchResult:
        """采集单张表的数据 —— 从源 DB 读取并写入 cattle_global.db。

        流程：
        1. 检查源 DB 是否存在
        2. 读取 checkpoint（增量模式）
        3. 构建增量 WHERE 子句
        4. 通过 sqlite3 读取源数据
        5. upsert_rows 写入目标 DB
        6. 更新 checkpoint

        Args:
            table_name: 表名（不含 source 前缀）
            full_refresh: 是否全量刷新（忽略 checkpoint）
            stop_event: 可选停止信号，用于优雅中断

        Returns:
            FetchResult
        """
        src_db = self._source_db_path

        # 检查源 DB 是否存在
        if not __import__("os").path.exists(src_db):
            return FetchResult(
                source_name=self.source_name,
                table_name=table_name,
                rows_inserted=0,
                success=False,
            )

        # 读取 checkpoint
        checkpoint = await self.get_checkpoint(table_name)
        last_key: str | None = None
        inc_col: str = self._incremental_column
        if checkpoint is not None:
            inc_col = checkpoint.incremental_column or self._incremental_column
            if not full_refresh:
                last_key = checkpoint.last_key

        # 连接源 DB 并查询
        src_conn = sqlite3.connect(src_db)
        src_conn.row_factory = sqlite3.Row

        try:
            # 验证表存在
            cursor = src_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table_name,),
            )
            if cursor.fetchone() is None:
                return FetchResult(
                    source_name=self.source_name,
                    table_name=table_name,
                    rows_inserted=0,
                    success=True,
                )

            # 构建查询
            if last_key is not None:
                rows_raw = src_conn.execute(
                    f'SELECT * FROM "{table_name}" WHERE "{inc_col}" > ?',
                    (last_key,),
                ).fetchall()
            else:
                rows_raw = src_conn.execute(
                    f'SELECT * FROM "{table_name}"'
                ).fetchall()

            rows = [dict(r) for r in rows_raw]

            # 检查停止信号
            if stop_event and stop_event.is_set():
                return FetchResult(
                    source_name=self.source_name,
                    table_name=table_name,
                    rows_inserted=0,
                    success=True,
                )

        finally:
            src_conn.close()

        # 写入目标 DB
        result = await self.upsert_rows(table_name, rows)

        # 更新 checkpoint
        if rows and result.success:
            new_key = str(rows[-1].get(inc_col, rows[-1].get("id", "")))
            await self.save_checkpoint(
                table_name,
                last_key=new_key,
                rows_added=result.rows_inserted,
            )

        return result

    # ━━━ 增量 WHERE 构建 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _build_incremental_where(
        self, checkpoint: CrawlCheckpoint | None
    ) -> tuple[str, dict[str, object]]:
        """根据 checkpoint 构建增量 WHERE 子句。

        Args:
            checkpoint: 采集检查点，None 表示全量

        Returns:
            (where_clause, params) —— 如 ("WHERE \"date\" > :_inc_key", {"_inc_key": "2024-01-01"})
            无 checkpoint 时返回 ("", {})
        """
        if checkpoint is None or checkpoint.last_key is None:
            return ("", {})

        col = checkpoint.incremental_column or self._incremental_column
        clause = f'WHERE "{col}" > :_inc_key'
        params: dict[str, object] = {"_inc_key": checkpoint.last_key}
        return (clause, params)

    # ━━━ 断点管理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_checkpoint(self, table_name: str) -> CrawlCheckpoint | None:
        """读取指定表的采集断点。

        Args:
            table_name: 表名（不含 source 前缀）

        Returns:
            CrawlCheckpoint 或 None（首次采集）
        """
        orm = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=self.source_name, table_name=table_name)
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

    async def save_checkpoint(
        self,
        table_name: str,
        last_key: str | None = None,
        rows_added: int = 0,
        extra_state: str | None = None,
    ) -> None:
        """保存（新增或更新）采集断点。

        Args:
            table_name: 表名（不含 source 前缀）
            last_key: 最后采集的关键字
            rows_added: 本次新增行数
            extra_state: 额外状态 JSON
        """
        orm = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=self.source_name, table_name=table_name)
            .first()
        )

        if orm is None:
            orm = CrawlCheckpointORM(
                source_name=self.source_name,
                table_name=table_name,
                total_rows=0,
            )
            self._session.add(orm)

        if last_key is not None:
            orm.last_key = last_key
        orm.last_fetched = datetime.utcnow()
        orm.total_rows += rows_added
        if extra_state is not None:
            orm.extra_state = extra_state
        orm.incremental_column = self._incremental_column

        self._session.commit()
        logger.debug(
            "Checkpoint saved: %s/%s, rows=%d, last_key=%s",
            self.source_name, table_name, orm.total_rows, last_key,
        )

    # ━━━ 数据写入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def upsert_rows(
        self,
        table_name: str,
        rows: list[dict[str, object]],
        *,
        id_column: str = "id",
    ) -> FetchResult:
        """批量 upsert 数据到 {source}_{table_name} 表。

        策略：
        1. 计算每行的 MD5 hash
        2. 查询已有 hash（排除重复）
        3. 批量 executemany INSERT 新行

        Args:
            table_name: 目标表名（不含 source 前缀）
            rows: 数据行列表
            id_column: 用于去重的列名（保留兼容，实际用 row_hash）

        Returns:
            FetchResult
        """
        start = time.monotonic()
        full_name = f"{self.source_name}_{table_name}"
        inserted = 0
        skipped = 0
        errors = 0

        if not rows:
            return FetchResult(
                source_name=self.source_name,
                table_name=table_name,
                rows_inserted=0,
                rows_skipped=0,
                rows_errors=0,
                duration_seconds=time.monotonic() - start,
                success=True,
            )

        try:
            # 计算每行的 hash
            row_hashes: list[str] = []
            for row in rows:
                row_hashes.append(self._compute_row_hash(row))

            # 查询已有的 hash（去重）
            existing_hashes: set[str] = set()
            try:
                hash_values = ",".join(f"'{h}'" for h in row_hashes)
                result = self._session.execute(
                    text(
                        f'SELECT row_hash FROM "{full_name}" '
                        f"WHERE row_hash IN ({hash_values})"
                    )
                ).fetchall()
                existing_hashes = {r[0] for r in result}
            except Exception:
                # 表可能不存在或没有 row_hash 列，跳过去重
                pass

            # 获取表列名
            cols_result = self._session.execute(
                text(f'PRAGMA table_info("{full_name}")')
            ).fetchall()
            existing_cols = {r[1] for r in cols_result} if cols_result else set()

            if not existing_cols:
                # 表不存在，创建表（基于第一行的键）
                if rows:
                    sample = rows[0]
                    col_defs = []
                    for key, val in sample.items():
                        col_type = _infer_sqlite_type(val)
                        col_defs.append(f'"{key}" {col_type}')
                    col_defs.append('"row_hash" TEXT')
                    create_sql = (
                        f'CREATE TABLE IF NOT EXISTS "{full_name}" '
                        f'({", ".join(col_defs)})'
                    )
                    self._session.execute(text(create_sql))
                    self._session.commit()
                    existing_cols = {str(k) for k in sample.keys()} | {"row_hash"}

            # 筛选新行（去重）
            new_rows: list[dict[str, object]] = []
            for idx, row in enumerate(rows):
                rh = row_hashes[idx]
                if rh in existing_hashes:
                    skipped += 1
                    continue
                # 只保留表中存在的列
                insert_data: dict[str, object] = {}
                for key, val in row.items():
                    if key in existing_cols:
                        insert_data[key] = val
                if "row_hash" in existing_cols:
                    insert_data["row_hash"] = rh
                if insert_data:
                    new_rows.append(insert_data)
                    existing_hashes.add(rh)  # 避免同批次重复

            # 批量 executemany INSERT
            if new_rows:
                col_names = sorted(new_rows[0].keys())
                quoted_cols = ", ".join(f'"{c}"' for c in col_names)
                placeholders = ", ".join(f":{c}" for c in col_names)
                insert_sql = (
                    f'INSERT INTO "{full_name}" ({quoted_cols}) '
                    f"VALUES ({placeholders})"
                )

                # 使用原始连接获取 cursor 做 executemany
                raw_conn = self._session.connection().connection
                try:
                    raw_conn.executemany(insert_sql, new_rows)
                    raw_conn.commit()
                    inserted = len(new_rows)
                except Exception as exc:
                    logger.warning(
                        "executemany failed for %s, falling back to row-by-row: %s",
                        full_name, exc,
                    )
                    # 回退到逐行插入
                    for insert_data in new_rows:
                        try:
                            self._session.execute(
                                text(insert_sql), insert_data
                            )
                            inserted += 1
                        except Exception as row_exc:
                            logger.warning(
                                "Failed to insert row into %s: %s",
                                full_name, row_exc,
                            )
                            errors += 1
                    self._session.commit()

        except Exception as exc:
            logger.exception("upsert_rows failed for %s: %s", full_name, exc)
            self._session.rollback()
            errors = len(rows)

        duration = time.monotonic() - start
        logger.info(
            "%s/%s: inserted=%d, skipped=%d, errors=%d, %.2fs",
            self.source_name, table_name, inserted, skipped, errors, duration,
        )

        return FetchResult(
            source_name=self.source_name,
            table_name=table_name,
            rows_inserted=inserted,
            rows_skipped=skipped,
            rows_errors=errors,
            duration_seconds=duration,
            success=(errors == 0),
        )

    # ━━━ 工具方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _compute_row_hash(row: dict[str, object]) -> str:
        """计算行的 MD5 hash（用于去重）。

        将行序列化为稳定的 JSON 字符串后取 MD5。
        """
        # 按 key 排序确保确定性
        stable = json.dumps(row, sort_keys=True, default=str, ensure_ascii=False)
        return hashlib.md5(stable.encode("utf-8")).hexdigest()

    def _full_table(self, table_name: str) -> str:
        """返回完整表名 {source}_{table_name}。"""
        return f"{self.source_name}_{table_name}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 工具函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _infer_sqlite_type(value: object) -> str:
    """根据 Python 值推断 SQLite 列类型。"""
    if value is None:
        return "TEXT"
    if isinstance(value, bool):
        return "INTEGER"
    if isinstance(value, int):
        return "INTEGER"
    if isinstance(value, float):
        return "REAL"
    if isinstance(value, (bytes, bytearray)):
        return "BLOB"
    return "TEXT"
