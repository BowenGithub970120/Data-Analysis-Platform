"""代码生成器上下文 - CQRS 命令"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CreateGenConfigCommand:
    """创建/保存生成配置命令"""

    table_name: str
    table_comment: str = ""
    class_name: str = ""
    module_name: str = ""
    business_name: str = ""
    function_name: str = ""
    author: str = ""
    template_type: str = "fastapi"
    columns: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class UpdateGenConfigCommand:
    """更新生成配置命令"""

    config_id: str
    table_name: str = ""
    table_comment: str = ""
    class_name: str = ""
    module_name: str = ""
    business_name: str = ""
    function_name: str = ""
    author: str = ""
    template_type: str = "fastapi"
    columns: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class DeleteGenConfigCommand:
    """删除生成配置命令"""

    config_id: str


@dataclass
class BuildCodeCommand:
    """执行代码生成命令"""

    table_name: str
    template_type: str = "fastapi"


@dataclass
class PreviewCodeCommand:
    """预览代码命令"""

    table_name: str
    template_type: str = "fastapi"
    template_name: str = ""


@dataclass
class CreateTableCommand:
    """创建表命令"""

    table_name: str
    table_comment: str = ""
    columns: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class SyncFieldsCommand:
    """同步字段命令"""

    table_name: str


@dataclass
class ExecuteDDLCommand:
    """执行 DDL 命令"""

    ddl: str
