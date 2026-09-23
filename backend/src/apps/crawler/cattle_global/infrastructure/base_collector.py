"""数据采集器基类 —— 所有 43 个数据源采集器的抽象基类。

提供统一接口：
- collect() —— 默认实现：遍历 _TABLES，调用 _collect_table()
- _collect_table() —— 核心方法：读checkpoint → 验证源DB表存在 → 读取最新数据 → 更新checkpoint
- _source_db_path —— 通过 settings.DB_PATHS 自动定位源 DB
- _incremental_column —— 增量采集列名（子类可覆盖，默认 "date"）
- save_checkpoint() / get_checkpoint() —— 增量断点管理

子类只需：
1. 设置 source_name、source_type、_TABLES
2. （可选）覆盖 _incremental_column
3. （可选）覆盖 collect() 以自定义采集流程

注意：不再执行 upsert 写入 unified.db。
数据采集流程已简化为：_fetch_external() → 写源DB → 更新checkpoint → 完成。
API 查询改为 sqlite3 直连源 DB。
"""

from __future__ import annotations

import asyncio
import logging
import os as _os
import re as _re
import sqlite3
import time as _time
from abc import ABC
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint, FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.db.models.cattle_global.checkpoint import CrawlCheckpointORM
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

# ━━━ P1-7: 全局速率限制器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 44 个采集器并发调用 USDA/Eurostat/Comtrade 等外部 API，无速率限制会导致
# 429 限流和 IP 封禁。使用 asyncio.Semaphore 按全局并发限制。
# 速率限制值从 Pydantic settings.CATTLE_GLOBAL_RATE_LIMIT 读取，默认 5。

_RATE_LIMIT = settings.CATTLE_GLOBAL_RATE_LIMIT
_global_rate_semaphore = asyncio.Semaphore(_RATE_LIMIT)

logger.info("Global rate limiter initialized: max_concurrent=%d", _RATE_LIMIT)


# ━━━ success 判定共享 helper（2026-08-29「静默掉数据」事故修复）━━━━━━━━━━━━━━━━━━
#
# 事故复盘：各 collector 普遍用 `success=(result["errors"] == 0)` 判定成功，
# 于是「adapter 一行没写、errors 也是 0」的降级/空返回被判为 SUCCESS，
# crawl_log 出现 status='SUCCESS'、rows_inserted=0，前端一片绿而数据已经丢了
# （当日 FAS GATS id=383 即为此形态）。
#
# 本 helper 是 48 个采集器统一的成功判定口径（cattle_global 42 个 + shipping 6 个），
# 另加 country_adapter_base 这一共享国别适配器基类，取代散落各处的 `errors == 0`。

# skipped 显著异常阈值：skipped 达到该绝对值且多于实际写入行数时记告警。
_SKIPPED_ANOMALY_MIN: int = 50


def evaluate_fetch_success(
    *,
    inserted: int,
    skipped: int = 0,
    errors: int = 0,
    updated: int = 0,
    full_refresh: bool = False,
    is_first_fetch: bool = False,
    source_name: str = "",
) -> tuple[bool, str | None]:
    """统一判定一次采集是否成功，返回 ``(success, error_message)``。

    判定语义（严格按 2026-08-29 事故复盘结论）：

    1. ``errors > 0`` → FAILED（与历史行为一致）。
    2. ``errors == 0`` 且 **全量(fullRefresh) 或 首次抓取** 且 **一行未写**
       → **FAILED**。这是"静默掉数据"的核心形态：全量重采本应产出数据，
       0 行 + 0 错误只可能是上游/降级路径静默返回了空，不能报绿。
    3. ``errors == 0`` 且 **增量采集** 且 一行未写 → **SUCCESS**。
       上游无新数据属正常。此语义由 2026-08-28 三国 Comtrade 适配器
       （commit d23983c4）确立，此处必须保持一致，不得误报。
    4. ``skipped`` 显著异常（达到 ``_SKIPPED_ANOMALY_MIN`` 且多于实际写入）
       → 仍判 SUCCESS，但写入 error_message 告警（success=True 时携带
       error_message 是本仓库既有惯例，见 collect() 的 SKIPPED 分支）。

    Args:
        inserted: adapter 报告的新插入行数
        skipped: 因去重/断点跳过而未写入的行数
        errors: adapter 报告的错误行数
        updated: 因幂等 upsert 覆盖的行数（与 inserted 合计为"实际写入"）
        full_refresh: 本次是否为全量重采
        is_first_fetch: 本次是否为首次抓取（源表原本为空）
        source_name: 数据源名，仅用于日志/错误文案定位

    Returns:
        ``(success, error_message)`` —— error_message 为 None 表示无异常可报。
    """
    prefix = f"[{source_name}]" if source_name else ""
    written = inserted + updated

    # 1. 有错误行 → 失败（沿用历史语义，但补上可读的 error_message）
    if errors > 0:
        return False, (
            f"{source_name}: {errors} row error(s) during fetch "
            f"(inserted={inserted}, updated={updated}, skipped={skipped})"
        )

    # 2. 全量/首次抓取 0 写入 0 错误 → 判失败（静默掉数据守卫）
    if written == 0 and (full_refresh or is_first_fetch):
        mode = "fullRefresh" if full_refresh else "first fetch"
        msg = (
            f"SILENT-ZERO-GUARD: {source_name} {mode} wrote 0 rows with 0 errors "
            f"(skipped={skipped}). A full/first fetch that writes nothing is treated as "
            f"FAILURE — upstream most likely returned no data silently."
        )
        logger.error("%s %s", prefix, msg)
        return False, msg

    # 3. 增量 0 写入 → 正常（上游无新数据），落到这里即 SUCCESS
    # 4. skipped 异常偏多 → 仍成功，但写 error_message + 日志告警
    if skipped >= _SKIPPED_ANOMALY_MIN and skipped > written:
        msg = (
            f"HIGH-SKIP-RATIO: {source_name} skipped={skipped} vs written={written}. "
            f"Upstream may be returning unchanged or duplicate data — verify the source "
            f"is still live and the incremental window is correct."
        )
        logger.warning("%s %s", prefix, msg)
        return True, msg

    return True, None


class BaseCollector(ABC):  # noqa: B024 — 基类提供默认实现，子类可选覆盖
    """数据采集器基类。

    所有 43 个数据源采集器继承此类，统一：
    - 源 DB 定位（_source_db_path → settings.DB_PATHS）
    - 增量采集逻辑（_collect_table）
    - 断点管理（save_checkpoint / get_checkpoint）
    - 错误处理模式

    注意：不再包含 upsert_rows() 方法。
    数据流已简化为：_fetch_external() → 写源DB → 更新checkpoint → 完成。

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

    # 数据更新频率。子类覆盖以启用智能调度（skip-if-not-due）。
    # 格式: "daily" | "weekly:MON" | "monthly:15" | "16days" | "semiannual:1,7" | "annual:3"
    # 默认 "daily" — 每次都跑（向后兼容）。
    _update_frequency: str = "daily"

    # P2-6: 外部化超时时间，从 Pydantic settings.CATTLE_GLOBAL_FETCH_TIMEOUT 读取默认值，
    # 子类可覆盖（如 Playwright 类采集器设置 1200）。
    _fetch_timeout: int = settings.CATTLE_GLOBAL_FETCH_TIMEOUT

    @property
    def _incremental_column(self) -> str:
        """增量采集列名，子类可覆盖。

        默认 "date"，适用于大多数以日期为增量维度的数据源。
        对于无 date 列的表，子类可覆盖为 "rowid"。
        """
        return "date"

    # 每表增量列覆盖：table_name → 列名。未配置的表回退到 _incremental_column。
    # 用于同一数据源内不同表使用不同日期列的场景（如 canada：StatCan 表用 REF_DATE、
    # AAFC 周度用 end_dt、AAFC 月度用 month）。
    _incremental_columns: dict[str, str] = {}

    def _resolve_incremental_column(self, table_name: str) -> str:
        """解析指定表的增量列名（每表覆盖优先，回退到 _incremental_column）。"""
        return self._incremental_columns.get(table_name, self._incremental_column)

    @property
    def _source_db_path(self) -> str:
        """源 SQLite 数据库路径。

        通过 settings.DB_PATHS 自动映射，无需子类硬编码。
        """
        db_path = settings.DB_PATHS.get(self.source_name)
        if db_path is None:
            raise ValueError(f"Source '{self.source_name}' not found in settings.DB_PATHS")
        return str(db_path)

    # ━━━ 智能调度 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def should_collect(self, now: datetime | None = None) -> tuple[bool, str]:
        """判断当前时间是否应执行采集。

        基于 _update_frequency 和系统当前日期，判断数据源是否到达更新窗口。
        向后兼容：_update_frequency="daily" 的子类始终返回 True。

        Args:
            now: 可选当前时间（测试用），默认 datetime.now()

        Returns:
            (should_run: bool, reason: str) — True 表示应采集，reason 说明原因。
        """
        if now is None:
            now = datetime.now()

        freq = self._update_frequency

        # 日度：始终运行
        if freq == "daily":
            return True, "daily update"

        # 周度：指定星期几运行
        if freq.startswith("weekly:"):
            parts = freq.split(":", 1)
            if len(parts) == 2:
                target_day = parts[1].upper()  # "MON", "TUE", etc.
                day_map = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}
                if target_day in day_map and now.weekday() == day_map[target_day]:
                    return True, f"weekly on {target_day}"
                return False, f"weekly: waiting for {target_day} (today is {now.strftime('%a').upper()})"

        # 月度：指定每月几号运行
        if freq.startswith("monthly:"):
            parts = freq.split(":", 1)
            if len(parts) == 2:
                try:
                    target_day = int(parts[1])
                    if now.day == target_day:
                        return True, f"monthly on day {target_day}"
                    return False, f"monthly: waiting for day {target_day} (today is day {now.day})"
                except ValueError:
                    pass

        # 16 天周期：从 epoch 算起每 16 天
        if freq == "16days":
            from datetime import date

            epoch = date(2020, 1, 1)
            days_since = (now.date() - epoch).days
            if days_since % 16 == 0:
                return True, "16-day cycle"
            return False, f"16-day cycle: next in {(16 - days_since % 16)} days"

        # 半年度：指定月份运行 (如 "semiannual:1,7")
        if freq.startswith("semiannual:"):
            parts = freq.split(":", 1)
            if len(parts) == 2:
                target_months = {int(m) for m in parts[1].split(",") if m.strip().isdigit()}
                if now.month in target_months and now.day == 15:
                    return True, f"semiannual in month {now.month}"
                return False, f"semiannual: waiting for month {sorted(target_months)} day 15"

        # 年度：指定月份运行 (如 "annual:3")
        if freq.startswith("annual:"):
            parts = freq.split(":", 1)
            if len(parts) == 2:
                try:
                    target_month = int(parts[1])
                    if now.month == target_month and now.day == 15:
                        return True, f"annual in month {target_month}"
                    return False, f"annual: waiting for month {target_month} day 15"
                except ValueError:
                    pass

        # 未知频率：始终运行（安全默认）
        logger.warning(
            "%s: unknown _update_frequency='%s', defaulting to daily",
            self.source_name,
            freq,
        )
        return True, f"unknown frequency '{freq}', defaulting to daily"

    # ━━━ 构造 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def __init__(self, db_session: Session | None = None) -> None:
        self._session = db_session

    # ━━━ 外部数据获取钩子（子类可覆盖）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _is_first_fetch(self) -> bool:
        """判断本次是否为「首次抓取」——源 DB 不存在，或 ``_TABLES`` 全部为空。

        供 :func:`evaluate_fetch_success` 的「静默掉数据」守卫使用：首次抓取本应
        产出数据，0 行 0 错误只可能是上游/降级路径静默返回了空，不能报绿。

        实现要点（刻意保持轻量，不引入注册表/抽象层）：

        - 只读本地 sqlite，逐表 ``SELECT EXISTS(... LIMIT 1)``，命中非空表立即
          短路返回，正常路径只需 1 次查询；
        - 在 ``_fetch_external`` 之后调用也成立：若本次真的写入了行，
          ``inserted > 0`` 守卫本就不触发；若仍未写入，表依旧为空 → 判首次；
        - 任何异常（DB 缺失 / 表不存在 / 路径未配置）一律按「首次抓取」返回，
          既不打断采集流程，也让守卫在拿不到证据时偏向严格侧（宁可报警）。

        Returns:
            True 表示应视为首次抓取。
        """
        try:
            src_db = self._source_db_path
        except Exception:
            logger.debug("%s: _source_db_path unresolved, treating as first fetch", self.source_name)
            return True

        if not _os.path.exists(src_db):
            return True
        if not self._TABLES:
            return False

        conn: sqlite3.Connection | None = None
        try:
            conn = sqlite3.connect(f"file:{src_db}?mode=ro", uri=True, timeout=5)
            for tbl in self._TABLES:
                safe = self._safe_table_name(tbl)
                row = conn.execute(f'SELECT EXISTS(SELECT 1 FROM "{safe}" LIMIT 1)').fetchone()
                if row and row[0]:
                    return False  # 已有数据 → 非首次
            return True
        except Exception:
            logger.debug(
                "%s: _is_first_fetch probe failed, treating as first fetch",
                self.source_name,
                exc_info=True,
            )
            return True
        finally:
            if conn is not None:
                conn.close()

    async def _fetch_external(self, full_refresh: bool = False, stop_event: asyncio.Event | None = None) -> FetchResult:
        """从外部 API/链接拉取最新数据并写入源 DB。

        子类覆盖此方法以实现：
        - REST API 调用 → 解析 JSON → 写入源 DB
        - CSV/XLSX 文件下载 → 解析 → 写入源 DB
        - 网页爬取 → 数据提取 → 写入源 DB

        默认实现为空操作（假设源 DB 已由外部进程维护）。

        Args:
            full_refresh: 是否全量刷新（忽略增量 checkpoint）
            stop_event: 停止信号，子类应在 HTTP 请求循环中检查并提前退出

        Returns:
            FetchResult（通常返回 rows_inserted=0 表示跳过）
        """
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=0,
            success=True,
        )

    def _error_result(
        self,
        e: Exception,
        url: str | None = None,
        status: int | None = None,
        **kw: object,
    ) -> FetchResult:
        """构造结构化失败结果（R2：采集失败详情结构化）。

        所有采集器/适配器的 ``except Exception`` 返回 ``success=False`` 的路径
        应统一调用此方法，确保：

        1. ``error_message`` 永不 None —— 格式 ``f"{type(e).__name__}: {e}"``，
           与日志中的异常类型对齐，入库后可检索/告警；
        2. 附带结构化字段 ``exception_type`` / ``http_status_code`` / ``upstream_url``，
           供 crawl_log / 健康检查 / 前端展示真实失败原因；
        3. 不再出现"只设 success=False 却不填 error_message"的空洞失败。

        找不到 URL / HTTP 状态时可省略对应参数（保持 None）。

        Args:
            e: 捕获的异常
            url: 上游请求 URL（可选）
            status: 上游 HTTP 状态码（可选）
            **kw: 其他 FetchResult 字段覆盖（如 table_name）

        Returns:
            FetchResult(success=False, error_message=..., exception_type=..., ...)
        """
        return FetchResult(
            source_name=self.source_name,
            table_name=kw.pop("table_name", "all"),
            rows_inserted=0,
            rows_errors=1,
            success=False,
            error_message=f"{type(e).__name__}: {e}",
            exception_type=type(e).__name__,
            http_status_code=status,
            upstream_url=url,
            **kw,  # type: ignore[arg-type]
        )

    # ━━━ 采集入口（默认实现，子类可覆盖）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def collect(self, **kwargs: object) -> FetchResult:
        """执行数据采集 —— 先拉外部数据 → 再遍历表更新 checkpoint。

        流程：
        1. _fetch_external() —— 从外部 API/链接拉取数据写入源 DB
        2. 遍历 _TABLES，逐表 _collect_table() 验证并更新 checkpoint

        注意：不再将数据写入 unified.db，只验证源 DB 并更新 checkpoint。

        Args:
            **kwargs:
                table_name: 单表采集时指定表名，"all" 表示全量
                full_refresh: 是否全量刷新（忽略 checkpoint）

        Returns:
            FetchResult
        """
        table_name = str(kwargs.get("table_name", "all"))
        full_refresh = bool(kwargs.get("full_refresh", False))
        stop_event = kwargs.get("stop_event")  # asyncio.Event | None

        # ━━ SKIPPED 源前置跳过（2026-08-27 治理）━━
        # 用户决策主动跳过的源（如韩国 KOSIS）不在 source_catalog 标 PENDING，
        # 而是 SKIPPED；此处识别后直接返回 success=True 的跳过结果，
        # 避免 KoreaCollector 仍尝试采集并无数据诚实失败、污染健康检查。
        # 方法内 import 规避与 source_catalog→collectors→base_collector 的循环依赖。
        # 方法内 import 规避循环依赖；导入失败（如 _SUPPLEMENT 写错）不应
        # 拖垮全部 43 个 collect() —— 兜底跳过 SKIPPED 判定，按正常路径继续。
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.source_catalog import (
                SourceStatus,
                get_source_spec,
            )
        except Exception:  # noqa: BLE001
            logger.warning(
                "Collector [%s]: source_catalog import failed, skipping SKIPPED pre-check",
                self.source_name,
                exc_info=True,
            )
            get_source_spec = None
            SourceStatus = None

        if get_source_spec is not None and SourceStatus is not None:
            _spec = get_source_spec(self.source_name)
            if _spec is not None and _spec.status == SourceStatus.SKIPPED:
                logger.info(
                    "Collector [%s]: source marked SKIPPED in source_catalog, skipping collect",
                    self.source_name,
                )
                return FetchResult(
                    source_name=self.source_name,
                    table_name="all",
                    rows_inserted=0,
                    success=True,
                    error_message="SKIPPED by source_catalog (user-decision, no collection attempted)",
                )

        _start_time = _time.time()
        logger.info(
            "Collector [%s]: starting collect (table=%s, full_refresh=%s)",
            self.source_name,
            table_name,
            full_refresh,
        )

        # 阶段 1：从外部拉取数据 → 写入源 DB（600s 超时保护）
        # 注意：不向 _fetch_external 传递 stop_event，因为子类签名不统一。
        # stop_event 仍传给 _collect_table 用于优雅中断。
        # P1-7: 通过全局 semaphore 限制外部 API 并发数，避免 429 限流。
        try:
            async with _global_rate_semaphore:
                external_result = await asyncio.wait_for(
                    self._fetch_external(full_refresh=full_refresh),
                    timeout=self._fetch_timeout,
                )
        except asyncio.TimeoutError:
            _elapsed = _time.time() - _start_time
            logger.error(
                "%s: _fetch_external timed out after %ds (%.2fs)",
                self.source_name,
                self._fetch_timeout,
                _elapsed,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="all",
                rows_inserted=0,
                rows_skipped=0,
                rows_errors=1,
                success=False,
                error_message=f"External fetch timed out after {self._fetch_timeout} seconds",
            )

        if not external_result.success:
            _elapsed = _time.time() - _start_time
            logger.error(
                "%s: external fetch failed, aborting collect (%.2fs)",
                self.source_name,
                _elapsed,
            )
            # 子类 _fetch_external 常只设 success=False 而不填 error_message，
            # 导致 job/UI 只显示无意义的 "External fetch failed"。
            # 这里补默认错误信息，至少暴露 errors/inserted/skipped 计数。
            if not external_result.error_message:
                external_result.error_message = (
                    f"fetch failed: {external_result.rows_errors} rows error, "
                    f"{external_result.rows_inserted} inserted, {external_result.rows_skipped} skipped"
                )
            return external_result

        # 阶段 2：遍历表，验证源 DB 并更新 checkpoint
        if table_name != "all":
            result = await self._collect_table(table_name, full_refresh=full_refresh, stop_event=stop_event)
            _elapsed = _time.time() - _start_time
            logger.info(
                "Collector [%s]: completed single table '%s' — inserted=%d, skipped=%d, errors=%d (%.2fs)",
                self.source_name,
                table_name,
                result.rows_inserted,
                result.rows_skipped,
                result.rows_errors,
                _elapsed,
            )
            self._publish_crawl_completed(result)
            return result

        total = FetchResult(source_name=self.source_name, table_name="all", success=True)
        total.rows_inserted += external_result.rows_inserted
        total.rows_updated += external_result.rows_updated
        total.rows_skipped += external_result.rows_skipped
        total.rows_errors += external_result.rows_errors
        total.duration_seconds += external_result.duration_seconds

        for tbl in self._TABLES:
            if stop_event and stop_event.is_set():
                logger.warning(
                    "Collector [%s]: stop requested, skipping remaining tables",
                    self.source_name,
                )
                break
            r = await self._collect_table(tbl, full_refresh=full_refresh, stop_event=stop_event)
            total.rows_inserted += r.rows_inserted
            total.rows_updated += r.rows_updated
            total.rows_skipped += r.rows_skipped
            total.rows_errors += r.rows_errors
            total.duration_seconds += r.duration_seconds
            logger.debug(
                "Collector [%s]: table '%s' — inserted=%d, updated=%d, skipped=%d, errors=%d",
                self.source_name,
                tbl,
                r.rows_inserted,
                r.rows_updated,
                r.rows_skipped,
                r.rows_errors,
            )
            if not r.success:
                total.success = False

        _elapsed = _time.time() - _start_time
        logger.info(
            "Collector [%s]: collect all done — total inserted=%d, updated=%d, skipped=%d, errors=%d (%.2fs)",
            self.source_name,
            total.rows_inserted,
            total.rows_updated,
            total.rows_skipped,
            total.rows_errors,
            _elapsed,
        )
        self._publish_crawl_completed(total)
        return total

    def _publish_crawl_completed(self, result: FetchResult) -> None:
        """采集完成发布 CRAWL_COMPLETED 事件（ADR-025 试点）。

        防御性：发布失败绝不拖累采集主流程；event_bus 自身也已隔离 handler 异常。
        """
        try:
            from backend.src.shared.core.events import DomainEvent, EventType, event_bus

            event_bus.publish(
                DomainEvent(
                    type=EventType.CRAWL_COMPLETED,
                    aggregate_id=self.source_name,
                    payload={
                        "table_name": result.table_name,
                        "rows_inserted": result.rows_inserted,
                        "rows_updated": result.rows_updated,
                        "rows_skipped": result.rows_skipped,
                        "rows_errors": result.rows_errors,
                        "success": result.success,
                    },
                )
            )
        except Exception:  # noqa: BLE001
            logger.debug(
                "Collector [%s]: CRAWL_COMPLETED 发布跳过（事件总线不可用）",
                self.source_name,
                exc_info=True,
            )

    # ━━━ 核心：单表采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _collect_table(
        self,
        table_name: str,
        *,
        full_refresh: bool = False,
        stop_event: asyncio.Event | None = None,
    ) -> FetchResult:
        """验证源 DB 中表存在并更新 checkpoint。

        流程：
        1. 检查源 DB 是否存在
        2. 读取 checkpoint（增量模式）
        3. 验证源 DB 中表存在
        4. 读取最新数据以确定增量位置
        5. 更新 checkpoint

        注意：不再执行 upsert_rows 写入 unified.db。
        数据保留在源 DB 中，API 通过 sqlite3 直连查询。

        Args:
            table_name: 表名（不含 source 前缀）
            full_refresh: 是否全量刷新（忽略 checkpoint）
            stop_event: 可选停止信号，用于优雅中断

        Returns:
            FetchResult（rows_inserted 反映 _fetch_external 写入的行数）
        """
        src_db = self._source_db_path

        # 检查源 DB 是否存在
        if not _os.path.exists(src_db):
            logger.warning("%s: source DB not found at %s", self.source_name, src_db)
            return FetchResult(
                source_name=self.source_name,
                table_name=table_name,
                rows_inserted=0,
                success=False,
                error_message=f"Source DB not found at {src_db}",
            )

        # 读取 checkpoint
        checkpoint = await self.get_checkpoint(table_name)
        inc_col: str = self._resolve_incremental_column(table_name)
        if checkpoint is not None:
            inc_col = checkpoint.incremental_column or inc_col
            if not full_refresh:
                # 增量模式：adapter 层根据 checkpoint.last_key 过滤源数据，
                # collector 读取 adapter 已过滤后的输出。
                logger.debug(
                    "%s: incremental mode for table '%s', last_key=%s",
                    self.source_name,
                    table_name,
                    checkpoint.last_key,
                )

        # 连接源 DB 并验证表存在 + 读取最新数据
        src_conn = sqlite3.connect(src_db, timeout=30)
        src_conn.execute("PRAGMA journal_mode=WAL")
        src_conn.execute("PRAGMA synchronous=OFF")
        src_conn.execute("PRAGMA foreign_keys=ON")
        src_conn.row_factory = sqlite3.Row

        try:
            # 验证表存在
            cursor = src_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table_name,),
            )
            if cursor.fetchone() is None:
                logger.warning(
                    "%s: table '%s' not found in source DB, skipping",
                    self.source_name,
                    table_name,
                )
                return FetchResult(
                    source_name=self.source_name,
                    table_name=table_name,
                    rows_inserted=0,
                    success=True,
                )

            # 检查停止信号
            if stop_event and stop_event.is_set():
                return FetchResult(
                    source_name=self.source_name,
                    table_name=table_name,
                    rows_inserted=0,
                    success=True,
                )

            # ━━━ 数据清洗（P1-5：从 data-cleaner.ts 迁移到后端）━━━━
            # 在 adapter 写入源 DB 后、更新 checkpoint 前执行清洗。
            # 清洗规则定义在 infrastructure/shared/data_cleaner.py。
            #
            # P1-12: 清洗 + checkpoint 在同一 sqlite3 事务中原子提交。
            # 如果 checkpoint 写入失败，整个事务回滚，清洗操作也一并撤销。
            new_key: str | None = None
            row_count: int = 0
            safe_table = self._safe_table_name(table_name)

            src_conn.execute("BEGIN")
            try:
                cleaned_count = self._clean_source_table(src_conn, table_name)
                if cleaned_count < 0:
                    # 清洗失败（返回值 -1），回滚事务并跳过 checkpoint 更新
                    src_conn.rollback()
                    logger.error(
                        "%s: cleaning failed for table '%s', skipping checkpoint update",
                        self.source_name,
                        table_name,
                    )
                    return FetchResult(
                        source_name=self.source_name,
                        table_name=table_name,
                        rows_inserted=0,
                        success=False,
                        error_message=f"Cleaning failed for table '{table_name}'",
                    )
                if cleaned_count > 0:
                    logger.debug(
                        "%s: cleaned %d rows in table '%s'",
                        self.source_name,
                        cleaned_count,
                        table_name,
                    )

                # 读取最新数据以确定增量位置
                safe_inc_col = self._safe_identifier(inc_col, fallback="date")
                if safe_inc_col != inc_col:
                    logger.warning(
                        "%s: inc_col '%s' failed identifier validation, falling back to 'date'",
                        self.source_name,
                        inc_col,
                    )

                # 列存在性守卫：SQLite 会把查询中不存在的列名当字符串字面量返回
                # （SELECT MAX("date") 在无 date 列的表上返回 'date'），导致 checkpoint
                # last_key 被写成列名字符串、FUTURE DATE 误报。配置的增量列不存在时，
                # 探测表中真实日期列；仍无则跳过 checkpoint/FUTURE DATE 逻辑。
                _table_cols = {r[1] for r in src_conn.execute(f'PRAGMA table_info("{safe_table}")').fetchall()}
                if safe_inc_col not in _table_cols:
                    _detected = next(
                        (
                            c
                            for c in (
                                "REF_DATE",
                                "ref_date",
                                "end_dt",
                                "date",
                                "fecha",
                                "period_norm",
                                "calendar_date",
                                "report_date",
                                "week_ending",
                                "time",
                            )
                            if c in _table_cols
                        ),
                        None,
                    )
                    if _detected:
                        logger.debug(
                            "%s: inc_col '%s' not in table '%s', using detected '%s'",
                            self.source_name,
                            safe_inc_col,
                            table_name,
                            _detected,
                        )
                        safe_inc_col = _detected
                    else:
                        logger.warning(
                            "%s: no usable incremental column for table '%s', skipping checkpoint update",
                            self.source_name,
                            table_name,
                        )
                        safe_inc_col = None

                if safe_inc_col is not None:
                    row = src_conn.execute(
                        f'SELECT "{safe_inc_col}" FROM "{safe_table}" ORDER BY "{safe_inc_col}" DESC LIMIT 1'
                    ).fetchone()

                    if row is not None and row[0] is not None:
                        new_key = str(row[0])
                        # 获取总行数
                        count_row = src_conn.execute(f'SELECT COUNT(*) FROM "{safe_table}"').fetchone()
                        row_count = count_row[0] if count_row else 0

                    # ━━━ P1-12: Checkpoint 写入源 DB 事务内 ━━━
                    # 在清洗事务中原子写入 checkpoint，
                    # 确保清洗成功 ↔ checkpoint 更新 原子化。
                    if new_key is not None:
                        self._upsert_checkpoint_in_src_db(src_conn, self.source_name, table_name, new_key, row_count)

                # ── 数据时效性检查 ──
                # 采集完成后检查各表最新日期，滞后超过阈值时发出明确告警
                # 用于区分"上游无新数据"vs"采集器失败"两种状态
                _staleness_warned = False
                if safe_inc_col is not None:
                    try:
                        max_date_row = src_conn.execute(f'SELECT MAX("{safe_inc_col}") FROM "{safe_table}"').fetchone()
                        if max_date_row and max_date_row[0]:
                            max_date_str = str(max_date_row[0])[:10]  # YYYY-MM-DD
                            try:
                                from datetime import datetime as _dt

                                max_dt = _dt.strptime(max_date_str, "%Y-%m-%d")
                                now = _dt.now()
                                months_behind = (now.year - max_dt.year) * 12 + (now.month - max_dt.month)
                                if months_behind >= 6:
                                    logger.warning(
                                        "STALENESS: %s.%s — latest date %s (%d months behind). "
                                        "This may indicate upstream data not yet published or collector failure.",
                                        self.source_name,
                                        table_name,
                                        max_date_str,
                                        months_behind,
                                    )
                                    _staleness_warned = True
                                elif months_behind >= 3:
                                    logger.info(
                                        "STALENESS: %s.%s — latest date %s (%d months behind, monitoring)",
                                        self.source_name,
                                        table_name,
                                        max_date_str,
                                        months_behind,
                                    )
                            except (ValueError, TypeError):
                                logger.debug(
                                    "STALENESS date parse failed for %s.%s (non-fatal)",
                                    self.source_name,
                                    table_name,
                                    exc_info=True,
                                )
                    except Exception:
                        logger.warning(
                            "STALENESS check failed for %s.%s — monitoring signal lost (non-fatal)",
                            self.source_name,
                            table_name,
                            exc_info=True,
                        )

                # ── 未来日期守卫（2026-08-27 数据真实性红线）──
                # 对明显未来值（> today+30 天）记 warning，不做破坏性删除
                # （存量数据修复由数据 worker 负责）。含 is_forecast 列的年度
                # 预测表（如 OECD 消费预测）视为合法场景，跳过告警。
                if safe_inc_col is not None:
                    try:
                        from datetime import timedelta as _timedelta

                        _now_dt = datetime.now()
                        _future_threshold = (_now_dt + _timedelta(days=30)).date().isoformat()
                        _has_forecast_col = any(
                            r[1] == "is_forecast" for r in src_conn.execute(f'PRAGMA table_info("{safe_table}")')
                        )
                        if not _has_forecast_col:
                            _future_row = src_conn.execute(
                                f'SELECT MAX("{safe_inc_col}") FROM "{safe_table}" WHERE "{safe_inc_col}" > ?',
                                (_future_threshold,),
                            ).fetchone()
                            if _future_row and _future_row[0] is not None:
                                logger.warning(
                                    "FUTURE DATE: %s.%s has date %s > today+30d (%s). "
                                    "Data may be mislabeled or unit-converted incorrectly.",
                                    self.source_name,
                                    table_name,
                                    str(_future_row[0])[:10],
                                    _future_threshold,
                                )
                    except Exception:
                        logger.debug(
                            "FUTURE DATE check failed for %s.%s (non-fatal)",
                            self.source_name,
                            table_name,
                            exc_info=True,
                        )

                # 清洗 + checkpoint 一起原子提交
                src_conn.commit()

            except Exception:
                src_conn.rollback()
                raise

        finally:
            src_conn.close()

        # ━━━ P1-12: Checkpoint 双写 —— 同步到 unified.db ━━━
        # 源 DB 的 crawl_checkpoint 已在事务中原子提交（上面）。
        # 这里同步一份到 unified.db 供 API 查询使用，非事务关键路径。
        # 如果 unified.db 写入失败，不影响采集结果（源 DB checkpoint 已生效）。
        if new_key is not None:
            await self._save_checkpoint_with_retry(
                table_name,
                last_key=new_key,
                total_rows=row_count,
            )

        # 计算实际新增行数（与 checkpoint 中的上次行数对比）
        rows_added = 0
        if checkpoint is not None and checkpoint.total_rows > 0:
            # P1-12: 允许负值，防止外部数据清理导致 rows_added 始终为 0
            rows_added = row_count - checkpoint.total_rows
        elif new_key is not None:
            rows_added = row_count  # 首次采集，全部算新增

        return FetchResult(
            source_name=self.source_name,
            table_name=table_name,
            rows_inserted=rows_added,
            success=True,
        )

    # ━━━ 安全工具方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _safe_table_name(table_name: str) -> str:
        """净化表名，移除 SQL 注入字符并通过白名单验证。

        Args:
            table_name: 原始表名

        Returns:
            清理后的表名

        Raises:
            ValueError: 表名不合法
        """
        cleaned = table_name.replace('"', "").replace(";", "").replace("'", "")
        if not _re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", cleaned):
            raise ValueError(f"Invalid table name: {table_name!r}")
        return cleaned

    @staticmethod
    def _safe_identifier(identifier: str, *, fallback: str = "date") -> str:
        """验证标识符是否为合法 SQL 标识符，不合法时返回回退值。

        Args:
            identifier: 要验证的标识符（列名等）
            fallback: 验证失败时的回退值

        Returns:
            合法标识符或回退值
        """
        if _re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", identifier):
            return identifier
        return fallback

    @staticmethod
    def _detect_conflict_columns(
        conn: sqlite3.Connection,
        table_name: str,
        available_cols: list[str],
    ) -> list[str] | None:
        """探测可用于 ON CONFLICT 的唯一键列（清洗 upsert 用）。

        优先级：
        1. row_hash 唯一索引（业务自然键，最稳）
        2. 其他唯一索引（排除 id，且列都在待写入列中）
        3. id INTEGER PRIMARY KEY（rowid 别名，index_list 不列出，需查 table_info）

        Args:
            conn: SQLite 连接
            table_name: 目标表名
            available_cols: 待写入行的列名列表（清洗后行 keys）

        Returns:
            冲突键列名列表；无可用唯一键时返回 None
        """
        unique_indexes: list[list[str]] = []
        try:
            cur = conn.execute(f'PRAGMA index_list("{table_name}")')
            for row in cur.fetchall():
                if not row[2]:  # 非唯一索引
                    continue
                idx_name = row[1]
                cur2 = conn.execute(f'PRAGMA index_info("{idx_name}")')
                cols = [r[2] for r in cur2.fetchall()]
                if cols:
                    unique_indexes.append(cols)
        except Exception:
            unique_indexes = []

        # 1. row_hash 唯一索引
        for cols in unique_indexes:
            if cols == ["row_hash"]:
                return cols

        # 2. 业务唯一键（不含 id，且列都出现在待写入行中）
        for cols in unique_indexes:
            if "id" not in cols and all(c in available_cols for c in cols):
                return cols

        # 3. id INTEGER PRIMARY KEY（rowid 别名）
        try:
            tinfo = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
            for r in tinfo:
                if r[5] and r[1] == "id" and str(r[2]).upper().startswith("INTEGER"):
                    return ["id"]
        except Exception:
            pass

        return None

    # ━━━ 数据清洗（P1-5：从前端 data-cleaner.ts 迁移）━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _clean_source_table(self, src_conn: sqlite3.Connection, table_name: str) -> int:
        """对源 DB 中的表应用数据清洗规则。

        清洗规则定义在 infrastructure/shared/data_cleaner.py。
        如果 (source_name, table_name) 没有匹配的规则，此方法为空操作。

        清洗流程：
        1. 读取表中所有行（多源表仅读 self.source_name 所属行）
        2. 应用 apply_cleaning()
        3. 如果有变更，按唯一键做 upsert 覆盖写回 —— 绝不先 DELETE

        安全语义（2026-08-29 数据清空事故后强化）：
        本方法为纯增量 upsert，任何情况下都不删除既有行。清洗结果缺行
        （上游返回不完整）或清洗结果为空（规则误伤）时，旧数据原样保留。

        注意：调用者负责管理事务。此方法不自行 COMMIT/ROLLBACK，
        由 _collect_table 统一控制清洗 + checkpoint 更新的原子性。

        Args:
            src_conn: 源 DB 的 sqlite3 连接（调用者已开启事务）
            table_name: 表名

        Returns:
            清洗（upsert）的行数；0 表示无清洗规则、无变更，
            或清洗结果为空而触发的防丢数据保护（此时不写库）
        """
        # 先检查是否有适用的清洗规则（快速路径：不读取数据）
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.data_cleaner import (
            CLEANING_RULES,
            apply_cleaning,
        )

        has_rules = any(
            rule_source == self.source_name and rule_table == table_name
            for rule_source, rule_table, _ in CLEANING_RULES
        )
        if not has_rules:
            return 0

        # 探测表是否含 source 列：区分「多源表」与「遗留单源表」。
        # 多源表只能读取并 upsert self.source_name 所属行，绝不触碰其他数据源的行
        # （铁律：scoped 读写；本方法无 DELETE，其他源的行不会被删除）。
        _tinfo = src_conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        _has_source_col = any(r[1] == "source" for r in _tinfo)

        # 读取数据（多源表仅取本源行，避免清洗/重写其他数据源写入的行）
        src_conn.row_factory = sqlite3.Row
        if _has_source_col:
            rows_raw = src_conn.execute(
                f'SELECT * FROM "{table_name}" WHERE source = ?', (self.source_name,)
            ).fetchall()
        else:
            rows_raw = src_conn.execute(f'SELECT * FROM "{table_name}"').fetchall()
        if not rows_raw:
            return 0

        # 转换为 dict 列表
        rows: list[dict] = [dict(r) for r in rows_raw]

        # 应用清洗
        cleaned = apply_cleaning(self.source_name, table_name, rows)

        # 检查是否有变更：比较行数 + 对所有行的 keys 做深度比较
        changed = len(cleaned) != len(rows_raw)
        if not changed and rows and cleaned:
            # 行数相同，检查所有行的 keys 并集是否有变化
            orig_all_keys: set[str] = set()
            for r in rows:
                orig_all_keys.update(r.keys())
            cleaned_all_keys: set[str] = set()
            for r in cleaned:
                cleaned_all_keys.update(r.keys())
            if orig_all_keys != cleaned_all_keys:
                changed = True
        if not changed:
            return 0

        # 有变更：清洗规则确实改变了数据。改为「纯 upsert、无 DELETE」——
        # 铁律：任何写入路径不得先清空目标数据表；清洗失败/规则误伤时旧数据必须原样保留。
        if not cleaned:
            # 所有行都被过滤掉了 —— 不得清空表（防止清洗规则 bug 导致全表丢失）。
            # 记 warning 并返回 0，由调用方正常提交 checkpoint，旧数据保留。
            logger.warning(
                "%s: _clean_source_table cleaned all %d rows from '%s' — "
                "skipping write to prevent data loss. This may indicate a cleaning rule bug.",
                self.source_name,
                len(rows_raw),
                table_name,
            )
            return 0

        # 探测可用于 ON CONFLICT 的唯一键：优先 row_hash，其次业务唯一键，最后 id 主键。
        conflict_cols = self._detect_conflict_columns(src_conn, table_name, list(cleaned[0].keys()))

        if conflict_cols:
            if conflict_cols == ["id"]:
                # 仅 id 主键：行内更新（清洗值覆盖原行，id 不变）
                insert_cols = list(cleaned[0].keys())
                set_cols = [c for c in insert_cols if c != "id"]
            else:
                # row_hash / 业务唯一键：新行插入、旧行按唯一键覆盖清洗后字段
                insert_cols = [c for c in list(cleaned[0].keys()) if c != "id"]
                set_cols = [c for c in insert_cols if c not in conflict_cols]
            if set_cols:
                set_clause = ", ".join(f'"{c}" = excluded."{c}"' for c in set_cols)
                conflict_target = ", ".join(f'"{c}"' for c in conflict_cols)
                col_names = ", ".join(f'"{c}"' for c in insert_cols)
                placeholders = ", ".join("?" for _ in insert_cols)
                sql = (
                    f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders}) '
                    f"ON CONFLICT({conflict_target}) DO UPDATE SET {set_clause}"
                )
            else:
                # 所有列都是冲突键，退化为 INSERT OR IGNORE
                col_names = ", ".join(f'"{c}"' for c in insert_cols)
                placeholders = ", ".join("?" for _ in insert_cols)
                sql = f'INSERT OR IGNORE INTO "{table_name}" ({col_names}) VALUES ({placeholders})'
        else:
            # 无唯一键：保守 INSERT（不清空，避免数据丢失；重复清洗可能追加重复行）
            insert_cols = [c for c in list(cleaned[0].keys()) if c != "id"]
            col_names = ", ".join(f'"{c}"' for c in insert_cols)
            placeholders = ", ".join("?" for _ in insert_cols)
            sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})'
            logger.warning(
                "%s: table '%s' has no unique key — cleaning uses append-only INSERT "
                "(no DELETE). Re-cleaning may add duplicate rows; consider adding row_hash.",
                self.source_name,
                table_name,
            )

        if not insert_cols:
            # 清洗结果只剩冲突键列（无任何可写字段）→ 跳过写入，
            # 否则会拼出非法 SQL "INSERT INTO t () VALUES ()"。旧数据保留。
            logger.warning(
                "%s: _clean_source_table has no writable columns for '%s' — skipping write (old data kept)",
                self.source_name,
                table_name,
            )
            return 0

        for row in cleaned:
            values = [row.get(c) for c in insert_cols]
            src_conn.execute(sql, values)

        logger.info(
            "%s: cleaned %d rows in table '%s' (upsert, no delete)",
            self.source_name,
            len(cleaned),
            table_name,
        )
        return len(cleaned)

    # ━━━ 断点管理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_checkpoint(self, table_name: str) -> CrawlCheckpoint | None:
        """读取指定表的采集断点。

        Args:
            table_name: 表名（不含 source 前缀）

        Returns:
            CrawlCheckpoint 或 None（首次采集）
        """
        if self._session is None:
            return None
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
        total_rows: int = 0,
        extra_state: str | None = None,
    ) -> None:
        """保存（新增或更新）采集断点。

        Args:
            table_name: 表名（不含 source 前缀）
            last_key: 最后采集的关键字
            total_rows: 源 DB 当前行数（绝对值，非累加）
            extra_state: 额外状态 JSON
        """
        if self._session is None:
            return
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
        orm.last_fetched = datetime.now(timezone.utc)
        orm.total_rows = total_rows  # 直接设置而非累加（反映源 DB 当前行数）
        if extra_state is not None:
            orm.extra_state = extra_state
        orm.incremental_column = self._resolve_incremental_column(table_name)

        self._session.commit()
        logger.debug(
            "Checkpoint saved: %s/%s, rows=%d, last_key=%s",
            self.source_name,
            table_name,
            orm.total_rows,
            last_key,
        )

    # ━━━ P1-12: 源 DB 内 Checkpoint 原子写入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _upsert_checkpoint_in_src_db(
        src_conn: sqlite3.Connection,
        source_name: str,
        table_name: str,
        last_key: str,
        total_rows: int,
    ) -> None:
        """在源 DB 的当前事务中原子写入 crawl_checkpoint。

        此方法在 _collect_table 的清洗事务内调用，
        确保 checkpoint 与数据清洗在同一 sqlite3 事务中原子提交。

        Args:
            src_conn: 源 DB 的 sqlite3 连接（已在事务中）
            source_name: 数据源名称
            table_name: 表名
            last_key: 最新增量键值
            total_rows: 源 DB 当前总行数
        """
        # 确保 crawl_checkpoint 表存在
        src_conn.execute(
            """CREATE TABLE IF NOT EXISTS crawl_checkpoint (
                source_name TEXT NOT NULL,
                table_name  TEXT NOT NULL,
                last_key    TEXT,
                last_fetched TEXT NOT NULL,
                total_rows  INTEGER NOT NULL DEFAULT 0,
                extra_state TEXT,
                incremental_column TEXT DEFAULT 'date',
                PRIMARY KEY (source_name, table_name)
            )"""
        )
        now_iso = datetime.now(timezone.utc).isoformat()
        src_conn.execute(
            """INSERT INTO crawl_checkpoint
               (source_name, table_name, last_key, last_fetched, total_rows)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(source_name, table_name) DO UPDATE SET
               last_key = excluded.last_key,
               last_fetched = excluded.last_fetched,
               total_rows = excluded.total_rows""",
            (source_name, table_name, last_key, now_iso, total_rows),
        )

    async def _save_checkpoint_with_retry(
        self,
        table_name: str,
        last_key: str,
        total_rows: int,
        max_retries: int = 3,
    ) -> None:
        """带重试的 checkpoint 持久化（写入 unified.db）。

        P1-12: save_checkpoint 失败时不应静默丢失。
        最多重试 max_retries 次，使用 exponential backoff（1s/2s/4s）。
        所有重试失败后记录错误日志但不抛异常（源 DB checkpoint 已生效）。

        Args:
            table_name: 表名
            last_key: 最新增量键值
            total_rows: 源 DB 当前总行数
            max_retries: 最大重试次数（默认 3）
        """
        import asyncio as _asyncio

        for attempt in range(1, max_retries + 1):
            try:
                await self.save_checkpoint(
                    table_name,
                    last_key=last_key,
                    total_rows=total_rows,
                )
                return  # 成功
            except Exception as exc:
                pass
                if attempt < max_retries:
                    delay = 2 ** (attempt - 1)  # 1s, 2s, 4s
                    logger.warning(
                        "%s: save_checkpoint attempt %d/%d failed (%s), retrying in %ds...",
                        self.source_name,
                        attempt,
                        max_retries,
                        exc,
                        delay,
                    )
                    await _asyncio.sleep(delay)
                else:
                    logger.error(
                        "%s: save_checkpoint failed after %d retries for table '%s': %s. "
                        "Source DB checkpoint is already committed; unified.db is out of sync.",
                        self.source_name,
                        max_retries,
                        table_name,
                        exc,
                    )

    # ━━━ Checkpoint 处理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    # ━━━ P1-7: 速率限制器工具 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    async def rate_limited_call(coro, timeout: float | None = None) -> Any:
        """在全局速率限制下执行异步协程。

        用于子类或 adapter 层在执行外部 HTTP 请求时确保不超过全局并发限制。

        Args:
            coro: 要执行的异步协程
            timeout: 可选超时（秒），不指定则无额外超时

        Returns:
            协程的返回值
        """
        async with _global_rate_semaphore:
            if timeout is not None:
                return await asyncio.wait_for(coro, timeout=timeout)
            return await coro
