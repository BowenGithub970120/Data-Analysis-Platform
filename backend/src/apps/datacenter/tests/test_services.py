"""数据中心上下文 - 服务测试"""

from backend.src.apps.datacenter.domain.entities import (
    DataSource,
    DataSourceType,
    DataSyncTask,
    DataTable,
    SyncStatus,
)
from backend.src.apps.datacenter.domain.services import (
    DataSourceService,
    DataSourceValidationService,
    DataTableService,
    SyncTaskService,
)
from backend.src.apps.datacenter.domain.value_objects import (
    ApiConfig,
    ConnectionConfig,
    SyncConfig,
)


class TestDataSourceValidationService:
    """数据源验证服务测试"""

    def test_validate_mysql_config_success(self):
        """测试验证 MySQL 配置 - 成功"""
        config = {
            "host": "localhost",
            "port": 3306,
            "database": "test_db",
        }

        is_valid, error = DataSourceValidationService.validate_mysql_config(config)

        assert is_valid is True
        assert error == ""

    def test_validate_mysql_config_missing_field(self):
        """测试验证 MySQL 配置 - 缺少字段"""
        config = {
            "host": "localhost",
            # 缺少 port 和 database
        }

        is_valid, error = DataSourceValidationService.validate_mysql_config(config)

        assert is_valid is False
        assert "缺少必需字段" in error

    def test_validate_mysql_config_invalid_port(self):
        """测试验证 MySQL 配置 - 端口无效"""
        config = {
            "host": "localhost",
            "port": -1,
            "database": "test_db",
        }

        is_valid, error = DataSourceValidationService.validate_mysql_config(config)

        assert is_valid is False
        assert "端口" in error

    def test_validate_api_config_success(self):
        """测试验证 API 配置 - 成功"""
        config = {
            "baseUrl": "https://api.example.com",
            "endpoint": "/data",
        }

        is_valid, error = DataSourceValidationService.validate_api_config(config)

        assert is_valid is True
        assert error == ""

    def test_validate_api_config_missing_url(self):
        """测试验证 API 配置 - 缺少 URL"""
        config = {
            "endpoint": "/data",
        }

        is_valid, error = DataSourceValidationService.validate_api_config(config)

        assert is_valid is False
        assert "缺少必需字段" in error

    def test_validate_api_config_invalid_url(self):
        """测试验证 API 配置 - URL 无效"""
        config = {
            "baseUrl": "ftp://example.com",  # 不是 http/https
        }

        is_valid, error = DataSourceValidationService.validate_api_config(config)

        assert is_valid is False
        assert "http" in error


class TestDataSourceService:
    """数据源服务测试"""

    def test_can_sync_active_source(self):
        """测试可以同步激活的数据源"""
        source = DataSource(
            name="测试",
            type=DataSourceType.MYSQL,
            config={"host": "localhost"},
            owner_id="user123",
            is_active=True,
        )

        can_sync, reason = DataSourceService.can_sync(source)

        assert can_sync is True

    def test_can_sync_inactive_source(self):
        """测试不能同步未激活的数据源"""
        source = DataSource(
            name="测试",
            type=DataSourceType.MYSQL,
            config={"host": "localhost"},
            owner_id="user123",
            is_active=False,
        )

        can_sync, reason = DataSourceService.can_sync(source)

        assert can_sync is False
        assert "未激活" in reason

    def test_can_sync_empty_config(self):
        """测试不能同步配置为空的数据源"""
        source = DataSource(
            name="测试",
            type=DataSourceType.MYSQL,
            config={},
            owner_id="user123",
        )

        can_sync, reason = DataSourceService.can_sync(source)

        assert can_sync is False
        assert "配置为空" in reason

    def test_get_supported_types(self):
        """测试获取支持的数据源类型"""
        types = DataSourceService.get_supported_types()

        assert "mysql" in types
        assert "postgresql" in types
        assert "sqlite" in types
        assert "api" in types
        assert "csv" in types

    def test_build_connection_string(self):
        """测试构建数据库连接字符串"""
        source = DataSource(
            name="测试",
            type=DataSourceType.MYSQL,
            config={
                "host": "localhost",
                "port": 3306,
                "database": "test_db",
                "username": "root",
                "password": "password123",
            },
        )

        conn_str = DataSourceService.build_connection_string(source)

        assert "mysql" in conn_str
        assert "localhost" in conn_str
        assert "3306" in conn_str
        assert "test_db" in conn_str


class TestDataTableService:
    """数据表服务测试"""

    def test_calculate_size_mb(self):
        """测试计算大小（MB）"""
        size_bytes = 1024 * 1024 * 5  # 5 MB

        size_mb = DataTableService.calculate_size_mb(size_bytes)

        assert size_mb == 5.0

    def test_is_large_table(self):
        """测试判断大表"""
        assert DataTableService.is_large_table(1500000) is True  # 超过阈值
        assert DataTableService.is_large_table(500000) is False  # 未超过阈值

    def test_is_large_table_custom_threshold(self):
        """测试判断大表 - 自定义阈值"""
        assert DataTableService.is_large_table(800, threshold=500) is True
        assert DataTableService.is_large_table(300, threshold=500) is False

    def test_get_column_count(self):
        """测试获取列数"""
        table = DataTable(
            name="test",
            columns=[
                {"name": "id", "type": "int"},
                {"name": "name", "type": "varchar"},
            ],
        )

        count = DataTableService.get_column_count(table)

        assert count == 2


class TestSyncTaskService:
    """同步任务服务测试"""

    def test_calculate_throughput(self):
        """测试计算吞吐量"""
        import time

        task = DataSyncTask()
        task.start()
        time.sleep(0.1)  # 短暂延迟
        task.complete(records_synced=100)

        throughput = SyncTaskService.calculate_throughput(task)

        assert throughput > 0
        assert isinstance(throughput, float)

    def test_calculate_throughput_no_duration(self):
        """测试计算吞吐量 - 无时长（未完成任务）"""
        task = DataSyncTask()

        throughput = SyncTaskService.calculate_throughput(task)

        assert throughput == 0.0

    def test_is_successful(self):
        """测试判断是否成功"""
        task = DataSyncTask()
        assert SyncTaskService.is_successful(task) is False

        task.complete(100)
        assert SyncTaskService.is_successful(task) is True

        task2 = DataSyncTask()
        task2.fail("error")
        assert SyncTaskService.is_successful(task2) is False

    def test_get_status_display(self):
        """测试获取状态显示文本"""
        assert SyncTaskService.get_status_display(SyncStatus.PENDING) == "等待中"
        assert SyncTaskService.get_status_display(SyncStatus.RUNNING) == "同步中"
        assert SyncTaskService.get_status_display(SyncStatus.SUCCESS) == "成功"
        assert SyncTaskService.get_status_display(SyncStatus.FAILED) == "失败"
        assert SyncTaskService.get_status_display(SyncStatus.CANCELLED) == "已取消"


class TestValueObjects:
    """值对象测试"""

    def test_connection_config_to_dict(self):
        """测试连接配置转换为字典"""
        config = ConnectionConfig(
            host="localhost",
            port=3306,
            database="test",
            username="root",
            password="secret",
        )

        result = config.to_dict()

        assert result["host"] == "localhost"
        assert result["port"] == 3306
        assert result["password"] == "***"  # 密码应脱敏

    def test_connection_config_get_connection_string(self):
        """测试获取连接字符串"""
        config = ConnectionConfig(
            host="localhost",
            port=3306,
            database="test_db",
            username="root",
            password="pass",
        )

        conn_str = config.get_connection_string(db_type="mysql")

        assert "mysql+pymysql" in conn_str
        assert "root" in conn_str
        assert "localhost" in conn_str

    def test_api_config_get_full_url(self):
        """测试获取完整 URL"""
        config = ApiConfig(
            base_url="https://api.example.com",
            endpoint="/data",
        )

        url = config.get_full_url()

        assert url == "https://api.example.com/data"

    def test_api_config_get_full_url_trailing_slash(self):
        """测试获取完整 URL - 处理斜杠"""
        config = ApiConfig(
            base_url="https://api.example.com/",
            endpoint="/data",
        )

        url = config.get_full_url()

        # 应该正确处理斜杠
        assert url.startswith("https://api.example.com")

    def test_sync_config_is_full_sync(self):
        """测试判断是否为全量同步"""
        full_config = SyncConfig(sync_mode="full")
        incr_config = SyncConfig(sync_mode="incremental")

        assert full_config.is_full_sync() is True
        assert incr_config.is_full_sync() is False

    def test_sync_config_is_incremental_sync(self):
        """测试判断是否为增量同步"""
        full_config = SyncConfig(sync_mode="full")
        incr_config = SyncConfig(sync_mode="incremental")

        assert full_config.is_incremental_sync() is False
        assert incr_config.is_incremental_sync() is True
