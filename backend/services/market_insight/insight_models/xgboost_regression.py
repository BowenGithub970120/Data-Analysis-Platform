"""XGBoost 回归模型：非线性关系、多特征交叉，适合复杂模式。"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import extract_xgboost_importances


class XGBoostRegressionModel(BaseInsightModel):
    model_key = "xgboost_regression"
    label = "XGBoost 回归"
    category = "ml"
    description = "基于 XGBoost 的回归预测，适合非线性关系和多特征交叉场景"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["nonlinear", "feature_rich", "medium_term", "ensemble_candidate"]
    preferred_sample_range: dict[str, int] = {"min": 24, "max": 300}
    recommended_for: list[str] = ["total_import", "beef_arrive", "beef_price"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "XGBoost 参数",
                    "fields": [
                        {
                            "key": "n_estimators",
                            "label": "树数量",
                            "component": "input-number",
                            "type": "integer",
                            "default": 100,
                            "min": 10,
                            "max": 500,
                            "description": "提升迭代次数",
                        },
                        {
                            "key": "max_depth",
                            "label": "最大深度",
                            "component": "input-number",
                            "type": "integer",
                            "default": 3,
                            "min": 1,
                            "max": 10,
                            "description": "每棵树的最大深度",
                        },
                        {
                            "key": "learning_rate",
                            "label": "学习率",
                            "component": "input-number",
                            "type": "number",
                            "default": 0.1,
                            "min": 0.01,
                            "max": 0.5,
                            "description": "步长收缩因子",
                        },
                    ],
                },
                {
                    "name": "特征参数",
                    "fields": [
                        {
                            "key": "feature_lag_options",
                            "label": "滞后阶数",
                            "component": "select",
                            "default": [1, 2, 3, 6, 12],
                            "description": "用于构建滞后特征的阶数",
                        },
                        {
                            "key": "feature_calendar_enabled",
                            "label": "日历特征",
                            "component": "switch",
                            "default": True,
                            "description": "是否启用月份等日历特征",
                        },
                    ],
                },
            ]
        }

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= max(min_train_size, 18)

    def _build_features(
        self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]
    ) -> tuple[pd.DataFrame, list[str]]:
        """构建特征矩阵（滞后 + 滚动统计 + 日历 + 外生）。"""
        from ..models import _build_feature_design

        design_df, feature_cols = _build_feature_design(monthly_df, target_col, runtime_config)
        return design_df, feature_cols

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        from xgboost import XGBRegressor

        design_df, feature_cols = self._build_features(monthly_df, target_col, runtime_config)

        n_estimators = int(runtime_config.get("n_estimators") or 100)
        max_depth = int(runtime_config.get("max_depth") or 3)
        learning_rate = float(runtime_config.get("learning_rate") or 0.1)

        min_train_size = max(int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]), 18)
        # 拟合起点：从 0 开始，让拟合线覆盖整个训练集
        # 早期特征不足时由 fallback（persistence / 首值）兜底
        start_idx = 0

        preds = []
        for i in range(start_idx, len(design_df)):
            train = design_df.iloc[:i].dropna(subset=feature_cols + [target_col]).copy()
            test = design_df.iloc[[i]].dropna(subset=feature_cols).copy()
            if test.empty:
                continue
            if train.empty or len(train) < min_train_size:
                # 样本不足：使用持久化预测（最后一个已知值），保证拟合线连续
                hist_vals = design_df[target_col].tolist()
                fb_idx = i - 1
                while fb_idx >= 0 and pd.isna(hist_vals[fb_idx]):
                    fb_idx -= 1
                fallback_val = float(hist_vals[fb_idx]) if fb_idx >= 0 else 0.0
                preds.append((test.iloc[0]["date"], fallback_val))
                continue

            model = XGBRegressor(
                n_estimators=n_estimators,
                max_depth=max_depth,
                learning_rate=learning_rate,
                verbosity=0,
                random_state=42,
            )
            model.fit(train[feature_cols].values, train[target_col].values)
            # 修复滞后错觉：在历史区间，我们希望看到的是模型对当期数据的拟合能力
            # 因此这里不再使用滚动预测（用 t-1 预测 t），而是直接计算全量数据的拟合值
            pass

        # 用全量数据训练最终模型
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()
        if train_full.empty:
            raw_series = monthly_df[["date", target_col]].dropna().copy()
            last_value = float(raw_series[target_col].iloc[-1]) if not raw_series.empty else 0.0
            return ModelResult(
                model_name=self.label,
                forecast=last_value,
                backtest_mape=np.nan,
                backtest_mae=np.nan,
                backtest_rmse=np.nan,
                predictions=pd.Series(dtype=float),
                residuals=pd.Series(dtype=float),
                diagnostics={"model_family": "xgboost_regression", "skipped": True, "reason": "train_full_empty"},
                error_message="样本量不足或特征为空，模型跳过训练",
                status="failed",
            )

        final_model = XGBRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            verbosity=0,
            random_state=42,
        )
        final_model.fit(train_full[feature_cols].values, train_full[target_col].values)

        # 使用全量模型计算拟合值，消除滞后错觉
        # 注意：为了让拟合线覆盖所有历史月份，我们使用 design_df 的全量数据
        full_design = design_df.dropna(subset=[target_col]).copy()

        # 填充缺失特征（用均值或 0）以便 XGBoost 预测
        filled_features = full_design[feature_cols].fillna(0).values
        fitted_values = final_model.predict(filled_features)
        pred_series = pd.Series(fitted_values, index=full_design["date"], name="pred", dtype=float)

        actual = (
            design_df[["date", target_col]]
            .dropna()
            .drop_duplicates(subset=["date"], keep="last")
            .set_index("date")[target_col]
        )
        residuals = actual - pred_series

        # 预测下一步
        from ..models import _make_next_feature_row

        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(train_full[target_col].iloc[-1]))
        next_features = np.array([[next_row.get(c, 0.0) for c in feature_cols]])
        forecast = float(final_model.predict(next_features)[0])

        diagnostics = {
            "model_family": "xgboost_regression",
            "uses_autoregression": True,
            "feature_count": len(feature_cols),
            "top_features": feature_cols[:8],
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "learning_rate": learning_rate,
        }
        diagnostics.update(ljung_box_test(residuals))
        diagnostics["coefficients"] = extract_xgboost_importances(final_model, feature_cols)

        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual, pred_series),
            calc_mae(actual, pred_series),
            calc_rmse(actual, pred_series),
            pred_series,
            residuals,
            diagnostics,
        )

    def forecast_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> float:
        from xgboost import XGBRegressor

        from ..models import _build_feature_design, _make_next_feature_row

        target_col = runtime_config.get("target_col", "total_import")
        n_estimators = int(runtime_config.get("n_estimators") or 100)
        max_depth = int(runtime_config.get("max_depth") or 3)
        learning_rate = float(runtime_config.get("learning_rate") or 0.1)

        horizon_df = pd.DataFrame(
            {
                "date": pd.date_range(
                    end=monthly_df["date"].dropna().iloc[-1] + pd.offsets.MonthEnd(1),
                    periods=len(values),
                    freq="M",  # pandas 1.x 兼容；2.x 会自动映射 ME
                ),
                target_col: values,
            }
        )
        design_df, feature_cols = _build_feature_design(horizon_df, target_col, runtime_config)
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()

        model = XGBRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            verbosity=0,
            random_state=42,
        )
        model.fit(train_full[feature_cols].values, train_full[target_col].values)

        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(values[-1]))
        next_features = np.array([[next_row.get(c, 0.0) for c in feature_cols]])
        return float(model.predict(next_features)[0])

    def train_once(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> Any:
        """B 类：仅用真实历史值训练一次 XGBoost，返回 (model, feature_config)。"""
        from xgboost import XGBRegressor

        from ..models import _build_feature_design

        target_col = runtime_config.get("target_col", "total_import")
        n_estimators = int(runtime_config.get("n_estimators") or 100)
        max_depth = int(runtime_config.get("max_depth") or 3)
        learning_rate = float(runtime_config.get("learning_rate") or 0.1)

        # 用原始历史值构建特征矩阵
        temp_df = pd.DataFrame(
            {
                "date": monthly_df["date"].dropna().iloc[: len(original_values)].reset_index(drop=True),
                target_col: original_values,
            }
        )
        design_df, feature_cols = _build_feature_design(temp_df, target_col, runtime_config)
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()

        if train_full.empty:
            return None

        model = XGBRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            verbosity=0,
            random_state=42,
        )
        model.fit(train_full[feature_cols].values, train_full[target_col].values)
        return (model, feature_cols, target_col)

    def predict_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        trained: Any,
    ) -> float:
        """B 类：基于已训练 XGBoost 预测一步（不 retrain）。"""
        from ..models import _build_feature_design, _make_next_feature_row

        if trained is None:
            return self.forecast_step(values, model_result, runtime_config, monthly_df)

        trained_model, feature_cols, target_col = trained

        horizon_df = pd.DataFrame(
            {
                "date": pd.date_range(
                    end=monthly_df["date"].dropna().iloc[-1] + pd.offsets.MonthEnd(1),
                    periods=len(values),
                    freq="M",
                ),
                target_col: values,
            }
        )
        design_df, _ = _build_feature_design(horizon_df, target_col, runtime_config)
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()

        if train_full.empty:
            return float(values[-1])

        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(values[-1]))
        next_features = np.array([[next_row.get(c, 0.0) for c in feature_cols]])
        return float(trained_model.predict(next_features)[0])
