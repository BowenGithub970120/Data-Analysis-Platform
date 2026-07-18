"""海运运价数据采集器模块。

提供 BaseCollector 抽象基类和针对各数据源的采集器实现。
当前支持的数据源：CICFI / XSIC / FBX / WCI / SEARATES / BDI / SCFI / CCFI /
    SIGNAL_OCEAN / COMPASS_MARITIME / NEW_CONTEX / HARPEX / BDTI。

用法：
    from backend.src.apps.shipping.infrastructure.collectors import (
        CicfiCollector,
        XsicCollector,
        FbxCollector,
        get_collector,
    )
"""

from __future__ import annotations

import importlib
import logging
from typing import Any

from backend.src.apps.shipping.domain.repositories import ShippingRepository
from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.collectors.base import BaseCollector
from backend.src.apps.shipping.infrastructure.collectors.cicfi import CicfiCollector
from backend.src.apps.shipping.infrastructure.collectors.fbx import FbxCollector
from backend.src.apps.shipping.infrastructure.collectors.xsic import XsicCollector

logger = logging.getLogger(__name__)

__all__ = [
    "BaseCollector",
    "CicfiCollector",
    "XsicCollector",
    "FbxCollector",
    "get_collector",
]


def _lazy_import(
    module_name: str, class_name: str, repository: ShippingRepository
) -> BaseCollector:
    """延迟导入并实例化采集器。

    当采集器文件尚未创建时，捕获 ImportError 并给出有意义的错误信息。

    Args:
        module_name: 采集器模块的点分路径
        class_name: 采集器类名
        repository: 仓储实例

    Returns:
        采集器实例

    Raises:
        ImportError: 当采集器模块无法导入时抛出
    """
    try:
        module = importlib.import_module(module_name)
        collector_cls: type[BaseCollector] = getattr(module, class_name)
        return collector_cls(repository)
    except ImportError as exc:
        logger.error(
            "无法导入采集器模块 '%s'（类名: %s）: %s",
            module_name,
            class_name,
            exc,
        )
        raise ImportError(
            f"数据采集器 '{class_name}' 尚未实现。"
            f"模块 '{module_name}' 导入失败: {exc}"
        ) from exc
    except AttributeError as exc:
        logger.error(
            "模块 '%s' 中未找到采集器类 '%s': %s",
            module_name,
            class_name,
            exc,
        )
        raise ImportError(
            f"数据采集器 '{class_name}' 尚未实现。"
            f"模块 '{module_name}' 中未找到该类: {exc}"
        ) from exc


def get_collector(source: str, repository: ShippingRepository) -> BaseCollector:
    """根据数据来源标识获取对应的采集器实例。

    Args:
        source: 数据来源标识（CICFI / XSIC / FBX / WCI / SEARATES / BDI /
                SCFI / CCFI / SIGNAL_OCEAN / COMPASS_MARITIME /
                NEW_CONTEX / HARPEX / BDTI）
        repository: 仓储实例，用于采集器内部的航线查找等操作

    Returns:
        对应数据源的采集器实例

    Raises:
        ValueError: 当 source 无效时抛出
        ImportError: 当 source 对应的采集器尚未实现时抛出
    """
    source_upper = source.upper()

    # 已实现的采集器：直接导入
    collector_map: dict[str, Any] = {
        DataSource.CICFI.value: lambda repo: CicfiCollector(repo),
        DataSource.XSIC.value: lambda repo: XsicCollector(repo),
        DataSource.FBX.value: lambda repo: FbxCollector(repo),
        # 新增采集器：延迟导入（采集器文件将在 T02/T03/T04 中实现）
        DataSource.SCFI.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.scfi",
            "ScfiCollector",
            repo,
        ),
        DataSource.CCFI.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.ccfi",
            "CcfiCollector",
            repo,
        ),
        DataSource.SIGNAL_OCEAN.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.signal_ocean",
            "SignalOceanCollector",
            repo,
        ),
        DataSource.COMPASS_MARITIME.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.compass_maritime",
            "CompassMaritimeCollector",
            repo,
        ),
        DataSource.NEW_CONTEX.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.new_contex",
            "NewContexCollector",
            repo,
        ),
        DataSource.HARPEX.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.harpex",
            "HarpexCollector",
            repo,
        ),
        DataSource.BDI.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.bdi",
            "BdiCollector",
            repo,
        ),
        DataSource.BDTI.value: lambda repo: _lazy_import(
            "backend.src.apps.shipping.infrastructure.collectors.bdti",
            "BdtiCollector",
            repo,
        ),
    }

    if source_upper not in collector_map:
        supported = ", ".join(sorted(collector_map.keys()))
        raise ValueError(
            f"数据来源 '{source_upper}' 无效。"
            f"当前支持: {supported}"
        )

    return collector_map[source_upper](repository)
