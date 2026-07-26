import logging

logger = logging.getLogger(__name__)

"""
Alpha 因子注册表与动态加载器
============================

提供因子的统一注册、查询和动态加载机制。

核心功能：
  - 因子注册表：维护所有可用因子的映射关系
  - 动态加载：按需加载因子类，避免一次性加载所有因子
  - 缓存机制：缓存已加载的因子类，提升性能
  - 统一入口：提供 compute_alpha_factor() 统一计算接口

设计优势：
  - 模块化：每个因子分类一个文件（200-300 行）
  - 按需加载：只加载用户请求的因子
  - 便于扩展：新因子只需注册即可
  - 性能优化：类缓存 + 并行计算支持

Author: AI Assistant
"""

import logging

import pandas as pd

from .base import AlphaFactorBase

# 导入计算器（提供便捷函数）
from .calculator import (
    FactorCalculator,
    calculate_factor,
    calculate_factors,
)

logger = logging.getLogger(__name__)


# ==================== 因子注册表 ====================

# 因子注册表：{因子名称: 模块路径.类名}
# 格式：{"alpha001": "momentum.Alpha001"}
# 延迟加载：只在用户请求时才导入对应类
_FACTOR_REGISTRY: dict[str, str] = {
    # ── 动量类因子（alpha001-010）───────────────
    # "alpha001": "momentum.Alpha001",  # 已改为适配器模式
    # "alpha002": "momentum.Alpha002",  # 已改为适配器模式
    # "alpha003": "momentum.Alpha003",  # 已改为适配器模式
    # "alpha004": "momentum.Alpha004",  # 已改为适配器模式
    # "alpha005": "momentum.Alpha005",  # 已改为适配器模式
    # "alpha006": "momentum.Alpha006",  # 已改为适配器模式
    # "alpha007": "momentum.Alpha007",  # 已改为适配器模式
    # "alpha008": "momentum.Alpha008",  # 已改为适配器模式
    # "alpha009": "momentum.Alpha009",  # 已改为适配器模式
    "alpha010": "momentum.Alpha010",
    # ── 反转类因子（alpha011-020）─────────────── 尚未实现
    # "alpha011": "reversal.Alpha011",
    # ...
    # ── 量价类因子（alpha021-030）─────────────── 尚未实现
    # "alpha021": "volume.Alpha021",
    # ...
    # ── Alpha191 因子 ────────────────────────── 尚未实现
    # "alpha191": "alpha191.Alpha191",
}


# 因子类缓存：避免重复导入
_FACTOR_CLASS_CACHE: dict[str, type[AlphaFactorBase]] = {}


# ==================== 动态加载器 ====================


def get_factor_class(factor_name: str) -> type[AlphaFactorBase] | None:
    """
    动态加载因子类（按需加载）。

    Args:
        factor_name: 因子名称，如 "alpha001"

    Returns:
        Type[AlphaFactorBase]: 因子类（未实例化），如果因子不存在则返回 None

    Example:
        ```python
        factor_class = get_factor_class("alpha001")
        if factor_class:
            factor = factor_class()
            result = factor.compute(data)
        ```
    """
    # 1. 检查缓存
    if factor_name in _FACTOR_CLASS_CACHE:
        logger.debug(f"[AlphaFactors] 从缓存加载因子类: {factor_name}")
        return _FACTOR_CLASS_CACHE[factor_name]

    # 2. 检查注册表
    if factor_name not in _FACTOR_REGISTRY:
        logger.warning(f"[AlphaFactors] 未注册的因子: {factor_name}")
        return None

    # 3. 动态导入类
    module_path = _FACTOR_REGISTRY[factor_name]
    module_name, class_name = module_path.rsplit(".", 1)

    try:
        full_module_path = f"backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.{module_name}"
        module = __import__(full_module_path, fromlist=[class_name])

        factor_class = getattr(module, class_name)

        _FACTOR_CLASS_CACHE[factor_name] = factor_class

        logger.info(f"[AlphaFactors] 成功加载因子类 {factor_name} from {module_name}")
        return factor_class

    except ImportError as e:
        logger.error(f"[AlphaFactors] 导入因子模块失败 [{factor_name}]: {e}")
        return None
    except AttributeError as e:
        logger.error(f"[AlphaFactors] 因子类不存在 [{factor_name}.{class_name}]: {e}")
        return None
    except Exception as e:
        logger.error(f"[AlphaFactors] 加载因子类异常 [{factor_name}]: {e}")
        return None


def compute_alpha_factor(factor_name: str, data: dict[str, pd.DataFrame]) -> pd.Series | None:
    """
    计算指定因子（统一入口）。

    Args:
        factor_name: 因子名称，如 "alpha001"
        data: 宽表格式数据，索引为日期，列为股票代码
              必须包含字段：open, high, low, close, volume

    Returns:
        pd.Series: 因子值序列（MultiIndex: date, symbol），
                   如果计算失败则返回 None

    Example:
        ```python
        data = {
            'open': df_open,
            'high': df_high,
            'low': df_low,
            'close': df_close,
            'volume': df_volume
        }

        factor_values = compute_alpha_factor("alpha001", data)
        ```
    """
    # 1. 加载因子类
    factor_class = get_factor_class(factor_name)
    if factor_class is None:
        logger.error(f"[AlphaFactors] 无法加载因子: {factor_name}")
        return None

    # 2. 实例化因子
    try:
        factor = factor_class()
    except Exception as e:
        logger.error(f"[AlphaFactors] 实例化因子失败 [{factor_name}]: {e}")
        return None

    # 3. 计算因子值
    try:
        result = factor.compute(data)
        logger.info(f"[AlphaFactors] 因子计算成功: {factor_name}, 结果形状: {result.shape}")
        return result
    except Exception as e:
        logger.error(f"[AlphaFactors] 因子计算失败 [{factor_name}]: {e}", exc_info=True)
        return None


# ==================== 因子查询 ====================


def list_available_factors() -> list[str]:
    """
    列出所有可用因子。

    Returns:
        List[str]: 因子名称列表
    """
    return sorted(_FACTOR_REGISTRY.keys())


def get_factor_metadata(factor_name: str) -> dict | None:
    """
    获取因子元数据。

    Args:
        factor_name: 因子名称

    Returns:
        dict: 因子元数据，如果因子不存在则返回 None
    """
    factor_class = get_factor_class(factor_name)
    if factor_class is None:
        return None

    try:
        factor = factor_class()
        return factor.to_dict()
    except Exception as e:
        logger.error(f"[AlphaFactors] 获取因子元数据失败 [{factor_name}]: {e}")
        return None


def get_all_factors_metadata() -> list[dict]:
    """
    获取所有因子的元数据。

    Returns:
        List[dict]: 因子元数据列表
    """
    metadata_list = []
    for factor_name in list_available_factors():
        metadata = get_factor_metadata(factor_name)
        if metadata:
            metadata_list.append(metadata)
    return metadata_list


def is_factor_available(factor_name: str) -> bool:
    """
    检查因子是否可用。

    Args:
        factor_name: 因子名称

    Returns:
        bool: 因子是否可用
    """
    return factor_name in _FACTOR_REGISTRY


# ==================== 批量计算（可选）====================


def compute_multiple_factors(
    factor_names: list[str], data: dict[str, pd.DataFrame], parallel: bool = False
) -> dict[str, pd.Series | None]:
    """
    批量计算多个因子。

    Args:
        factor_names: 因子名称列表
        data: 宽表格式数据
        parallel: 是否并行计算（默认 False）

    Returns:
        dict: {因子名称: 因子值序列}
    """
    if not parallel:
        results = {}
        for factor_name in factor_names:
            results[factor_name] = compute_alpha_factor(factor_name, data)
        return results

    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        results = {}
        with ThreadPoolExecutor(max_workers=4) as executor:
            future_to_name = {executor.submit(compute_alpha_factor, name, data): name for name in factor_names}

            for future in as_completed(future_to_name):
                factor_name = future_to_name[future]
                try:
                    results[factor_name] = future.result()
                except Exception as e:
                    logger.error(f"[AlphaFactors] 并行计算失败 [{factor_name}]: {e}")
                    results[factor_name] = None

        return results

    except ImportError:
        logger.warning("[AlphaFactors] concurrent.futures 不可用，降级为串行计算")
        return compute_multiple_factors(factor_names, data, parallel=False)


# ==================== 注册新因子（扩展接口）====================


def register_factor(factor_name: str, module_path: str) -> None:
    """
    注册新因子（用于动态扩展）。

    Args:
        factor_name: 因子名称，如 "alpha102"
        module_path: 模块路径，如 "momentum.Alpha102"

    Example:
        ```python
        register_factor("alpha102", "momentum.Alpha102")
        ```
    """
    if factor_name in _FACTOR_REGISTRY:
        logger.warning(f"[AlphaFactors] 因子已存在，将被覆盖: {factor_name}")

    _FACTOR_REGISTRY[factor_name] = module_path

    if factor_name in _FACTOR_CLASS_CACHE:
        del _FACTOR_CLASS_CACHE[factor_name]

    logger.info(f"[AlphaFactors] 注册新因子 {factor_name} -> {module_path}")


# ==================== 导出接口 ====================

__all__ = [
    # 基类
    "AlphaFactorBase",
    # 核心接口
    "compute_alpha_factor",
    "get_factor_class",
    # 查询接口
    "list_available_factors",
    "get_factor_metadata",
    "get_all_factors_metadata",
    "is_factor_available",
    # 批量计算
    "compute_multiple_factors",
    # 计算器
    "FactorCalculator",
    "calculate_factor",
    "calculate_factors",
    # 扩展接口
    "register_factor",
]


# ==================== 测试代码 ====================

if __name__ == "__main__":
    logger.info("=== Alpha 因子注册表测试 ===\n")

    # 1. 列出所有可用因子
    logger.info("可用因子列表:")
    factors = list_available_factors()
    logger.info(f"  共 {len(factors)} 个因子: {factors}\n")

    # 2. 检查因子可用性
    logger.info("检查因子可用性:")
    logger.info(f"  alpha001 可用: {is_factor_available('alpha001')}")
    logger.info(f"  alpha999 可用: {is_factor_available('alpha999')}\n")

    # 3. 获取因子元数据
    logger.info("获取因子元数据:")
    metadata = get_factor_metadata("alpha001")
    if metadata:
        logger.info(f"  {metadata}\n")

    # 4. 获取所有因子元数据
    logger.info("获取所有因子元数据:")
    all_metadata = get_all_factors_metadata()
    logger.info(f"  共 {len(all_metadata)} 个因子的元数据\n")

    # 5. 注册新因子
    logger.info("注册新因子:")
    register_factor("test_alpha", "momentum.TestAlpha")
    logger.info(f"  注册后可用因子数: {len(list_available_factors())}\n")

    logger.info("=== 测试完成 ===")


# ==================== 动态注册 Alpha001-191 ====================

# 自动注册 alpha001-101（使用适配器模式）
for i in range(1, 102):
    _FACTOR_REGISTRY[f"alpha{i:03d}"] = f"alpha101_complete.Alpha{i:03d}"

# 自动注册 alpha102-191（使用动态生成模式）
for i in range(102, 192):
    _FACTOR_REGISTRY[f"alpha{i:03d}"] = f"alpha191_complete.Alpha{i:03d}"

logger.info(f"[AlphaFactors] 已注册 {len(_FACTOR_REGISTRY)} 个因子 (alpha001-191)")
