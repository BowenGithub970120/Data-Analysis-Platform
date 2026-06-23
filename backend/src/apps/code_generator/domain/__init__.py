"""代码生成器上下文 - 领域层"""

from .entities import ColumnConfig, GenConfig, GenHistory
from .repositories import GenConfigRepository, GenHistoryRepository
from .services import CodeGenDomainService
from .value_objects import FieldType, GenType, TemplateName

__all__ = [
    # 实体
    "GenConfig",
    "ColumnConfig",
    "GenHistory",
    # 值对象
    "FieldType",
    "GenType",
    "TemplateName",
    # 仓储接口
    "GenConfigRepository",
    "GenHistoryRepository",
    # 服务
    "CodeGenDomainService",
]
