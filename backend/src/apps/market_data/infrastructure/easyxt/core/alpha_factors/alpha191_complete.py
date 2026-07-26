"""
Alpha191 因子模块（alpha102-191）
================================

策略：
  - alpha102-191 在项目内部实现完成前，compute() 降级返回全 NaN Series
  - 因子仍正常注册，保证因子系统整体可用
  - 只引用项目内部路径，禁止依赖外部目录

注意：WorldQuant Alpha191 公式的完整计算需要内部实现。
当前模块在内部实现不可用时，compute() 返回 NaN 而非抛异常，保证因子系统整体可用。

Author: AI Assistant
"""

import warnings  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# ── 外部源不可用：只引用项目内部，禁止依赖外部路径 ─────────────
_ALPHA191_AVAILABLE = False
_OriginalAlpha191Factors = None
warnings.warn(
    "[Alpha191] 外部源不可用，alpha102-191 将注册但 compute() 返回全 NaN。如需启用，请在项目内部实现 alpha102-191。",
    RuntimeWarning,
    stacklevel=2,
)

from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.base import AlphaFactorBase  # noqa: E402

# ── 因子分类映射 ─────────────────────────────────────────
_CATEGORIES = {
    "alpha102": "mixed",
    "alpha103": "mixed",
    "alpha104": "mixed",
    "alpha105": "mixed",
    "alpha106": "mixed",
    "alpha107": "mixed",
    "alpha108": "mixed",
    "alpha109": "mixed",
    "alpha110": "mixed",
    "alpha111": "mixed",
    "alpha112": "mixed",
    "alpha113": "mixed",
    "alpha114": "mixed",
    "alpha115": "mixed",
    "alpha116": "mixed",
    "alpha117": "mixed",
    "alpha118": "mixed",
    "alpha119": "mixed",
    "alpha120": "mixed",
    "alpha121": "mixed",
    "alpha122": "mixed",
    "alpha123": "mixed",
    "alpha124": "mixed",
    "alpha125": "mixed",
    "alpha126": "mixed",
    "alpha127": "mixed",
    "alpha128": "mixed",
    "alpha129": "mixed",
    "alpha130": "mixed",
    "alpha131": "mixed",
    "alpha132": "mixed",
    "alpha133": "mixed",
    "alpha134": "mixed",
    "alpha135": "mixed",
    "alpha136": "mixed",
    "alpha137": "mixed",
    "alpha138": "mixed",
    "alpha139": "mixed",
    "alpha140": "mixed",
    "alpha141": "mixed",
    "alpha142": "mixed",
    "alpha143": "mixed",
    "alpha144": "mixed",
    "alpha145": "mixed",
    "alpha146": "mixed",
    "alpha147": "mixed",
    "alpha148": "mixed",
    "alpha149": "mixed",
    "alpha150": "mixed",
    "alpha151": "mixed",
    "alpha152": "mixed",
    "alpha153": "mixed",
    "alpha154": "mixed",
    "alpha155": "mixed",
    "alpha156": "mixed",
    "alpha157": "mixed",
    "alpha158": "mixed",
    "alpha159": "mixed",
    "alpha160": "mixed",
    "alpha161": "mixed",
    "alpha162": "mixed",
    "alpha163": "mixed",
    "alpha164": "mixed",
    "alpha165": "mixed",
    "alpha166": "mixed",
    "alpha167": "mixed",
    "alpha168": "mixed",
    "alpha169": "mixed",
    "alpha170": "mixed",
    "alpha171": "mixed",
    "alpha172": "mixed",
    "alpha173": "mixed",
    "alpha174": "mixed",
    "alpha175": "mixed",
    "alpha176": "mixed",
    "alpha177": "mixed",
    "alpha178": "mixed",
    "alpha179": "mixed",
    "alpha180": "mixed",
    "alpha181": "mixed",
    "alpha182": "mixed",
    "alpha183": "mixed",
    "alpha184": "mixed",
    "alpha185": "mixed",
    "alpha186": "mixed",
    "alpha187": "mixed",
    "alpha188": "mixed",
    "alpha189": "mixed",
    "alpha190": "mixed",
    "alpha191": "mixed",
}


def create_alpha_factor_class(alpha_num: int, category: str = "mixed"):

    class DynamicAlpha191Factor(AlphaFactorBase):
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
            try:
                from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.factor_metadata import (
                    ALPHA191_METADATA,  # noqa: E402
                )

                meta = ALPHA191_METADATA.get(f"alpha{self._alpha_num:03d}", {})
                return meta.get("description", "")
            except Exception as _exc:
                logger.exception("Suppressed error in alpha191_complete")
                return ""

        @property
        def formula(self) -> str:
            try:
                from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.factor_metadata import (
                    ALPHA191_METADATA,  # noqa: E402
                )

                meta = ALPHA191_METADATA.get(f"alpha{self._alpha_num:03d}", {})
                return meta.get("formula", "")
            except Exception as _exc:
                logger.exception("Suppressed error in alpha191_complete")
                return ""

        def compute(self, data: dict[str, pd.DataFrame]) -> pd.Series:
            if not _ALPHA191_AVAILABLE:
                n = list(data.values())[0].shape[0] if data else 0
                return pd.Series(np.nan, index=range(n), name=self.name)
            df_list = []
            for field in ["open", "high", "low", "close", "volume"]:
                if field in data:
                    df = data[field].stack()
                    df.name = field
                    df_list.append(df)
            input_df = pd.concat(df_list, axis=1)
            method_name = f"alpha{self._alpha_num:03d}"
            if hasattr(_OriginalAlpha191Factors, method_name):
                result = getattr(_OriginalAlpha191Factors, method_name)(input_df)
                if isinstance(result, pd.DataFrame):
                    return result.stack()
                elif isinstance(result, pd.Series):
                    return result
                else:
                    return pd.Series(np.nan, name=self.name)
            else:
                return pd.Series(np.nan, name=self.name)

    return DynamicAlpha191Factor


# ── 动态生成 alpha102-191 ─────────────────────────────────
for alpha_num in range(102, 192):
    factor_name = f"alpha{alpha_num:03d}"
    category = _CATEGORIES.get(factor_name, "mixed")
    factor_class = create_alpha_factor_class(alpha_num, category)
    factor_class.__name__ = f"Alpha{alpha_num:03d}"
    factor_class.__qualname__ = f"Alpha{alpha_num:03d}"
    globals()[f"Alpha{alpha_num:03d}"] = factor_class

__all__ = [f"Alpha{i:03d}" for i in range(102, 192)]
