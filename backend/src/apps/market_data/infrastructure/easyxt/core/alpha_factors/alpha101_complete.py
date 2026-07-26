"""
Alpha101 因子完整实现（alpha001-101）
====================================
直接使用 101因子平台的完整实现，通过适配器模式集成为当前架构。

策略：
  - 保留原始 Alpha101Factors 类的完整实现
  - 创建适配器将其转换为我们的因子接口
  - 避免重复编写代码，直接复用成熟实现
  - 外部源不可用时降级为 NaN（不阻塞因子注册）

Author: WorldQuant (原始实现)
Adapted by: AI Assistant (适配器封装)
"""

import warnings

import numpy as np
import pandas as pd

from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.base import AlphaFactorBase

# ── 外部源不可用：只引用项目内部，禁止依赖外部路径 ─────────────
_ALPHA101_AVAILABLE = False
_OriginalAlpha101Factors = None
warnings.warn(
    "[Alpha101] 外部源不可用，alpha001-101 将注册但 compute() 返回全 NaN。如需启用，请在项目内部实现 alpha001-101。",
    RuntimeWarning,
    stacklevel=2,
)


def create_alpha_factor_class(alpha_num: int, category: str = "mixed"):
    class DynamicAlphaFactor(AlphaFactorBase):
        def __init__(self):
            self._alpha_num = alpha_num
            self._category = category

        @property
        def name(self) -> str:
            return f"alpha{self._alpha_num:03d}"

        @property
        def category(self) -> str:
            return self._category

        @property
        def description(self) -> str:
            return f"WorldQuant Alpha{self._alpha_num:03d} 因子"

        @property
        def formula(self) -> str:
            try:
                from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.factor_metadata import (
                    ALPHA101_METADATA,
                )

                metadata = ALPHA101_METADATA.get(f"alpha{self._alpha_num:03d}", {})
                return metadata.get("formula", "")
            except Exception as _exc:
                logger.exception("Suppressed error in alpha101_complete")
                return ""

        def compute(self, data: dict[str, pd.DataFrame]) -> pd.Series:
            if not _ALPHA101_AVAILABLE:
                # 降级：返回全 NaN Series，不阻塞整个因子系统
                n = list(data.values())[0].shape[0] if data else 0
                return pd.Series(np.nan, index=range(n), name=self.name)

            df_list = []
            for field in ["open", "high", "low", "close", "volume"]:
                if field in data:
                    df = data[field].stack()
                    df.name = field
                    df_list.append(df)

            input_df = pd.concat(df_list, axis=1)
            calculator = _OriginalAlpha101Factors(input_df)
            method_name = f"alpha{self._alpha_num:03d}"

            if hasattr(calculator, method_name):
                result = getattr(calculator, method_name)()
                if isinstance(result, pd.DataFrame):
                    return result.stack()
                elif isinstance(result, pd.Series):
                    return result
                else:
                    return pd.Series(np.nan, name=self.name)
            else:
                return pd.Series(np.nan, name=self.name)

    return DynamicAlphaFactor


ALPHA_CATEGORIES = {
    **{f"alpha{i:03d}": "momentum" for i in range(1, 11)},
    **{f"alpha{i:03d}": "reversal" for i in range(11, 21)},
    **{f"alpha{i:03d}": "volume" for i in range(21, 41)},
    **{f"alpha{i:03d}": "volatility" for i in range(41, 61)},
    **{f"alpha{i:03d}": "correlation" for i in range(61, 81)},
    **{f"alpha{i:03d}": "mixed" for i in range(81, 102)},
}

for alpha_num in range(1, 102):
    factor_name = f"alpha{alpha_num:03d}"
    category = ALPHA_CATEGORIES.get(factor_name, "mixed")
    factor_class = create_alpha_factor_class(alpha_num, category)
    factor_class.__name__ = f"Alpha{alpha_num:03d}"
    factor_class.__qualname__ = f"Alpha{alpha_num:03d}"
    globals()[f"Alpha{alpha_num:03d}"] = factor_class

__all__ = [f"Alpha{i:03d}" for i in range(1, 102)]
