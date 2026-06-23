"""{{ module_name }} 上下文 - 模块入口"""

from .api import {{ class_name|lower }}_router

__all__ = [
    "{{ class_name|lower }}_router",
]
