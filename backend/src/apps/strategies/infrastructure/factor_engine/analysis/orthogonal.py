"""
因子正交化分析模块
===================
实现因子正交化（残差化）分析，评估因子增量信息和冗余性。

核心类：
  OrthogonalAnalyzer — 因子正交化分析器

方法：
  run()               — 完整正交化分析
  _regress_residual() — OLS 残差正交化
  _incremental_info() — 增量信息计算
  _redundancy_test()  — VIF 冗余性检验
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

logger = logging.getLogger(__name__)


class OrthogonalAnalyzer:
    """因子正交化分析器。

    对目标因子相对于控制因子进行正交化（残差化）处理，
    评估目标因子的增量信息贡献和冗余性。

    Args:
        target_factor: 目标因子名称
        control_factors: 控制因子名称列表
        quantiles: 分组数（默认 5）
    """

    def __init__(
        self,
        target_factor: str,
        control_factors: list[str],
        quantiles: int = 5,
    ) -> None:
        self.target_factor = target_factor
        self.control_factors = control_factors
        self.quantiles = quantiles

    def run(self, df: pd.DataFrame) -> dict[str, Any]:
        """执行完整正交化分析。

        Args:
            df: 包含因子值和前向收益的 DataFrame，
                必须包含 target_factor、control_factors 各列以及 'forward_return' 列。

        Returns:
            dict 包含 residual_stats、residual_chart_data、incremental_info、redundancy_test。
        """
        if df.empty or len(df) < 30:
            logger.warning("[OrthogonalAnalyzer] 数据不足 %d 行，无法进行正交化分析", len(df))
            return self._empty_result()

        target_col = self.target_factor
        control_cols = [c for c in self.control_factors if c in df.columns]

        if target_col not in df.columns:
            logger.error("[OrthogonalAnalyzer] 目标因子列 %s 不存在于数据中", target_col)
            return self._empty_result()

        if not control_cols:
            logger.error("[OrthogonalAnalyzer] 没有有效的控制因子列")
            return self._empty_result()

        # 去除缺失值
        required_cols = [target_col] + control_cols
        if "forward_return" in df.columns:
            required_cols.append("forward_return")
        clean_df = df[required_cols].dropna()

        if len(clean_df) < 30:
            logger.warning("[OrthogonalAnalyzer] 清洗后数据不足 30 行")
            return self._empty_result()

        # 1. OLS 残差正交化
        residual_series = self._regress_residual(clean_df, target_col, control_cols)

        # 2. 残差因子 IC 统计
        residual_stats = self._calc_residual_ic_stats(clean_df, residual_series)

        # 3. 残差因子时序图数据
        residual_chart_data = self._build_residual_chart_data(clean_df, residual_series)

        # 4. 增量信息
        incremental_info = self._incremental_info(clean_df, target_col, control_cols, residual_series)

        # 5. 冗余性检验
        redundancy_test = self._redundancy_test(clean_df, target_col, control_cols)

        return {
            "residual_stats": residual_stats,
            "residual_chart": residual_chart_data,
            "incremental_info": incremental_info,
            "redundancy_test": redundancy_test,
        }

    def _regress_residual(
        self,
        df: pd.DataFrame,
        target_col: str,
        control_cols: list[str],
    ) -> pd.Series:
        """OLS 残差正交化：target ~ controls，返回残差序列。

        Args:
            df: 清洗后的 DataFrame
            target_col: 目标因子列名
            control_cols: 控制因子列名列表

        Returns:
            pd.Series: OLS 残差序列
        """
        y = df[target_col].values.astype(float)
        X = df[control_cols].values.astype(float)

        # 添加截距项
        ones = np.ones((X.shape[0], 1))
        X_with_intercept = np.hstack([ones, X])

        # OLS: beta = (X'X)^(-1) X'y
        try:
            beta = np.linalg.lstsq(X_with_intercept, y, rcond=None)[0]
            y_hat = X_with_intercept @ beta
            residual = y - y_hat
        except np.linalg.LinAlgError:
            logger.warning("[OrthogonalAnalyzer] OLS 求解失败，使用零残差")
            residual = np.zeros_like(y)

        return pd.Series(residual, index=df.index, name=f"{target_col}_residual")

    def _calc_residual_ic_stats(
        self,
        df: pd.DataFrame,
        residual_series: pd.Series,
    ) -> dict[str, Any]:
        """计算残差因子的 IC 统计摘要。"""
        if "forward_return" not in df.columns:
            return {
                "ic_mean": 0.0,
                "icir": 0.0,
                "ic_win_rate": 0.0,
                "data_points": len(residual_series),
            }

        forward_return = df["forward_return"].values.astype(float)
        residual = residual_series.values.astype(float)

        # 滚动 IC
        window = min(20, len(residual) - 1)
        if window < 5:
            return {
                "ic_mean": 0.0,
                "icir": 0.0,
                "ic_win_rate": 0.0,
                "data_points": len(residual),
            }

        ic_values = []
        for i in range(window, len(residual)):
            r_slice = residual[i - window : i]
            f_slice = forward_return[i - window : i]
            if len(r_slice) < 5 or len(f_slice) < 5:
                continue
            corr, _ = sp_stats.spearmanr(r_slice, f_slice)
            if not np.isnan(corr):
                ic_values.append(float(corr))

        if not ic_values:
            return {
                "ic_mean": 0.0,
                "icir": 0.0,
                "ic_win_rate": 0.0,
                "data_points": len(residual),
            }

        ic_series = pd.Series(ic_values)
        ic_mean = float(ic_series.mean())
        ic_std = float(ic_series.std())
        icir = ic_mean / ic_std if ic_std > 0 else 0.0
        ic_win_rate = float((ic_series > 0).mean())

        return {
            "ic_mean": round(ic_mean, 6),
            "icir": round(icir, 4),
            "ic_win_rate": round(ic_win_rate * 100, 2),
            "data_points": len(residual),
        }

    def _build_residual_chart_data(
        self,
        df: pd.DataFrame,
        residual_series: pd.Series,
    ) -> dict[str, Any]:
        """构建残差因子 ECharts 图表数据。"""
        # 残差时序
        dates: list[str] = []
        if "date" in df.columns:
            dates = df["date"].astype(str).tolist()
        else:
            dates = [str(i) for i in range(len(residual_series))]

        values = [round(float(v), 6) for v in residual_series.values]

        return {
            "type": "line",
            "dates": dates,
            "values": values,
            "title": f"正交化残差: {self.target_factor}",
        }

    def _incremental_info(
        self,
        df: pd.DataFrame,
        target_col: str,
        control_cols: list[str],
        residual_series: pd.Series,
    ) -> dict[str, Any]:
        """计算目标因子的增量信息贡献。

        比较原始因子 IC 和残差因子 IC 的差异：
          - incremental_ic = residual_ic - 0（残差 IC 即为增量贡献）
          - explained_ratio = 1 - var(residual) / var(target)
        """
        target_var = float(df[target_col].var())
        residual_var = float(residual_series.var())
        explained_ratio = 1.0 - (residual_var / target_var) if target_var > 0 else 0.0

        # 残差 IC 即增量 IC
        residual_stats = self._calc_residual_ic_stats(df, residual_series)

        return {
            "incremental_ic": residual_stats["ic_mean"],
            "incremental_icir": residual_stats["icir"],
            "explained_ratio": round(max(0.0, explained_ratio), 4),
        }

    def _redundancy_test(
        self,
        df: pd.DataFrame,
        target_col: str,
        control_cols: list[str],
    ) -> dict[str, Any]:
        """VIF 冗余性检验。

        计算目标因子对控制因子的方差膨胀因子（VIF）：
          VIF = 1 / (1 - R²)
          R² 来自 target ~ controls 的回归决定系数。
        """
        y = df[target_col].values.astype(float)
        X = df[control_cols].values.astype(float)

        ones = np.ones((X.shape[0], 1))
        X_with_intercept = np.hstack([ones, X])

        try:
            beta = np.linalg.lstsq(X_with_intercept, y, rcond=None)[0]
            y_hat = X_with_intercept @ beta
            ss_res = float(np.sum((y - y_hat) ** 2))
            ss_tot = float(np.sum((y - np.mean(y)) ** 2))
            r_squared = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
        except np.linalg.LinAlgError:
            r_squared = 0.0

        # 限制 R² 到 [0, 0.9999] 防止 VIF 无穷大
        r_squared = max(0.0, min(r_squared, 0.9999))
        vif = 1.0 / (1.0 - r_squared)
        tolerance = 1.0 - r_squared
        is_redundant = vif > 10.0

        return {
            "vif": round(float(vif), 4),
            "tolerance": round(float(tolerance), 4),
            "is_redundant": bool(is_redundant),
        }

    def _empty_result(self) -> dict[str, Any]:
        """返回空结果占位。"""
        return {
            "residual_stats": {
                "ic_mean": 0.0,
                "icir": 0.0,
                "ic_win_rate": 0.0,
                "data_points": 0,
            },
            "residual_chart": {
                "type": "line",
                "dates": [],
                "values": [],
                "title": f"正交化残差: {self.target_factor}",
            },
            "incremental_info": {
                "incremental_ic": 0.0,
                "incremental_icir": 0.0,
                "explained_ratio": 0.0,
            },
            "redundancy_test": {
                "vif": 0.0,
                "tolerance": 1.0,
                "is_redundant": False,
            },
        }
