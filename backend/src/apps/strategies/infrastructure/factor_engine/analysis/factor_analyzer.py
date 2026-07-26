"""
因子分析引擎 — 编排器

完整的因子分析流程: IC分析 + 分组回测 + 多空组合 + IC衰减 + IC自相关 + 图表序列化

用法:
    from factor_engine.analysis.factor_analyzer import FactorAnalyzer

    analyzer = FactorAnalyzer(factor_name='my_factor', group_cnt=5, period=1)
    result = analyzer.run(df_with_factor_and_returns)
    # result 包含 ic_summary, group_stats, charts 等全部数据
"""

import logging

import pandas as pd

from ..preprocess import quick_preprocess
from .chart_serializer import (
    serialize_group_return,
    serialize_ic_autocorr,
    serialize_ic_decay,
    serialize_ic_density,
    serialize_ic_sequential,
    serialize_stats_tables,
)
from .group_backtest import calc_group_pnl, calc_group_stats, grouping_factor
from .ic_analyzer import calc_ic_series, calc_ic_summary
from .ic_autocorr import calc_ic_autocorrelation
from .ic_decay import calc_ic_decay, calc_pct_lag

logger = logging.getLogger(__name__)


class FactorAnalyzer:
    """因子分析器 — 一键完成 IC + 分组 + 多空 + 图表

    替代 art 项目 factor_analysis_node.py 和 factor_ic_calculation_node.py 的空壳实现。
    """

    def __init__(
        self,
        factor_name: str,
        group_cnt: int = 5,
        period: int = 1,
        predict_direction: int = 0,
        commission: float = 0.002,
        # 预处理选项
        preprocess_outlier: str = "3std",  # '3std' | 'mad' | 'none'
        preprocess_standardize: str = "zscore",  # 'zscore' | 'none'
        preprocess_neutralize: list | None = None,  # ['market_value', 'industry']
    ):
        self.factor_name = factor_name
        self.group_cnt = max(2, min(20, group_cnt))
        self.period = period
        self.predict_direction = predict_direction
        self.commission = commission
        self.preprocess_outlier = preprocess_outlier
        self.preprocess_standardize = preprocess_standardize
        self.preprocess_neutralize = preprocess_neutralize or []

    def run(
        self,
        df: pd.DataFrame,
        date_col: str = "date",
        return_col: str | None = None,
        run_ic_decay: bool = True,
        run_ic_autocorr: bool = True,
    ) -> dict:
        """执行完整因子分析

        Args:
            df: 含因子列和收益率列的 DataFrame
                必须列: date, symbol, {factor_name}
                收益列: {period}day_return (如 1day_return, 5day_return)
                可选列: unable_trade, total_mv, industry (用于预处理)
            date_col: 日期列名
            return_col: 指定收益率列名 (默认用 {period}day_return)
            run_ic_decay: 是否计算 IC 衰减
            run_ic_autocorr: 是否计算 IC 自相关

        Returns:
            dict: {
                'ic_summary': {...},
                'ic_series': {...},
                'group_stats': [...],
                'group_return_chart': {...},
                'ic_sequential_chart': {...},
                'ic_density_chart': {...},
                'ic_decay_chart': {...} | None,
                'ic_autocorr_chart': {...} | None,
                'raw': {
                    'ic_df': DataFrame,
                    'df_pnl': DataFrame,
                    'group_stats_df': DataFrame,
                    'ic_decay_df': DataFrame | None,
                }
            }
        """
        if df.empty or self.factor_name not in df.columns:
            logger.error(f"数据为空或缺少因子列 '{self.factor_name}'")
            return {}

        # 自动推断收益率列
        if return_col is None:
            return_col = f"{self.period}day_return"
        if return_col not in df.columns:
            logger.error(f"缺少收益率列 '{return_col}'")
            return {}

        # ---- 预处理 ----
        factor_list = [self.factor_name]
        if self.preprocess_outlier != "none" or self.preprocess_standardize != "none" or self.preprocess_neutralize:
            df = quick_preprocess(
                df,
                factor_list,
                outlier=self.preprocess_outlier,
                standardize=self.preprocess_standardize,
                neutralize=self.preprocess_neutralize,
            )

        # ---- 1. IC 分析 ----
        ic_df = calc_ic_series(df, self.factor_name, return_col, date_col)
        ic_summary = calc_ic_summary(ic_df, self.factor_name)

        # ---- 2. 分组回测 ----
        df_grouped, df_benchmark = grouping_factor(df, self.factor_name, self.group_cnt, date_col)
        df_pnl = calc_group_pnl(
            df_grouped, self.factor_name, self.period, self.predict_direction, self.group_cnt, date_col
        )
        group_stats_df = calc_group_stats(df_pnl, self.period, self.group_cnt, self.commission)

        # 单调性 (补充到 ic_summary)
        if not group_stats_df.empty and "年化收益率" in group_stats_df.columns:
            ann_values = group_stats_df.iloc[: self.group_cnt]["年化收益率"]
            if len(ann_values) >= 2:
                try:
                    ann_values = ann_values.astype(float)
                    monotonicity = abs(ann_values.corr(pd.Series(range(1, len(ann_values) + 1))))
                    ic_summary["monotonicity"] = round(monotonicity, 2)
                except Exception as _exc:
                    logger.exception("Suppressed error in factor_analyzer")
                    pass

        # ---- 3. IC 衰减 ----
        ic_decay_df = None
        if run_ic_decay:
            # 确保有滞后收益率列
            max_lag_col = "returns_lag20"
            if max_lag_col not in df.columns:
                df = calc_pct_lag(df, return_col, max_lag=20)
            ic_decay_df = calc_ic_decay(df, self.factor_name, date_col, max_lag=20)

        # ---- 4. IC 自相关 ----
        acf_result = None
        if run_ic_autocorr and not ic_df.empty:
            acf_result = calc_ic_autocorrelation(ic_df["ic"], nlags=20)

        # ---- 5. 图表序列化 ----
        result = {
            "ic_summary": ic_summary,
            "ic_series": serialize_ic_sequential(ic_df),
            "group_stats": group_stats_df.reset_index().to_dict(orient="records") if not group_stats_df.empty else [],
            "group_return_chart": serialize_group_return(df_pnl, self.group_cnt),
            "ic_sequential_chart": serialize_ic_sequential(ic_df),
            "ic_density_chart": serialize_ic_density(ic_df["ic"]) if not ic_df.empty else {},
            "ic_decay_chart": serialize_ic_decay(ic_decay_df)
            if ic_decay_df is not None and not ic_decay_df.empty
            else None,
            "ic_autocorr_chart": serialize_ic_autocorr(acf_result) if acf_result else None,
            "stats_tables": serialize_stats_tables(group_stats_df, ic_summary, self.factor_name),
            "raw": {
                "ic_df": ic_df.to_dict(orient="records") if not ic_df.empty else [],
                "df_pnl": df_pnl.to_dict(orient="records") if not df_pnl.empty else [],
                "group_stats_df": group_stats_df.reset_index().to_dict(orient="records")
                if not group_stats_df.empty
                else [],
                "ic_decay_df": ic_decay_df.to_dict(orient="records")
                if ic_decay_df is not None and not ic_decay_df.empty
                else [],
            },
        }

        logger.info(
            f"因子分析完成: {self.factor_name}, IC_mean={ic_summary.get('IC_mean')}, Rank_IC={ic_summary.get('Rank_IC')}"
        )
        return result
