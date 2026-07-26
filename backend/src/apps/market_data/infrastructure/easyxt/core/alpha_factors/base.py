import logging

logger = logging.getLogger(__name__)

"""
Alpha 因子基类
==============
为 WorldQuant Alpha101/Alpha191 因子提供统一接口。

设计原则：
  - 每个因子一个类，继承 AlphaFactorBase
  - 实现 compute() 方法，输入宽表，输出 Series
  - 支持 Alphalens 格式（MultiIndex: date, symbol）

Author: AI Assistant
"""

from abc import ABC, abstractmethod
from typing import Any

import pandas as pd


class AlphaFactorBase(ABC):
    """
    Alpha 因子基类

    所有 Alpha 因子必须继承此类并实现抽象方法。
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """
        因子名称（唯一标识符）

        Returns:
            str: 因子名称，如 "alpha001"
        """
        pass

    @property
    @abstractmethod
    def category(self) -> str:
        """
        因子分类

        Returns:
            str: 分类名称，如 "momentum"（动量）、"reversal"（反转）、
                 "volume"（量价）、"volatility"（波动率）、"correlation"（相关性）
        """
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """
        因子描述

        Returns:
            str: 因子的简短描述
        """
        pass

    @property
    def formula(self) -> str:
        """
        因子公式（可选）

        Returns:
            str: WorldQuant 公式表达式
        """
        return ""

    @property
    def author(self) -> str:
        """
        因子作者（可选）

        Returns:
            str: 作者名称
        """
        return "WorldQuant"

    @abstractmethod
    def compute(self, data: pd.DataFrame) -> pd.Series:
        """
        计算因子值（核心方法）

        Args:
            data: 宽表格式数据，索引为日期，列为股票代码
                  必须包含字段：open, high, low, close, volume
                  可选字段：amount, vwap, returns 等

                  示例：
                  ```
                            000001.SZ  000002.SZ  600000.SH
                  date
                  2024-01-01    10.5       20.3       15.2
                  2024-01-02    10.8       20.1       15.5
                  ```

        Returns:
            pd.Series: 因子值序列，MultiIndex 格式 (date, symbol)

                      示例：
                      ```
                      date        symbol
                      2024-01-01  000001.SZ    0.23
                                  000002.SZ   -0.15
                                  600000.SH    0.08
                      2024-01-02  000001.SZ    0.31
                                  000002.SZ   -0.22
                                  600000.SH    0.12
                      dtype: float64
                      ```

        注意：
            - 返回的 Series 必须是 MultiIndex 格式，与 Alphalens 兼容
            - 如果计算结果是 DataFrame，使用 .stack() 转换为 Series
            - 处理好 NaN 值，避免影响后续分析
        """
        pass

    def to_dict(self) -> dict[str, Any]:
        """
        转换为字典格式（用于 API 返回）

        Returns:
            dict: 因子元数据
        """
        return {
            "value": self.name,
            "label": self.name.upper(),
            "description": self.description,
            "category": self.category,
            "formula": self.formula,
            "author": self.author,
            "implemented": True,
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self.name} ({self.category})>"


class SimpleAlphaFactor(AlphaFactorBase):
    """
    简单因子基类（用于快速定义因子）

    适用于不需要复杂逻辑的因子，只需提供元数据和计算函数。

    Example:
        ```python
        def compute_alpha001(data):
            # 计算逻辑
            return factor_series

        Alpha001 = SimpleAlphaFactor(
            name="alpha001",
            category="momentum",
            description="基于价格动量的因子",
            compute_func=compute_alpha001
        )
        ```
    """

    def __init__(
        self, name: str, category: str, description: str, compute_func, formula: str = "", author: str = "WorldQuant"
    ):
        self._name = name
        self._category = category
        self._description = description
        self._compute_func = compute_func
        self._formula = formula
        self._author = author

    @property
    def name(self) -> str:
        return self._name

    @property
    def category(self) -> str:
        return self._category

    @property
    def description(self) -> str:
        return self._description

    @property
    def formula(self) -> str:
        return self._formula

    @property
    def author(self) -> str:
        return self._author

    def compute(self, data: pd.DataFrame) -> pd.Series:
        return self._compute_func(data)


# 测试代码
if __name__ == "__main__":
    import numpy as np

    # 创建测试数据
    dates = pd.date_range("2024-01-01", periods=10, freq="D")
    symbols = ["000001.SZ", "000002.SZ", "600000.SH"]

    # 创建宽表格式数据
    test_data = {}
    for field in ["open", "high", "low", "close", "volume"]:
        test_data[field] = pd.DataFrame(np.random.randn(10, 3) * 10 + 100, index=dates, columns=symbols)

    logger.info("测试数据示例（close）:")
    logger.info(test_data["close"].head())

    # 定义一个简单的测试因子
    def compute_test_factor(data):
        close = data["close"]
        returns = close.pct_change()
        factor = returns.rolling(5).mean()
        return factor.stack()

    test_factor = SimpleAlphaFactor(
        name="test_alpha", category="momentum", description="测试因子", compute_func=compute_test_factor
    )

    logger.info(f"\n因子信息: {test_factor}")
    logger.info(f"因子元数据: {test_factor.to_dict()}")

    # 计算因子
    result = test_factor.compute(test_data)
    logger.info("\n因子计算结果:")
    logger.info(result.head(10))
    logger.info(f"\n结果形状: {result.shape}")
    logger.info(f"结果索引类型: {type(result.index)}")
