"""向后兼容重导出模块。

BaseCollector 已迁移至 infrastructure/base_collector.py（对齐 cattle_global 架构约定）。
此文件保留用于向后兼容，所有新代码应直接从 base_collector 导入。
"""

from __future__ import annotations

from backend.src.apps.shipping.infrastructure.base_collector import BaseCollector  # noqa: F401
