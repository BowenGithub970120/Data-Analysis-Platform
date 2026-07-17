"""
模型系数提取工具 - 统一所有 insight 模型的 diagnostics["coefficients"] 填充逻辑

每种模型在 backtest 末尾调用对应的 extract_* 函数，
结果统一为 list[{"name", "value", "std_err", "category"}]。
前端 useDiagnosticCharts.ts 读取时按 category 配色。
"""

from __future__ import annotations

from typing import Any

import numpy as np

Coefficient = dict[str, Any]


def _coef(
    name: str,
    value: float,
    std_err: float = 0.0,
    category: str = "feature",
) -> Coefficient:
    return {
        "name": name,
        "value": float(value) if value is not None and not (isinstance(value, float) and np.isnan(value)) else 0.0,
        "std_err": float(std_err)
        if std_err is not None and not (isinstance(std_err, float) and np.isnan(std_err))
        else 0.0,
        "category": category,
    }


def info_coefficients(name: str, value: float = 0.0) -> list[Coefficient]:
    """无真正回归系数的模型（anomaly_detection 等）占位条目"""
    return [_coef(name, value, 0.0, "info")]


# ── ARIMA / SARIMA / ARIMAX / SARIMAX（statsmodels）───────────────────────
def extract_arima_coefficients(
    fitted: Any,
    exog_columns: list[str] | None = None,
) -> list[Coefficient]:
    """
    从 statsmodels SARIMAXResults / ARIMAResults 提取：
    - const / intercept → category=intercept
    - ar.L*  → AR 系数
    - ma.L*  → MA 系数
    - ar.S.L* / ar.SeasonalAr.L*  → 季节 AR
    - ma.S.L* / ma.SeasonalMa.L*  → 季节 MA
    - exog 列名 → 外生变量系数
    - sigma2 等噪声参数自动跳过
    标准误来自 fitted.bse（statsmodels 内置闭式估计）
    """
    coefs: list[Coefficient] = []
    params = fitted.params
    bse = getattr(fitted, "bse", None)
    param_names = getattr(fitted, "param_names", None)

    def _se(raw_name: str) -> float:
        if bse is None:
            return 0.0
        try:
            if hasattr(bse, "get"):  # pandas Series / dict
                v = bse.get(raw_name)
            elif isinstance(bse, np.ndarray) and param_names is not None:
                # numpy ndarray 配对 param_names
                idx = list(param_names).index(raw_name)
                v = bse[idx]
            else:  # 纯 ndarray，raw_name 必须是整数索引
                v = bse[int(raw_name)]
            v = float(v)
            return v if not np.isnan(v) else 0.0
        except (KeyError, IndexError, TypeError, ValueError):
            return 0.0

    # 兼容 pandas Series / numpy ndarray / dict 三种返回
    if hasattr(params, "items") and not isinstance(params, np.ndarray) or isinstance(params, dict):
        items_iter = list(params.items())
    else:
        # numpy ndarray: 配对 param_names
        names = param_names or list(range(len(params)))
        items_iter = list(zip(names, params, strict=True))

    for raw_name, val in items_iter:
        se = _se(raw_name)
        try:
            val = float(val)
        except (TypeError, ValueError):
            continue
        if np.isnan(val):
            continue
        raw_name = str(raw_name)
        if raw_name in ("const", "intercept"):
            coefs.append(_coef("截距", val, se, "intercept"))
        elif (
            raw_name.startswith("ar.S.L") or raw_name.startswith("ar.SeasonalAr.L") or raw_name.startswith("ar.cycle.L")
        ):
            lag = raw_name.split(".L")[-1]
            coefs.append(_coef(f"季节AR L{lag}", val, se, "sar"))
        elif (
            raw_name.startswith("ma.S.L") or raw_name.startswith("ma.SeasonalMa.L") or raw_name.startswith("ma.cycle.L")
        ):
            lag = raw_name.split(".L")[-1]
            coefs.append(_coef(f"季节MA L{lag}", val, se, "sma"))
        elif raw_name.startswith("ar.L"):
            lag = raw_name.split(".L")[-1]
            coefs.append(_coef(f"AR L{lag}", val, se, "ar"))
        elif raw_name.startswith("ma.L"):
            lag = raw_name.split(".L")[-1]
            coefs.append(_coef(f"MA L{lag}", val, se, "ma"))
        elif exog_columns and raw_name in exog_columns:
            coefs.append(_coef(f"外生-{raw_name}", val, se, "exog"))
        # 跳过 sigma2 等噪声参数
    return coefs


# ── Ridge 闭式标准误（univariate，1 个特征）─────────────────────────────
def extract_ridge_univariate_coefficients(
    intercept: float,
    slope: float,
    X: np.ndarray | None = None,
    y: np.ndarray | None = None,
    ridge_alpha: float = 0.0,
    intercept_name: str = "截距 (α)",
    slope_name: str = "滞后项系数 (β)",
) -> list[Coefficient]:
    """
    单变量 Ridge: [intercept, slope] + 闭式标准误
    闭式: σ² = SSR / (n - df), df = trace(H)
          H = X_aug @ (X_aug'X_aug + λI)^-1 @ X_aug'   （intercept 列 λ=0）
          Var(β̂) = σ² · (X'X + λI)^-1 X'X (X'X + λI)^-1
    """
    intercept_se, slope_se = 0.0, 0.0
    if X is not None and y is not None and len(X) >= 3:
        try:
            x = np.asarray(X, dtype=float).reshape(-1, 1)
            y_arr = np.asarray(y, dtype=float)
            n = len(y_arr)
            x_aug = np.column_stack([np.ones(n), x])
            XtX = x_aug.T @ x_aug
            reg = np.zeros((2, 2))
            reg[1, 1] = float(ridge_alpha)
            XtX_reg = XtX + reg
            inv = np.linalg.inv(XtX_reg)
            H = x_aug @ inv @ x_aug.T
            y_hat = H @ y_arr
            resid = y_arr - y_hat
            df = float(np.trace(H))
            dof = max(n - df, 1.0)
            sigma2 = float(resid @ resid / dof)
            XtX_inv = inv @ XtX @ inv
            var_beta = np.diag(sigma2 * XtX_inv)
            intercept_se = float(np.sqrt(max(var_beta[0], 0.0)))
            slope_se = float(np.sqrt(max(var_beta[1], 0.0)))
        except (np.linalg.LinAlgError, ValueError):
            pass
    return [
        _coef(intercept_name, intercept, intercept_se, "intercept"),
        _coef(slope_name, slope, slope_se, "feature"),
    ]


# ── Ridge 闭式标准误（multivariate，k 个特征）────────────────────────────
def extract_ridge_multivariate_coefficients(
    coeffs: np.ndarray,
    X: np.ndarray,
    y: np.ndarray,
    feature_names: list[str],
    ridge_alpha: float = 0.0,
    include_intercept: bool = True,
) -> list[Coefficient]:
    """
    多元 Ridge 回归：系数向量 [intercept, b1, b2, ...] + 闭式标准误
    X 是 (n, k) 设计矩阵（不含 intercept 列），y 是 (n,) 目标向量
    """
    coefs_arr = np.asarray(coeffs, dtype=float)
    X_arr = np.asarray(X, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    n = len(y_arr)
    names = (["截距 (α)"] if include_intercept else []) + list(feature_names)
    n_x = X_arr.shape[1] + (1 if include_intercept else 0)

    if include_intercept:
        X_aug = np.column_stack([np.ones(n), X_arr])
    else:
        X_aug = X_arr

    se_values = [0.0] * n_x
    if n >= n_x + 1 and n_x > 0:
        try:
            XtX = X_aug.T @ X_aug
            reg = np.zeros((n_x, n_x))
            if include_intercept:
                reg[1:, 1:] = float(ridge_alpha) * np.eye(n_x - 1)
            else:
                reg = float(ridge_alpha) * np.eye(n_x)
            XtX_reg = XtX + reg
            inv = np.linalg.inv(XtX_reg)
            H = X_aug @ inv @ X_aug.T
            y_hat = H @ y_arr
            resid = y_arr - y_hat
            df = float(np.trace(H))
            dof = max(n - df, 1.0)
            sigma2 = float(resid @ resid / dof)
            XtX_inv = inv @ XtX @ inv
            var_beta = np.diag(sigma2 * XtX_inv)
            se_values = [float(np.sqrt(max(v, 0.0))) for v in var_beta]
        except (np.linalg.LinAlgError, ValueError):
            pass

    out: list[Coefficient] = []
    for i, (name, c) in enumerate(zip(names, coefs_arr, strict=True)):
        cat = "intercept" if (include_intercept and i == 0) else "feature"
        se = se_values[i] if i < len(se_values) else 0.0
        out.append(_coef(name, c, se, cat))
    return out


# ── OLS / LSTSQ（无常数项 + 闭式标准误）─────────────────────────────────
def extract_lstsq_coefficients(
    coeffs: np.ndarray,
    feature_names: list[str],
    X: np.ndarray | None = None,
    y: np.ndarray | None = None,
    include_intercept: bool = True,
) -> list[Coefficient]:
    """
    从 np.linalg.lstsq 系数向量提取：coeffs[0] = 截距, coeffs[1:] = 特征
    若提供 X, y 同样计算 OLS 闭式标准误（与 Ridge 共用同套公式，ridge_alpha=0）
    """
    coefs_arr = np.asarray(coeffs, dtype=float)
    if X is not None and y is not None:
        return extract_ridge_multivariate_coefficients(
            coeffs=coefs_arr,
            X=X,
            y=y,
            feature_names=feature_names,
            ridge_alpha=0.0,
            include_intercept=include_intercept,
        )
    out: list[Coefficient] = []
    if include_intercept:
        out.append(_coef("截距", coefs_arr[0], 0.0, "intercept"))
        feat_coefs = coefs_arr[1:]
    else:
        feat_coefs = coefs_arr
    for name, c in zip(feature_names, feat_coefs, strict=True):
        out.append(_coef(name, float(c), 0.0, "feature"))
    return out


# ── XGBoost 特征重要性 ─────────────────────────────────────────────────
def extract_xgboost_importances(
    model: Any,
    feature_names: list[str],
) -> list[Coefficient]:
    """XGBoost gain-based 特征重要性（已归一化到 [0,1]，sum=1）"""
    try:
        importances = np.asarray(model.feature_importances_, dtype=float)
    except AttributeError:
        return []
    if len(importances) != len(feature_names):
        return []
    return [_coef(name, float(imp), 0.0, "importance") for name, imp in zip(feature_names, importances, strict=True)]


# ── 集成权重 ─────────────────────────────────────────────────────────────
def extract_ensemble_weights(weights: dict[str, float]) -> list[Coefficient]:
    """hybrid_ensemble 等使用"""
    return [_coef(f"集成权重-{name}", float(w), 0.0, "weight") for name, w in weights.items()]


# ── 链式组合：base_model coefficients + 修正项 ─────────────────────────
def append_residual_correction(
    base_coefficients: list[Coefficient],
    residual_intercept: float,
    residual_slope: float,
    residual_X: np.ndarray | None = None,
    residual_y: np.ndarray | None = None,
    residual_ridge_alpha: float = 0.0,
) -> list[Coefficient]:
    """residual_corrected 模型在 base 系数后追加残差修正项"""
    correction = extract_ridge_univariate_coefficients(
        intercept=residual_intercept,
        slope=residual_slope,
        X=residual_X,
        y=residual_y,
        ridge_alpha=residual_ridge_alpha,
        intercept_name="残差修正截距 (α)",
        slope_name="残差修正系数 (β)",
    )
    # 重命名为残差修正专用标签
    correction[0]["category"] = "residual"
    correction[1]["category"] = "residual"
    return base_coefficients + correction
