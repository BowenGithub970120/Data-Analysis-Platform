"""{{ module_name }} 上下文 - API 层"""

from .controllers import {{ class_name|lower }}_router

__all__ = [
    "{{ class_name|lower }}_router",
]
