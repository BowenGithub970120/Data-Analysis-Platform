"""数据中心上下文 - 值对象"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ConnectionConfig:
    """
    数据库连接配置值对象

    包含连接数据库所需的所有信息。

    Attributes:
        host: 主机地址
        port: 端口
        database: 数据库名
        username: 用户名
        password: 密码
        ssl_enabled: 是否启用SSL
        additional_params: 额外连接参数
    """

    host: str = "localhost"
    port: int = 3306
    database: str = ""
    username: str = ""
    password: str = ""
    ssl_enabled: bool = False
    additional_params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "username": self.username,
            "password": "***" if self.password else "",  # 密码脱敏
            "sslEnabled": self.ssl_enabled,
            "additionalParams": self.additional_params,
        }

    def get_connection_string(self, db_type: str = "mysql") -> str:
        """获取连接字符串"""
        _CONN_STRINGS = {
            "mysql": f"mysql+pymysql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}",
            "postgresql": f"postgresql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}",
            "sqlite": f"sqlite:///{self.database}",
        }
        return _CONN_STRINGS.get(db_type, "")


@dataclass(frozen=True)
class ApiConfig:
    """
    API 数据源配置值对象

    包含调用 API 所需的所有信息。

    Attributes:
        base_url: API 基础URL
        endpoint: API 端点
        method: HTTP 方法
        headers: HTTP 请求头
        params: 查询参数
        auth_type: 认证类型（none, basic, bearer, api_key）
        auth_config: 认证配置
        timeout: 超时时间（秒）
    """

    base_url: str = ""
    endpoint: str = ""
    method: str = "GET"
    headers: dict[str, str] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    auth_type: str = "none"
    auth_config: dict[str, Any] = field(default_factory=dict)
    timeout: int = 30

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "baseUrl": self.base_url,
            "endpoint": self.endpoint,
            "method": self.method,
            "headers": self.headers,
            "params": self.params,
            "authType": self.auth_type,
            "authConfig": self.auth_config,
            "timeout": self.timeout,
        }

    def get_full_url(self) -> str:
        """获取完整URL"""
        if self.base_url.endswith("/") and self.endpoint.startswith("/"):
            return self.base_url + self.endpoint[1:]
        elif not self.base_url.endswith("/") and not self.endpoint.startswith("/"):
            return self.base_url + "/" + self.endpoint
        return self.base_url + self.endpoint


@dataclass(frozen=True)
class FileConfig:
    """
    文件数据源配置值对象

    包含文件数据源的配置信息。

    Attributes:
        file_path: 文件路径
        file_type: 文件类型（csv, excel）
        encoding: 文件编码
        delimiter: CSV 分隔符
        sheet_name: Excel 工作表名
        has_header: 是否有表头
    """

    file_path: str = ""
    file_type: str = "csv"
    encoding: str = "utf-8"
    delimiter: str = ","
    sheet_name: str = ""
    has_header: bool = True

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "filePath": self.file_path,
            "fileType": self.file_type,
            "encoding": self.encoding,
            "delimiter": self.delimiter,
            "sheetName": self.sheet_name,
            "hasHeader": self.has_header,
        }


@dataclass(frozen=True)
class SyncConfig:
    """
    同步配置值对象

    包含数据同步的配置信息。

    Attributes:
        sync_mode: 同步模式（full-全量, incremental-增量）
        cron_expression: Cron 表达式（定时同步）
        interval_seconds: 同步间隔（秒）
        batch_size: 批次大小
        target_table: 目标表名
        field_mapping: 字段映射
        filters: 过滤条件
        enabled: 是否启用
    """

    sync_mode: str = "full"
    cron_expression: str = ""
    interval_seconds: int = 3600
    batch_size: int = 1000
    target_table: str = ""
    field_mapping: dict[str, str] = field(default_factory=dict)
    filters: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "syncMode": self.sync_mode,
            "cronExpression": self.cron_expression,
            "intervalSeconds": self.interval_seconds,
            "batchSize": self.batch_size,
            "targetTable": self.target_table,
            "fieldMapping": self.field_mapping,
            "filters": self.filters,
            "enabled": self.enabled,
        }

    def is_full_sync(self) -> bool:
        """是否为全量同步"""
        return self.sync_mode == "full"

    def is_incremental_sync(self) -> bool:
        """是否为增量同步"""
        return self.sync_mode == "incremental"
