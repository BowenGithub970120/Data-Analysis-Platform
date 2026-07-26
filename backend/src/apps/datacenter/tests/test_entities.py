"""数据中心上下文 - 实体测试"""

from datetime import datetime

from backend.src.apps.datacenter.domain.entities import (
    DataSource,
    DataSourceType,
    DataSyncTask,
    DataTable,
    SyncStatus,
    TableStatus,
)


class TestDataSource:
    """数据源实体测试"""

    def test_create_data_source(self):
        """测试创建数据源"""
        source = DataSource(
            id="test-id-1",
            name="测试数据源",
            type=DataSourceType.MYSQL,
            config={"host": "localhost", "port": 3306},
            description="测试描述",
            owner_id="user123",
        )

        assert source.id == "test-id-1"
        assert source.name == "测试数据源"
        assert source.type == DataSourceType.MYSQL
        assert source.config["host"] == "localhost"
        assert source.is_active is True

    def test_to_dict(self):
        """测试转换为字典"""
        source = DataSource(
            id="test-id-1",
            name="测试数据源",
            type=DataSourceType.POSTGRESQL,
            config={"host": "127.0.0.1"},
            owner_id="user123",
        )

        result = source.to_dict()

        assert result["id"] == "test-id-1"
        assert result["name"] == "测试数据源"
        assert result["type"] == "postgresql"
        assert result["config"]["host"] == "127.0.0.1"
        assert "createTime" in result
        assert "updateTime" in result

    def test_update_config(self):
        """测试更新配置"""
        source = DataSource(name="测试", type=DataSourceType.MYSQL, owner_id="user123")
        _old_update_time = source.update_time

        source.update_config({"host": "new-host", "port": 3307})

        assert source.config["host"] == "new-host"
        assert source.config["port"] == 3307

    def test_activate_and_deactivate(self):
        """测试激活和停用"""
        source = DataSource(name="测试", type=DataSourceType.MYSQL, owner_id="user123")

        # 默认是激活的
        assert source.is_active is True

        # 停用
        source.deactivate()
        assert source.is_active is False

        # 重新激活
        source.activate()
        assert source.is_active is True

    def test_update_last_sync_time(self):
        """测试更新最后同步时间"""
        source = DataSource(name="测试", type=DataSourceType.MYSQL, owner_id="user123")

        assert source.last_sync_time is None

        source.update_last_sync_time()

        assert source.last_sync_time is not None
        assert isinstance(source.last_sync_time, datetime)

    def test_is_mysql(self):
        """测试判断是否为 MySQL"""
        mysql_source = DataSource(type=DataSourceType.MYSQL)
        pg_source = DataSource(type=DataSourceType.POSTGRESQL)

        assert mysql_source.is_mysql() is True
        assert pg_source.is_mysql() is False

    def test_is_api(self):
        """测试判断是否为 API"""
        api_source = DataSource(type=DataSourceType.API)
        mysql_source = DataSource(type=DataSourceType.MYSQL)

        assert api_source.is_api() is True
        assert mysql_source.is_api() is False


class TestDataTable:
    """数据表实体测试"""

    def test_create_data_table(self):
        """测试创建数据表"""
        table = DataTable(
            id="table-id-1",
            source_id="source-id-1",
            name="users",
            schema_name="public",
            columns=[{"name": "id", "type": "int"}],
            row_count=100,
            size_bytes=1024,
        )

        assert table.name == "users"
        assert table.source_id == "source-id-1"
        assert table.row_count == 100
        assert len(table.columns) == 1

    def test_to_dict(self):
        """测试转换为字典"""
        table = DataTable(
            id="table-id-1",
            source_id="source-id-1",
            name="products",
            columns=[{"name": "id", "type": "int"}, {"name": "name", "type": "varchar"}],
        )

        result = table.to_dict()

        assert result["id"] == "table-id-1"
        assert result["name"] == "products"
        assert result["status"] == "active"
        assert "createTime" in result

    def test_update_columns(self):
        """测试更新列定义"""
        table = DataTable(name="test")
        new_columns = [{"name": "id", "type": "int"}]

        table.update_columns(new_columns)

        assert len(table.columns) == 1
        assert table.columns[0]["name"] == "id"

    def test_update_stats(self):
        """测试更新统计信息"""
        table = DataTable(name="test")

        table.update_stats(row_count=500, size_bytes=2048)

        assert table.row_count == 500
        assert table.size_bytes == 2048

    def test_archive_and_drop(self):
        """测试归档和删除"""
        table = DataTable(name="test")

        # 默认是 active
        assert table.status == TableStatus.ACTIVE

        # 归档
        table.archive()
        assert table.status == TableStatus.ARCHIVED

        # 删除
        table.drop()
        assert table.status == TableStatus.DROPPED

    def test_get_column_names(self):
        """测试获取列名列表"""
        table = DataTable(
            name="test",
            columns=[
                {"name": "id", "type": "int"},
                {"name": "name", "type": "varchar"},
                {"name": "age", "type": "int"},
            ],
        )

        column_names = table.get_column_names()

        assert len(column_names) == 3
        assert column_names[0] == "id"
        assert column_names[1] == "name"
        assert column_names[2] == "age"


class TestDataSyncTask:
    """数据同步任务实体测试"""

    def test_create_sync_task(self):
        """测试创建同步任务"""
        task = DataSyncTask(
            id="task-id-1",
            source_id="source-id-1",
            table_name="users",
            sync_config={"mode": "full"},
        )

        assert task.source_id == "source-id-1"
        assert task.table_name == "users"
        assert task.status == SyncStatus.PENDING
        assert task.records_synced == 0

    def test_to_dict(self):
        """测试转换为字典"""
        task = DataSyncTask(
            id="task-id-1",
            source_id="source-id-1",
            table_name="orders",
            status=SyncStatus.SUCCESS,
            records_synced=1000,
        )

        result = task.to_dict()

        assert result["id"] == "task-id-1"
        assert result["tableName"] == "orders"
        assert result["status"] == "success"
        assert result["recordsSynced"] == 1000

    def test_start_task(self):
        """测试开始任务"""
        task = DataSyncTask()
        assert task.status == SyncStatus.PENDING
        assert task.start_time is None

        task.start()

        assert task.status == SyncStatus.RUNNING
        assert task.start_time is not None

    def test_complete_task(self):
        """测试完成任务"""
        task = DataSyncTask()
        task.start()

        task.complete(records_synced=500)

        assert task.status == SyncStatus.SUCCESS
        assert task.records_synced == 500
        assert task.end_time is not None

    def test_fail_task(self):
        """测试任务失败"""
        task = DataSyncTask()
        task.start()

        task.fail("Connection timeout")

        assert task.status == SyncStatus.FAILED
        assert task.error_message == "Connection timeout"
        assert task.end_time is not None

    def test_cancel_task(self):
        """测试取消任务"""
        task = DataSyncTask()
        task.start()

        task.cancel()

        assert task.status == SyncStatus.CANCELLED
        assert task.end_time is not None

    def test_is_running(self):
        """测试判断是否正在运行"""
        task = DataSyncTask()
        assert task.is_running() is False

        task.start()
        assert task.is_running() is True

        task.complete(100)
        assert task.is_running() is False

    def test_is_completed(self):
        """测试判断是否已完成"""
        task = DataSyncTask()
        assert task.is_completed() is False

        task.complete(100)
        assert task.is_completed() is True

        task2 = DataSyncTask()
        task2.fail("error")
        assert task2.is_completed() is True

    def test_get_duration_seconds(self):
        """测试获取执行时长"""
        import time

        task = DataSyncTask()
        assert task.get_duration_seconds() is None

        task.start()
        time.sleep(0.1)  # 短暂延迟
        task.complete(100)

        duration = task.get_duration_seconds()
        assert duration is not None
        assert duration > 0
