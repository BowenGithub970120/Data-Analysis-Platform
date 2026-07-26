"""
因子预处理 — 管线编排

将 outlier → standardize → neutralize 串联为可配置的预处理管线。
"""

import logging
from typing import Literal

import pandas as pd

from .neutralize import barra_neutralization, industry_neutralization, market_value_neutralization
from .outlier import ext_out_3std_list, ext_out_mad
from .standardize import z_score

logger = logging.getLogger(__name__)


class PreprocessPipeline:
    """因子预处理管线

    按顺序执行: 去极值 → 标准化 → 中性化

    用法:
        pipe = PreprocessPipeline(
            outlier_method='3std',
            standardize_method='zscore',
            neutralize_methods=['market_value'],
        )
        df_clean = pipe.apply(df, factor_list=['my_factor'])
    """

    def __init__(
        self,
        outlier_method: Literal["3std", "mad", "none"] = "3std",
        standardize_method: Literal["zscore", "none"] = "zscore",
        neutralize_methods: list[Literal["market_value", "industry", "barra"]] | None = None,
        noise_std: float = 1e-10,
        market_cap_col: str = "total_mv",
        industry_col: str = "industry",
        barra_factor_cols: list[str] | None = None,
    ):
        self.outlier_method = outlier_method
        self.standardize_method = standardize_method
        self.neutralize_methods = neutralize_methods or []
        self.noise_std = noise_std
        self.market_cap_col = market_cap_col
        self.industry_col = industry_col
        self.barra_factor_cols = barra_factor_cols

    def apply(self, df: pd.DataFrame, factor_list: list[str]) -> pd.DataFrame:
        """执行完整预处理管线"""
        if df.empty:
            return df

        # Step 1: 去极值
        if self.outlier_method == "3std":
            df = ext_out_3std_list(df, factor_list, self.noise_std)
            logger.info(f"预处理: 3-sigma 极值处理完成 ({len(factor_list)} 个因子)")
        elif self.outlier_method == "mad":
            df = ext_out_mad(df, factor_list)
            logger.info(f"预处理: MAD 极值处理完成 ({len(factor_list)} 个因子)")

        # Step 2: 标准化
        if self.standardize_method == "zscore":
            df = z_score(df, factor_list)
            logger.info(f"预处理: Z-score 标准化完成 ({len(factor_list)} 个因子)")

        # Step 3: 中性化 (可能有多种)
        for method in self.neutralize_methods:
            if method == "market_value":
                df = market_value_neutralization(df, factor_list, self.market_cap_col)
                logger.info("预处理: 市值中性化完成")
            elif method == "industry":
                df = industry_neutralization(df, factor_list, self.industry_col)
                logger.info("预处理: 行业中性化完成")
            elif method == "barra":
                df = barra_neutralization(df, factor_list, self.barra_factor_cols)
                logger.info("预处理: Barra 中性化完成")

        return df


def quick_preprocess(
    df: pd.DataFrame,
    factor_list: list[str],
    outlier: Literal["3std", "mad", "none"] = "3std",
    standardize: Literal["zscore", "none"] = "zscore",
    neutralize: list[str] | None = None,
) -> pd.DataFrame:
    """快速预处理 (一行调用)

    等价于:
        PreprocessPipeline(outlier, standardize, neutralize).apply(df, factor_list)
    """
    pipe = PreprocessPipeline(
        outlier_method=outlier,
        standardize_method=standardize,
        neutralize_methods=neutralize or [],
    )
    return pipe.apply(df, factor_list)
