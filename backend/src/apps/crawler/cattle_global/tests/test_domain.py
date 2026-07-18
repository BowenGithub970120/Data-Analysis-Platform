"""Cattle Global DDD 领域层单元测试。

测试 DataSource / FetchTask / CrawlCheckpoint / FetchResult 实体
以及 DataSourceType / FetchStatus 值对象。
"""

from __future__ import annotations

from datetime import datetime

from backend.src.apps.crawler.cattle_global.domain.entities import (
    CrawlCheckpoint,
    DataSource,
    FetchResult,
    FetchTask,
)
from backend.src.apps.crawler.cattle_global.domain.value_objects import (
    DataSourceType,
    FetchStatus,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSourceType / FetchStatus 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSourceType:
    """DataSourceType StrEnum 值对象测试。"""

    def test_values_exist(self) -> None:
        """确保所有采集类型值已定义。"""
        assert DataSourceType.API == "api"
        assert DataSourceType.CSV_DOWNLOAD == "csv_download"
        assert DataSourceType.XLSX_DOWNLOAD == "xlsx_download"
        assert DataSourceType.PDF_DOWNLOAD == "pdf_download"
        assert DataSourceType.WEB_SCRAPE == "web_scrape"
        assert DataSourceType.MANUAL_IMPORT == "manual_import"

    def test_iterates_all_members(self) -> None:
        """确保可以遍历所有成员。"""
        members = list(DataSourceType)
        assert len(members) == 6

    def test_is_str_enum(self) -> None:
        """确保是字符串枚举（可以直接字符串比较）。"""
        assert isinstance(DataSourceType.API, str)
        assert DataSourceType.API == "api"


class TestFetchStatus:
    """FetchStatus StrEnum 值对象测试。"""

    def test_values_exist(self) -> None:
        """确保所有状态值已定义。"""
        assert FetchStatus.PENDING == "pending"
        assert FetchStatus.RUNNING == "running"
        assert FetchStatus.COMPLETED == "completed"
        assert FetchStatus.FAILED == "failed"

    def test_iterates_all_members(self) -> None:
        """确保可以遍历所有成员。"""
        members = list(FetchStatus)
        assert len(members) == 4

    def test_is_str_enum(self) -> None:
        """确保是字符串枚举。"""
        assert isinstance(FetchStatus.PENDING, str)
        assert FetchStatus.RUNNING == "running"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSource 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSource:
    """DataSource 实体测试。"""

    def test_create_default(self) -> None:
        """创建带默认值的数据源。"""
        ds = DataSource(name="argentina", country="Argentina", source_type=DataSourceType.CSV_DOWNLOAD)
        assert ds.name == "argentina"
        assert ds.country == "Argentina"
        assert ds.source_type == DataSourceType.CSV_DOWNLOAD
        assert ds.enabled is True
        assert ds.last_fetched is None
        assert ds.table_count == 0

    def test_create_with_all_fields(self) -> None:
        """创建带全部字段的数据源。"""
        now = datetime(2026, 1, 15, 12, 0, 0)
        ds = DataSource(
            name="usa",
            country="United States",
            source_type=DataSourceType.API,
            enabled=False,
            last_fetched=now,
            table_count=41,
        )
        assert ds.name == "usa"
        assert ds.country == "United States"
        assert ds.source_type == DataSourceType.API
        assert ds.enabled is False
        assert ds.last_fetched == now
        assert ds.table_count == 41

    def test_disable(self) -> None:
        """测试 disable() 方法。"""
        ds = DataSource(name="brazil", country="Brazil", source_type=DataSourceType.CSV_DOWNLOAD)
        assert ds.enabled is True
        ds.disable()
        assert ds.enabled is False

    def test_enable(self) -> None:
        """测试 enable() 方法。"""
        ds = DataSource(name="brazil", country="Brazil", source_type=DataSourceType.CSV_DOWNLOAD, enabled=False)
        assert ds.enabled is False
        ds.enable()
        assert ds.enabled is True

    def test_mark_fetched_sets_timestamp(self) -> None:
        """mark_fetched() 应设置 last_fetched 时间戳。"""
        ds = DataSource(name="europe", country="Europe", source_type=DataSourceType.CSV_DOWNLOAD)
        assert ds.last_fetched is None
        ds.mark_fetched()
        assert ds.last_fetched is not None
        assert isinstance(ds.last_fetched, datetime)

    def test_mark_fetched_updates_table_count(self) -> None:
        """mark_fetched() 应更新 table_count（如果传入 > 0）。"""
        ds = DataSource(name="canada", country="Canada", source_type=DataSourceType.CSV_DOWNLOAD)
        assert ds.table_count == 0
        ds.mark_fetched(table_count=19)
        assert ds.table_count == 19

    def test_mark_fetched_zero_does_not_change_count(self) -> None:
        """mark_fetched(table_count=0) 不改变已有计数。"""
        ds = DataSource(name="owid", country="Global", source_type=DataSourceType.CSV_DOWNLOAD, table_count=4)
        ds.mark_fetched(table_count=0)
        assert ds.table_count == 4


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FetchTask 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFetchTask:
    """FetchTask 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认状态的采集任务。"""
        task = FetchTask(task_id="test:001", source_name="argentina")
        assert task.task_id == "test:001"
        assert task.source_name == "argentina"
        assert task.status == FetchStatus.PENDING
        assert task.started_at is None
        assert task.completed_at is None
        assert task.rows_fetched == 0
        assert task.error_message is None

    def test_start(self) -> None:
        """start() 将状态设为 RUNNING 并记录开始时间。"""
        task = FetchTask(task_id="test:002", source_name="brazil")
        task.start()
        assert task.status == FetchStatus.RUNNING
        assert task.started_at is not None
        assert isinstance(task.started_at, datetime)

    def test_complete(self) -> None:
        """complete() 将状态设为 COMPLETED 并记录结束时间。"""
        task = FetchTask(task_id="test:003", source_name="usa")
        task.start()
        task.complete(rows_fetched=500)
        assert task.status == FetchStatus.COMPLETED
        assert task.completed_at is not None
        assert task.rows_fetched == 500

    def test_complete_default_rows(self) -> None:
        """complete() 默认 rows_fetched=0。"""
        task = FetchTask(task_id="test:004", source_name="climate")
        task.start()
        task.complete()
        assert task.status == FetchStatus.COMPLETED
        assert task.rows_fetched == 0

    def test_fail(self) -> None:
        """fail() 将状态设为 FAILED 并记录错误信息。"""
        task = FetchTask(task_id="test:005", source_name="comtrade")
        task.start()
        task.fail("API rate limit exceeded")
        assert task.status == FetchStatus.FAILED
        assert task.completed_at is not None
        assert task.error_message == "API rate limit exceeded"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlCheckpoint 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlCheckpoint:
    """CrawlCheckpoint 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认检查点。"""
        cp = CrawlCheckpoint(source_name="argentina", table_name="senasa_cattle_inventory")
        assert cp.source_name == "argentina"
        assert cp.table_name == "senasa_cattle_inventory"
        assert cp.last_key is None
        assert cp.last_fetched is None
        assert cp.total_rows == 0
        assert cp.extra_state is None

    def test_create_with_values(self) -> None:
        """创建带值的检查点。"""
        now = datetime(2026, 1, 15, 12, 0, 0)
        cp = CrawlCheckpoint(
            source_name="usa",
            table_name="nass_cattle_on_feed",
            last_key="2025-12-01",
            last_fetched=now,
            total_rows=15000,
            extra_state='{"version": "2.0"}',
        )
        assert cp.source_name == "usa"
        assert cp.table_name == "nass_cattle_on_feed"
        assert cp.last_key == "2025-12-01"
        assert cp.last_fetched == now
        assert cp.total_rows == 15000
        assert cp.extra_state == '{"version": "2.0"}'

    def test_update(self) -> None:
        """update() 更新检查点位置。"""
        cp = CrawlCheckpoint(source_name="europe", table_name="agri_data")
        cp.update(last_key="2026-02-01", rows_added=300, extra_state='{"new": true}')
        assert cp.last_key == "2026-02-01"
        assert cp.last_fetched is not None
        assert cp.total_rows == 300
        assert cp.extra_state == '{"new": true}'

    def test_update_multiple_times(self) -> None:
        """多次 update() 累计 total_rows。"""
        cp = CrawlCheckpoint(source_name="fao", table_name="livestock_data")
        cp.update(last_key="batch-1", rows_added=100)
        cp.update(last_key="batch-2", rows_added=200)
        assert cp.total_rows == 300
        assert cp.last_key == "batch-2"

    def test_update_extra_state_none(self) -> None:
        """update() 不传 extra_state 时不覆盖已有值。"""
        cp = CrawlCheckpoint(source_name="oecd-removed", table_name="meat_data", extra_state='{"old": true}')
        cp.update(last_key="2026-03-01", rows_added=50)
        assert cp.extra_state == '{"old": true}'


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FetchResult 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFetchResult:
    """FetchResult 值对象测试。"""

    def test_create_default(self) -> None:
        """创建默认采集结果。"""
        result = FetchResult(source_name="argentina", table_name="senasa")
        assert result.source_name == "argentina"
        assert result.table_name == "senasa"
        assert result.rows_inserted == 0
        assert result.rows_skipped == 0
        assert result.rows_errors == 0
        assert result.duration_seconds == 0.0
        assert result.success is True

    def test_create_with_values(self) -> None:
        """创建带值的采集结果。"""
        result = FetchResult(
            source_name="usa",
            table_name="nass",
            rows_inserted=1000,
            rows_skipped=50,
            rows_errors=3,
            duration_seconds=12.5,
            success=True,
        )
        assert result.rows_inserted == 1000
        assert result.rows_skipped == 50
        assert result.rows_errors == 3
        assert result.duration_seconds == 12.5

    def test_rows_total(self) -> None:
        """rows_total 属性返回处理的总行数。"""
        result = FetchResult(
            source_name="brazil",
            table_name="test",
            rows_inserted=100,
            rows_skipped=20,
            rows_errors=5,
        )
        assert result.rows_total == 125

    def test_bool_true(self) -> None:
        """成功的 FetchResult 为 truthy。"""
        result = FetchResult(source_name="test", table_name="test", success=True)
        assert bool(result) is True

    def test_bool_false(self) -> None:
        """失败的 FetchResult 为 falsy。"""
        result = FetchResult(source_name="test", table_name="test", success=False)
        assert bool(result) is False

    def test_negative_duration(self) -> None:
        """允许负时长（边界情况）。"""
        result = FetchResult(source_name="test", table_name="test", duration_seconds=-1.0)
        assert result.duration_seconds == -1.0
