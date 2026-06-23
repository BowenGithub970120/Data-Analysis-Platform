"""数据中心上下文 - 领域服务"""

from typing import Any

from .entities import DataSource, DataSourceType, DataSyncTask, DataTable, SyncStatus
from .value_objects import ConnectionConfig


class DataSourceValidationService:
    """
    数据源验证服务

    验证数据源配置的合法性。
    """

    @staticmethod
    def validate_mysql_config(config: dict[str, Any]) -> tuple[bool, str]:
        """验证 MySQL 配置"""
        required_fields = ["host", "port", "database"]
        for field in required_fields:
            if field not in config or not config[field]:
                return False, f"缺少必需字段: {field}"

        if not isinstance(config.get("port"), int) or config["port"] <= 0:
            return False, "端口必须为正整数"

        return True, ""

    @staticmethod
    def validate_api_config(config: dict[str, Any]) -> tuple[bool, str]:
        """验证 API 配置"""
        if "baseUrl" not in config and "base_url" not in config:
            return False, "缺少必需字段: baseUrl"

        base_url = config.get("baseUrl") or config.get("base_url", "")
        if not base_url.startswith("http"):
            return False, "baseUrl 必须以 http 或 https 开头"

        return True, ""

    @staticmethod
    def validate_file_config(config: dict[str, Any]) -> tuple[bool, str]:
        """验证文件配置"""
        file_path = config.get("filePath") or config.get("file_path", "")
        if not file_path:
            return False, "缺少必需字段: filePath"

        import os

        if not os.path.exists(file_path):
            return False, f"文件不存在: {file_path}"

        return True, ""


class DataSourceService:
    """
    数据源领域服务

    处理数据源相关的领域逻辑。
    """

    @staticmethod
    def can_sync(data_source: DataSource) -> tuple[bool, str]:
        """
        检查数据源是否可以同步

        Args:
            data_source: 数据源实体

        Returns:
            (是否可以同步, 原因)
        """
        if not data_source.is_active:
            return False, "数据源未激活"

        if not data_source.config:
            return False, "数据源配置为空"

        # API 类型的数据源需要验证 URL
        if data_source.is_api():
            is_valid, error = DataSourceValidationService.validate_api_config(data_source.config)
            if not is_valid:
                return False, f"API 配置无效: {error}"

        return True, ""

    @staticmethod
    def get_supported_types() -> list[str]:
        """获取支持的数据源类型"""
        return [t.value for t in DataSourceType]

    @staticmethod
    def build_connection_string(data_source: DataSource) -> str:
        """
        构建数据库连接字符串

        Args:
            data_source: 数据源实体

        Returns:
            连接字符串
        """
        if not data_source.config:
            return ""

        config = ConnectionConfig(
            host=data_source.config.get("host", "localhost"),
            port=data_source.config.get("port", 3306),
            database=data_source.config.get("database", ""),
            username=data_source.config.get("username", ""),
            password=data_source.config.get("password", ""),
        )

        return config.get_connection_string(
            data_source.type.value if isinstance(data_source.type, DataSourceType) else data_source.type
        )


class DataTableService:
    """
    数据表领域服务

    处理数据表相关的领域逻辑。
    """

    @staticmethod
    def calculate_size_mb(size_bytes: int) -> float:
        """计算大小（MB）"""
        return size_bytes / (1024 * 1024)

    @staticmethod
    def is_large_table(row_count: int, threshold: int = 1000000) -> bool:
        """是否为大表（超过阈值行数）"""
        return row_count >= threshold

    @staticmethod
    def get_column_count(table: DataTable) -> int:
        """获取列数"""
        return len(table.columns)


class SyncTaskService:
    """
    同步任务领域服务

    处理同步任务相关的领域逻辑。
    """

    @staticmethod
    def calculate_throughput(task: DataSyncTask) -> float:
        """
        计算同步吞吐量（记录/秒）

        Args:
            task: 同步任务实体

        Returns:
            吞吐量
        """
        duration = task.get_duration_seconds()
        if duration and duration > 0:
            return task.records_synced / duration
        return 0.0

    @staticmethod
    def is_successful(task: DataSyncTask) -> bool:
        """任务是否成功"""
        return task.status == SyncStatus.SUCCESS

    @staticmethod
    def get_status_display(status: SyncStatus) -> str:
        """获取状态显示文本"""
        status_map = {
            SyncStatus.PENDING: "等待中",
            SyncStatus.RUNNING: "同步中",
            SyncStatus.SUCCESS: "成功",
            SyncStatus.FAILED: "失败",
            SyncStatus.CANCELLED: "已取消",
        }
        return status_map.get(status, "未知")
