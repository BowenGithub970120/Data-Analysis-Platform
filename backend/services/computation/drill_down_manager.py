"""
数据向下钻取管理器
支持多维度、多层级的数据钻取分析

优化特性：
1. 单例模式 - 避免重复初始化
2. Valkey 缓存 - 提升查询性能（替代内存缓存）
3. 时间维度 - 自动生成时间字段
4. 参数验证 - 增强健壮性
5. 错误处理 - 统一异常管理
6. 自动失效 - 数据库更新时自动清空缓存
"""

import importlib.util
import json
import logging
import os
from typing import Any

import pandas as pd

from backend.services.computation.inventory_data_computation import (
    CONFIG,
    InventoryDataLoader,
    TransactionDataTransformer,
    get_inventory_summary,
)

logger = logging.getLogger(__name__)

# 尝试导入 Valkey 缓存管理器
try:
    import sys

    backend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "backend")
    cache_manager_path = os.path.join(backend_path, "cache_manager.py")
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)

    if importlib.util.find_spec("cache_manager") is None and not os.path.exists(cache_manager_path):
        raise ImportError("cache_manager.py not found")

    from cache_manager import CacheManager

    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False
    logger.info("Valkey 缓存管理器未安装，回退到内存缓存")

# ===== 钻取维度层级定义 =====
DRILL_DOWN_HIERARCHY = {
    "业务维度": [
        "type_of_Business",  # 业务类型（最高层）
        "customer",  # 客户
        "category",  # 品类
        "factory_no",  # 厂号
        "box_no",  # 箱号（最细粒度）
    ],
    "地理维度": [
        "port",  # 港口（最高层）
        "warehouse",  # 仓库
        "customer",  # 客户
    ],
    "时间维度": [
        "year",  # 年
        "quarter",  # 季度
        "month",  # 月
        "week",  # 周
        "day",  # 日（最细粒度）
    ],
}

# 维度中文映射
DIMENSION_CN_MAP = {
    "type_of_Business": "业务类型",
    "customer": "客户",
    "category": "品类",
    "factory_no": "厂号",
    "box_no": "箱号",
    "port": "港口",
    "warehouse": "仓库",
    "year": "年份",
    "quarter": "季度",
    "month": "月份",
    "week": "周",
    "day": "日期",
}


class DrillDownManager:
    """
    数据钻取管理器（单例模式 + Valkey 缓存）

    优化特性：
    - 单例模式：全局唯一实例
    - 懒加载：按需加载数据
    - Valkey 缓存：分布式缓存，支持多进程
    - 自动失效：检测数据库文件变化，自动清空缓存
    - 时间维度：自动生成时间字段
    """

    _instance = None
    _initialized = False
    _lock = __import__("threading").Lock()  # 线程锁，防止多线程同时创建实例

    def __new__(cls):
        """单例模式：确保全局只有一个实例（线程安全双重检查锁定）"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化钻取管理器（只初始化一次）"""
        if self._initialized:
            return

        self.loader = InventoryDataLoader()
        self.transformer = TransactionDataTransformer()
        self._raw_data = None
        self._combined_data = None
        self._combined_data_with_time = None

        # 初始化 Valkey 缓存管理器
        self.cache_manager = None
        if CACHE_AVAILABLE:
            try:
                cache_config_path = os.path.join(
                    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "backend", "cache_config.json"
                )
                if os.path.exists(cache_config_path):
                    with open(cache_config_path, encoding="utf-8") as f:
                        config = json.load(f)
                    self.cache_manager = CacheManager(config)
                    logger.info("[OK] Valkey 缓存管理器初始化成功")
            except Exception as e:
                logger.warning(f"[WARN] Valkey 缓存管理器初始化失败: {e}")

        # 数据库文件监控
        self._db_path = CONFIG.db_path
        self._last_db_mtime = self._get_db_mtime()

        self._initialized = True
        logger.info("[OK] DrillDownManager 初始化完成（单例模式 + Valkey 缓存）")

    def _get_db_mtime(self) -> float:
        """获取数据库文件修改时间"""
        try:
            if os.path.exists(self._db_path):
                return os.path.getmtime(self._db_path)
        except Exception as _exc:
            logger.exception("Suppressed error in drill_down_manager")
            pass
        return 0.0

    def _check_db_updated(self) -> bool:
        """检查数据库是否更新"""
        current_mtime = self._get_db_mtime()
        if current_mtime > self._last_db_mtime:
            logger.info(f"🔄 检测到数据库更新: {self._db_path}")
            self._last_db_mtime = current_mtime
            return True
        return False

    @property
    def raw_data(self) -> pd.DataFrame:
        """懒加载原始数据（带数据库更新检测）"""
        # 检查数据库是否更新
        if self._check_db_updated():
            self.refresh_data()

        if self._raw_data is None:
            logger.info("🔄 加载原始数据...")
            self._raw_data = self.loader.load_data()
            logger.info(f"[OK] 原始数据加载完成：{len(self._raw_data)} 条记录")
        return self._raw_data

    @property
    def combined_data(self) -> pd.DataFrame:
        """懒加载合并数据（不含时间维度）"""
        if self._combined_data is None:
            logger.info("🔄 转换事务数据...")
            self._combined_data = self.transformer.combine_transaction_data(self.raw_data)
            logger.info(f"[OK] 事务数据转换完成：{len(self._combined_data)} 条记录")
        return self._combined_data

    @property
    def combined_data_with_time(self) -> pd.DataFrame:
        """懒加载合并数据（含时间维度）"""
        if self._combined_data_with_time is None:
            logger.info("🔄 添加时间维度...")
            self._combined_data_with_time = self._add_time_dimensions(self.combined_data.copy())
            logger.info("[OK] 时间维度添加完成")
        return self._combined_data_with_time

    def _add_time_dimensions(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        添加时间维度字段

        Args:
            df: 原始数据框

        Returns:
            添加时间维度后的数据框
        """
        if df.empty or "operation_date" not in df.columns:
            logger.warning("[WARN] 数据为空或缺少 operation_date 列，无法添加时间维度")
            return df

        try:
            # 确保日期格式正确
            df["operation_date"] = pd.to_datetime(df["operation_date"], errors="coerce")

            # 添加时间维度字段
            df["year"] = df["operation_date"].dt.year.astype(str)
            df["quarter"] = "Q" + df["operation_date"].dt.quarter.astype(str)
            df["month"] = df["operation_date"].dt.strftime("%Y-%m")
            df["week"] = df["operation_date"].dt.strftime("%Y-W%W")  # 修复：使用%W（周一为第一天）
            df["day"] = df["operation_date"].dt.strftime("%Y-%m-%d")

            logger.debug("[OK] 时间维度字段添加成功")
            return df
        except Exception as e:
            logger.error(f"[FAIL] 添加时间维度失败: {e}")
            return df

    def refresh_data(self):
        """
        刷新数据（清空内存缓存和 Valkey 缓存，重新加载）

        使用场景：数据库更新后自动调用
        """
        logger.info("🔄 刷新数据缓存...")

        # 清空内存缓存
        self._raw_data = None
        self._combined_data = None
        self._combined_data_with_time = None

        # 清空 Valkey 缓存
        if self.cache_manager:
            self.cache_manager.delete_pattern("inventory:drill_down:*")
            logger.info("[OK] Valkey 缓存已清空")

        logger.info("[OK] 数据缓存已刷新")

    def get_data_for_hierarchy(self, hierarchy_type: str) -> pd.DataFrame:
        """
        根据层级类型获取对应的数据

        Args:
            hierarchy_type: 层级类型

        Returns:
            数据框
        """
        if hierarchy_type == "时间维度":
            return self.combined_data_with_time
        else:
            return self.combined_data

    def get_drill_path(self, hierarchy_type: str) -> list[str]:
        """
        获取钻取路径（带验证）

        Args:
            hierarchy_type: 层级类型（业务维度/地理维度/时间维度）

        Returns:
            钻取路径列表

        Raises:
            ValueError: 无效的层级类型
        """
        if hierarchy_type not in DRILL_DOWN_HIERARCHY:
            valid_types = list(DRILL_DOWN_HIERARCHY.keys())
            raise ValueError(f"无效的层级类型: {hierarchy_type}，有效类型: {valid_types}")

        return DRILL_DOWN_HIERARCHY[hierarchy_type]

    def validate_level(self, level: str, hierarchy_type: str) -> bool:
        """
        验证层级是否有效

        Args:
            level: 层级名称
            hierarchy_type: 层级类型

        Returns:
            是否有效
        """
        drill_path = DRILL_DOWN_HIERARCHY.get(hierarchy_type, [])
        return level in drill_path

    def drill_down(
        self,
        current_level: str,
        filter_value: str | None = None,
        hierarchy_type: str = "业务维度",
        start_date: str | None = None,
        end_date: str | None = None,
        target_field: str = "weight",
        initial_inventory: float = 0.0,
        additional_filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        执行向下钻取（增强版：参数验证 + 错误处理）

        Args:
            current_level: 当前层级（如 "customer"）
            filter_value: 当前层级的筛选值（如 "客户A"）
            hierarchy_type: 层级类型
            start_date: 起始日期（格式：YYYY-MM-DD）
            end_date: 结束日期（格式：YYYY-MM-DD）
            target_field: 目标字段
            initial_inventory: 初始库存
            additional_filters: 额外筛选条件

        Returns:
            钻取结果字典

        Raises:
            ValueError: 参数验证失败
        """
        # 1. 参数验证
        try:
            drill_path = self.get_drill_path(hierarchy_type)
        except ValueError as e:
            return {"status": "error", "message": str(e), "data": []}

        if not self.validate_level(current_level, hierarchy_type):
            return {"status": "error", "message": f"无效的层级: {current_level}，有效层级: {drill_path}", "data": []}

        # 2. 日期验证
        if start_date:
            try:
                pd.to_datetime(start_date, format="%Y-%m-%d")
            except Exception as _exc:
                logger.exception("Suppressed error in drill_down_manager")
                return {"status": "error", "message": f"日期格式错误: {start_date}，应为 YYYY-MM-DD", "data": []}

        if end_date:
            try:
                pd.to_datetime(end_date, format="%Y-%m-%d")
            except Exception as _exc:
                logger.exception("Suppressed error in drill_down_manager")
                return {"status": "error", "message": f"日期格式错误: {end_date}，应为 YYYY-MM-DD", "data": []}

        # 3. 确定下一层级
        current_index = drill_path.index(current_level)
        if current_index >= len(drill_path) - 1:
            return {
                "status": "bottom_level",
                "message": f"已到达最底层级: {DIMENSION_CN_MAP.get(current_level, current_level)}",
                "current_level": current_level,
                "data": [],
            }

        next_level = drill_path[current_index + 1]

        # 4. 获取对应的数据（根据层级类型）
        try:
            filtered_data = self.get_data_for_hierarchy(hierarchy_type).copy()
        except Exception as e:
            logger.error(f"[FAIL] 获取数据失败: {e}")
            return {"status": "error", "message": f"获取数据失败: {str(e)}", "data": []}

        # 5. 应用筛选条件
        if filter_value and current_level in filtered_data.columns:
            filtered_data = filtered_data[filtered_data[current_level] == filter_value]

        if additional_filters:
            for key, value in additional_filters.items():
                if key in filtered_data.columns:
                    if isinstance(value, list):
                        filtered_data = filtered_data[filtered_data[key].isin(value)]
                    else:
                        filtered_data = filtered_data[filtered_data[key] == value]

        # 6. 检查数据是否为空
        if filtered_data.empty:
            return {
                "status": "no_data",
                "message": "筛选后无数据",
                "current_level": current_level,
                "next_level": next_level,
                "data": [],
            }

        # 7. 调用库存汇总函数
        try:
            summary_df = get_inventory_summary(
                combined_df=filtered_data,
                target_field=target_field,
                start_date=start_date,
                end_date=end_date,
                initial_inventory=initial_inventory,
                group_by_columns=[next_level],
            )
        except Exception as e:
            logger.error(f"[FAIL] 库存汇总失败: {e}")
            return {"status": "error", "message": f"库存汇总失败: {str(e)}", "data": []}

        if summary_df.empty:
            return {
                "status": "no_data",
                "message": "汇总后无数据",
                "current_level": current_level,
                "next_level": next_level,
                "data": [],
            }

        # 8. 聚合到下一层级（取最新日期的数据）
        if "operation_date" in summary_df.columns:
            latest_date = summary_df["operation_date"].max()
            summary_df = summary_df[summary_df["operation_date"] == latest_date]

        # 9. 格式化结果
        result_data = []
        for _, row in summary_df.iterrows():
            item = {
                "dimension": next_level,
                "dimension_cn": DIMENSION_CN_MAP.get(next_level, next_level),
                "value": row[next_level],
                "inventory": round(row.get("actual_net_inventory", 0), 2),
                "can_drill_down": current_index + 1 < len(drill_path) - 1,
            }
            result_data.append(item)

        # 10. 按库存降序排序
        result_data = sorted(result_data, key=lambda x: x["inventory"], reverse=True)

        return {
            "status": "success",
            "current_level": current_level,
            "current_level_cn": DIMENSION_CN_MAP.get(current_level, current_level),
            "current_value": filter_value,
            "next_level": next_level,
            "next_level_cn": DIMENSION_CN_MAP.get(next_level, next_level),
            "drill_path": [DIMENSION_CN_MAP.get(level, level) for level in drill_path[: current_index + 2]],
            "data": result_data,
            "total_count": len(result_data),
            "total_inventory": sum(item["inventory"] for item in result_data),
        }

    def drill_up(self, current_level: str, hierarchy_type: str = "业务维度") -> dict[str, Any]:
        """
        执行向上钻取（返回上一层级）

        Args:
            current_level: 当前层级
            hierarchy_type: 层级类型

        Returns:
            上一层级信息
        """
        drill_path = self.get_drill_path(hierarchy_type)

        if current_level not in drill_path:
            raise ValueError(f"无效的层级: {current_level}")

        current_index = drill_path.index(current_level)

        if current_index == 0:
            return {
                "status": "top_level",
                "message": f"已到达最顶层级: {DIMENSION_CN_MAP.get(current_level, current_level)}",
                "current_level": current_level,
            }

        previous_level = drill_path[current_index - 1]

        return {
            "status": "success",
            "current_level": current_level,
            "previous_level": previous_level,
            "previous_level_cn": DIMENSION_CN_MAP.get(previous_level, previous_level),
        }

    def get_breadcrumb(
        self, current_level: str, filters: dict[str, str], hierarchy_type: str = "业务维度"
    ) -> list[dict[str, str]]:
        """
        生成面包屑导航

        Args:
            current_level: 当前层级
            filters: 各层级的筛选值
            hierarchy_type: 层级类型

        Returns:
            面包屑列表
        """
        drill_path = self.get_drill_path(hierarchy_type)

        if current_level not in drill_path:
            return []

        current_index = drill_path.index(current_level)
        breadcrumb = []

        for i in range(current_index + 1):
            level = drill_path[i]
            breadcrumb.append(
                {
                    "level": level,
                    "level_cn": DIMENSION_CN_MAP.get(level, level),
                    "value": filters.get(level, "全部"),
                    "is_current": i == current_index,
                }
            )

        return breadcrumb

    def multi_dimension_drill(
        self,
        dimensions: list[str],
        filters: dict[str, Any] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        target_field: str = "weight",
        initial_inventory: float = 0.0,
    ) -> dict[str, Any]:
        """
        多维度同时钻取

        Args:
            dimensions: 维度列表（如 ["customer", "category"]）
            filters: 筛选条件
            start_date: 起始日期
            end_date: 结束日期
            target_field: 目标字段
            initial_inventory: 初始库存

        Returns:
            多维度钻取结果
        """
        # 1. 应用筛选条件
        filtered_data = self.combined_data.copy()

        if filters:
            for key, value in filters.items():
                if key in filtered_data.columns:
                    if isinstance(value, list):
                        filtered_data = filtered_data[filtered_data[key].isin(value)]
                    else:
                        filtered_data = filtered_data[filtered_data[key] == value]

        if filtered_data.empty:
            return {"status": "no_data", "message": "筛选后无数据", "data": []}

        # 2. 验证维度是否存在
        valid_dimensions = [dim for dim in dimensions if dim in filtered_data.columns]

        if not valid_dimensions:
            return {"status": "error", "message": f"无效的维度: {dimensions}", "data": []}

        # 3. 调用库存汇总函数
        summary_df = get_inventory_summary(
            combined_df=filtered_data,
            target_field=target_field,
            start_date=start_date,
            end_date=end_date,
            initial_inventory=initial_inventory,
            group_by_columns=valid_dimensions,
        )

        if summary_df.empty:
            return {"status": "no_data", "message": "汇总后无数据", "data": []}

        # 4. 取最新日期的数据
        if "operation_date" in summary_df.columns:
            latest_date = summary_df["operation_date"].max()
            summary_df = summary_df[summary_df["operation_date"] == latest_date]

        # 5. 格式化结果
        result_data = summary_df.to_dict("records")

        return {
            "status": "success",
            "dimensions": valid_dimensions,
            "dimensions_cn": [DIMENSION_CN_MAP.get(dim, dim) for dim in valid_dimensions],
            "data": result_data,
            "total_count": len(result_data),
        }


# ===== 便捷函数 =====


def drill_down_inventory(
    current_level: str,
    filter_value: str | None = None,
    hierarchy_type: str = "业务维度",
    start_date: str | None = None,
    end_date: str | None = None,
    target_field: str = "weight",
) -> dict[str, Any]:
    """
    便捷函数：执行库存数据向下钻取

    示例：
        # 从业务类型钻取到客户
        result = drill_down_inventory(
            current_level="type_of_Business",
            filter_value="自营",
            hierarchy_type="业务维度"
        )

        # 从客户钻取到品类
        result = drill_down_inventory(
            current_level="customer",
            filter_value="客户A",
            hierarchy_type="业务维度"
        )
    """
    manager = DrillDownManager()
    return manager.drill_down(
        current_level=current_level,
        filter_value=filter_value,
        hierarchy_type=hierarchy_type,
        start_date=start_date,
        end_date=end_date,
        target_field=target_field,
    )


def get_top_level_summary(
    hierarchy_type: str = "业务维度",
    start_date: str | None = None,
    end_date: str | None = None,
    target_field: str = "weight",
    initial_inventory: float = 0.0,
) -> dict[str, Any]:
    """
    获取顶层汇总数据（优化版：直接统计，不使用drill_down）

    Args:
        hierarchy_type: 层级类型
        start_date: 起始日期（格式：YYYY-MM-DD）
        end_date: 结束日期（格式：YYYY-MM-DD）
        target_field: 目标字段
        initial_inventory: 初始库存

    Returns:
        顶层汇总结果

    Raises:
        ValueError: 参数验证失败
    """
    manager = DrillDownManager()

    # 参数验证
    try:
        drill_path = manager.get_drill_path(hierarchy_type)
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    if not drill_path:
        return {"status": "error", "message": "无效的层级类型"}

    # 日期验证
    if start_date:
        try:
            pd.to_datetime(start_date, format="%Y-%m-%d")
        except Exception as _exc:
            logger.exception("Suppressed error in drill_down_manager")
            return {"status": "error", "message": f"日期格式错误: {start_date}"}

    if end_date:
        try:
            pd.to_datetime(end_date, format="%Y-%m-%d")
        except Exception as _exc:
            logger.exception("Suppressed error in drill_down_manager")
            return {"status": "error", "message": f"日期格式错误: {end_date}"}

    top_level = drill_path[0]

    # 获取对应的数据
    try:
        filtered_data = manager.get_data_for_hierarchy(hierarchy_type).copy()
    except Exception as e:
        logger.error(f"[FAIL] 获取数据失败: {e}")
        return {"status": "error", "message": f"获取数据失败: {str(e)}"}

    if filtered_data.empty:
        return {"status": "no_data", "message": "数据为空", "current_level": top_level, "data": []}

    # 调用库存汇总函数
    try:
        summary_df = get_inventory_summary(
            combined_df=filtered_data,
            target_field=target_field,
            start_date=start_date,
            end_date=end_date,
            initial_inventory=initial_inventory,
            group_by_columns=[top_level],
        )
    except Exception as e:
        logger.error(f"[FAIL] 库存汇总失败: {e}")
        return {"status": "error", "message": f"库存汇总失败: {str(e)}"}

    if summary_df.empty:
        return {"status": "no_data", "message": "汇总后无数据", "current_level": top_level, "data": []}

    # 取最新日期的数据
    if "operation_date" in summary_df.columns:
        latest_date = summary_df["operation_date"].max()
        summary_df = summary_df[summary_df["operation_date"] == latest_date]

    # 格式化结果
    result_data = []
    for _, row in summary_df.iterrows():
        item = {
            "dimension": top_level,
            "dimension_cn": DIMENSION_CN_MAP.get(top_level, top_level),
            "value": row[top_level],
            "inventory": round(row.get("actual_net_inventory", 0), 2),
            "can_drill_down": len(drill_path) > 1,
        }
        result_data.append(item)

    # 按库存降序排序
    result_data = sorted(result_data, key=lambda x: x["inventory"], reverse=True)

    # 确定下一层级
    next_level = drill_path[1] if len(drill_path) > 1 else None

    return {
        "status": "success",
        "current_level": top_level,
        "current_level_cn": DIMENSION_CN_MAP.get(top_level, top_level),
        "next_level": next_level,
        "next_level_cn": DIMENSION_CN_MAP.get(next_level, next_level) if next_level else None,
        "drill_path": [DIMENSION_CN_MAP.get(top_level, top_level)],
        "data": result_data,
        "total_count": len(result_data),
        "total_inventory": sum(item["inventory"] for item in result_data),
    }


__all__ = [
    "DrillDownManager",
    "drill_down_inventory",
    "get_top_level_summary",
    "DRILL_DOWN_HIERARCHY",
    "DIMENSION_CN_MAP",
]
