"""
共享分析引擎 — Insight 与 Sktime 共用的数理能力

设计原则：
- 领域无关：只包含纯数理算法，不含业务逻辑
- 可选复用：双模块各自按场景调用，非强制依赖
- 统一实现：消除同功能不同实现的重复
"""

from .cv_order import (
    cv_select_arima_order,
    cv_select_sarima_order,
    cv_select_sarimax_order,
)
from .diagnostics import (
    bootstrap_residuals,
    bootstrap_residuals_ar1,
    compute_phase_space,
    ljung_box_test,
    regression_diagnostics,
)
from .features import (
    build_feature_design,
    make_next_feature_row,
    predict_with_coeffs,
    safe_linear_fit,
)
from .metrics import (
    calc_exponential_decay_mape,
    calc_mae,
    calc_mape,
    calc_rmse,
    calc_segment_mape,
    calc_smape,
    calc_trend_signal,
    score_series,
)
from .ridge_utils import (
    RIDGE_ALPHAS,
    RIDGE_FALLBACK_ALPHA,
    ridge_fit,
    ridge_predict,
)
from .seasonal import SeasonalDecompositionResult, decompose_series
from .trend import calc_autocorrelation, calc_linear_trend, is_approx_stationary

__all__ = [
    # seasonal
    "decompose_series",
    "SeasonalDecompositionResult",
    # metrics
    "calc_mape",
    "calc_smape",
    "calc_mae",
    "calc_rmse",
    "calc_exponential_decay_mape",
    "calc_segment_mape",
    "calc_trend_signal",
    "score_series",
    # diagnostics
    "ljung_box_test",
    "regression_diagnostics",
    "bootstrap_residuals",
    "bootstrap_residuals_ar1",
    "compute_phase_space",
    # trend
    "calc_linear_trend",
    "calc_autocorrelation",
    "is_approx_stationary",
    # features
    "safe_linear_fit",
    "predict_with_coeffs",
    "build_feature_design",
    "make_next_feature_row",
    # ridge_utils
    "ridge_fit",
    "ridge_predict",
    "RIDGE_ALPHAS",
    "RIDGE_FALLBACK_ALPHA",
    # cv_order
    "cv_select_arima_order",
    "cv_select_sarima_order",
    "cv_select_sarimax_order",
]
