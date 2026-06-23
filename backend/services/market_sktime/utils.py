"""
market_sktime/utils.py - 工具函数服务
===========================================
提供时间序列构建、数据转换等工具函数。
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


class SktimeUtilsService:
    """工具函数服务"""

    def build_series(self, timestamps: list[str], values: list[float], frequency: str) -> pd.Series:
        """构建时间序列"""
        if len(timestamps) != len(values):
            raise ValueError("时间戳与数值长度不一致")
        if len(timestamps) < 3:
            raise ValueError("至少需要 3 个时间点")
        dt_index = pd.to_datetime(timestamps)
        period_index = pd.PeriodIndex(dt_index, freq=frequency)
        series = pd.Series([float(v) for v in values], index=period_index)
        return series.sort_index().astype(float)

    def build_exogenous(self, rows: list[dict[str, Any]] | None, index: Iterable[Any]) -> pd.DataFrame | None:
        """构建外生变量"""
        if not rows:
            return None
        frame = pd.DataFrame(rows)
        if "timestamp" in frame.columns:
            frame = frame.set_index(
                pd.PeriodIndex(pd.to_datetime(frame["timestamp"]), freq=getattr(index, "freqstr", "M"))
            )
            frame = frame.drop(columns=["timestamp"])
        else:
            frame.index = list(index)
        self._validate_exogenous_frame(frame)
        return frame

    def build_future_exogenous(
        self,
        rows: list[dict[str, Any]] | None,
        horizon: int,
        frequency: str,
        prediction_index: Iterable[Any] | None,
        expected_columns: list[str] | None = None,
    ) -> pd.DataFrame | None:
        """构建未来外生变量"""
        if not rows:
            return None
        frame = pd.DataFrame(rows)
        if len(frame) < horizon:
            raise ValueError("未来外生变量数量不足")
        if "timestamp" in frame.columns:
            freq = str(frequency or getattr(prediction_index, "freqstr", "M") or "M")
            frame = frame.set_index(pd.PeriodIndex(pd.to_datetime(frame["timestamp"]), freq=freq))
            frame = frame.drop(columns=["timestamp"])
        frame = frame.head(horizon)
        self._validate_exogenous_frame(frame, expected_columns)
        return frame

    def _validate_exogenous_frame(self, frame: pd.DataFrame, expected_columns: list[str] | None = None) -> None:
        """验证外生变量DataFrame"""
        numeric_columns = [column for column in frame.columns if pd.api.types.is_numeric_dtype(frame[column])]
        if not numeric_columns:
            raise ValueError("外生变量至少需要一个数值型字段")
        if expected_columns:
            missing = [column for column in expected_columns if column not in frame.columns]
            if missing:
                raise ValueError(f"未来外生变量缺少字段: {', '.join(missing)}")

    def fill_missing(self, series: pd.Series, fill_method: str) -> pd.Series:
        """填充缺失值"""
        if fill_method == "ffill":
            return series.ffill().bfill()
        if fill_method == "bfill":
            return series.bfill().ffill()
        if fill_method == "zero":
            return series.fillna(0)
        return series.interpolate().ffill().bfill()

    def run_adf(self, series: pd.Series) -> tuple[float | None, float | None]:
        """执行ADF检验"""
        from statsmodels.tsa.stattools import adfuller

        if len(series) < 4:
            return None, None
        result = adfuller(series.astype(float), autolag="AIC")
        return float(result[0]), float(result[1])

    def build_recommendations(self, stats: dict[str, Any], difference_order: int) -> list[str]:
        """构建预处理建议"""
        recommendations: list[str] = []
        if stats["sample_size"] < 20:
            recommendations.append("训练数据不足（金融时序需至少 20 个周期）。")
        if not stats["is_stationary"]:
            recommendations.append("ADF 检验显示序列非平稳，建议启用差分或优先使用 ARIMA/SARIMA 自动寻优。")
        if difference_order == 0 and stats["sample_size"] >= 24:
            recommendations.append("样本长度满足季节模型要求，可优先尝试 SARIMA、ETS、Theta。")
        mean_value = float(stats["mean"]) if stats["mean"] not in (None, 0) else 0.0
        if mean_value and float(stats["std"]) / mean_value > 0.2:
            recommendations.append("波动率较高，建议关注 Prophet 与 ETS 的趋势平滑效果。")
        if not recommendations:
            recommendations.append("序列表现稳定，可直接训练并生成未来预测。")
        return recommendations

    def series_to_points(self, series: pd.Series) -> list[dict[str, Any]]:
        """序列转点位"""
        return [
            {"timestamp": str(index), "value": None if pd.isna(value) else float(value)}
            for index, value in series.items()
        ]

    def interval_to_points(self, interval: pd.DataFrame, index: Iterable[Any]) -> list[dict[str, Any]]:
        """区间转点位"""
        interval = interval.copy()
        columns = list(interval.columns)
        lower_col = next((col for col in columns if "lower" in str(col)), columns[0])
        upper_col = next((col for col in columns if "upper" in str(col)), columns[-1])
        return [
            {
                "timestamp": str(ts),
                "lower": float(interval.iloc[i][lower_col]),
                "upper": float(interval.iloc[i][upper_col]),
            }
            for i, ts in enumerate(index)
        ]

    def slugify(self, value: Any) -> str:
        """转换为安全文件名"""
        raw = str(value or "").strip().lower()
        cleaned = "".join(char if char.isalnum() else "_" for char in raw)
        while "__" in cleaned:
            cleaned = cleaned.replace("__", "_")
        return cleaned.strip("_") or "export"
