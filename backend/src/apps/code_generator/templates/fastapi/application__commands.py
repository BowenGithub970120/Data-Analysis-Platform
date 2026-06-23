"""{{ module_name }} 上下文 - CQRS 命令"""

from dataclasses import dataclass


@dataclass
class Create{{ class_name }}Command:
    """创建{{ table_comment }}命令"""
    name: str
    description: str = ""


@dataclass
class Update{{ class_name }}Command:
    """更新{{ table_comment }}命令"""
    {{ class_name|lower }}_id: str
    name: str | None = None
    description: str | None = None


@dataclass
class Delete{{ class_name }}Command:
    """删除{{ table_comment }}命令"""
    {{ class_name|lower }}_id: str
