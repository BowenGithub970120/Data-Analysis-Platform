"""
层次调和引擎 (Hierarchical Forecast Reconciliation)
====================================================

支持三种调和算法，将 Bottom-Up（9国独立建模加总）与 Top-Down（总量直接建模）
之间的差异进行系统性校准：

  - Proportional: 比例校准（按各国占比分配差异）
  - OLS:         最优调和（基于历史回测残差方差加权）
  - MinT:        最小迹调和（基于完整协方差矩阵加权）

所有算法一次性计算，全部返回给前端，前端切换不重新请求。
"""

import logging
from dataclasses import dataclass, field

import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 数据类
# ---------------------------------------------------------------------------


@dataclass
class ReconciliationResult:
    """单次调和运算的结果"""

    algorithm: str  # "proportional" | "ols" | "mint"
    status: str = "success"  # "success" | "skipped"
    reconciled_forecasts: dict[str, float] = field(default_factory=dict)
    reconciled_total: float = 0.0
    scaling_factor: float | None = None  # 仅 proportional
    ols_weights: dict[str, float] | None = None  # 仅 ols
    mint_cov_matrix: list[list[float]] | None = None  # 仅 mint（前端展示用）
    skip_reason: str | None = None  # status='skipped' 时的原因
    # ── 历史区间调和值（v2 新增） ──
    reconciled_history: dict[str, list[float]] | None = None  # {国家: [调和后拟合值...]} 时间对齐
    reconciled_history_total: list[float] | None = None  # [调和后总量...] 时间对齐
    history_months: list[str] | None = None  # 对应的时间标签 ["2024-01", ...]


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------

_MIN_MINT_ERROR_MONTHS: int = 12


def _validate_inputs(
    country_forecasts: dict[str, float],
    bu_total: float,
) -> tuple[list[str], np.ndarray]:
    """校验公共输入，返回 (国家名列表, 预测值向量)。"""
    if not country_forecasts:
        raise ValueError("country_forecasts 不能为空")
    if bu_total <= 0:
        raise ValueError(f"bu_total 必须大于 0，当前值: {bu_total}")

    countries = list(country_forecasts.keys())
    forecasts = np.array([country_forecasts[c] for c in countries], dtype=np.float64)
    return countries, forecasts


def _compute_error_variances(
    countries: list[str],
    historical_errors: dict[str, list[float]],
) -> np.ndarray:
    """计算各国历史残差的方差向量（shape: (n_countries,)）。

    对于每个国家，取回测残差序列的方差；若某国缺少历史数据则使用全局均值填充。
    """
    n = len(countries)
    variances = np.zeros(n, dtype=np.float64)

    # 收集所有已知方差用于 fallback
    all_known_vars: list[float] = []
    for errs in historical_errors.values():
        if errs and len(errs) >= 2:
            all_known_vars.append(np.var(errs, ddof=1))

    fallback_var = np.mean(all_known_vars) if all_known_vars else 1.0

    for i, country in enumerate(countries):
        errs = historical_errors.get(country, [])
        if errs and len(errs) >= 2:
            variances[i] = np.var(errs, ddof=1)
        else:
            variances[i] = fallback_var
            logger.debug(
                "Country '%s' has insufficient error history, using fallback variance=%.4f",
                country,
                fallback_var,
            )

    return variances


def _build_covariance_matrix(
    countries: list[str],
    historical_errors: dict[str, list[float]],
) -> np.ndarray:
    """根据各国历史残差构建协方差矩阵 S（n×n）。

    要求每个国家至少有 12 个残差点，且所有国家残差序列长度一致。
    若长度不一致则截断至最短长度。
    """
    n = len(countries)
    # 提取并对齐残差序列
    aligned: list[np.ndarray] = []
    min_len = None
    for c in countries:
        errs = historical_errors.get(c, [])
        if len(errs) < _MIN_MINT_ERROR_MONTHS:
            raise ValueError(f"Country '{c}' 仅 {len(errs)} 个月回测残差，MinT 至少需要 {_MIN_MINT_ERROR_MONTHS} 个月")
        aligned.append(np.array(errs, dtype=np.float64))
        min_len = len(errs) if min_len is None else min(min_len, len(errs))

    # 截断到最短长度以保证矩阵可计算
    for i in range(n):
        aligned[i] = aligned[i][:min_len]

    errors_matrix = np.column_stack(aligned)  # (T, n)
    cov = np.cov(errors_matrix, rowvar=False)  # (n, n)

    # ── other_countries 协方差收缩 ──────────────────────────────
    # other_countries 是"智利+玻利维亚+其他小国"的合计，非独立国家，
    # 其与巴西/阿根廷等国的残差协方差没有直接经济意义。
    # 将其协方差项收缩为 0（仅保留对角方差），避免虚假协方差污染 MinT 权重。
    _OTHER_KEY = "other_countries"
    if _OTHER_KEY in countries:
        idx = countries.index(_OTHER_KEY)
        cov_copy = cov.copy()
        # 保留对角方差，将非对角项（该行/列的协方差）置 0
        cov_copy[idx, :] = 0.0
        cov_copy[:, idx] = 0.0
        cov_copy[idx, idx] = cov[idx, idx]  # 恢复对角方差
        return cov_copy
    return cov


def _format_cov_for_display(cov: np.ndarray) -> list[list[float]]:
    """将 NumPy 协方差矩阵转为 Python 原生列表，供 JSON 序列化。"""
    return cov.tolist()


# ---------------------------------------------------------------------------
# 算法一：比例校准 (Proportional)
# ---------------------------------------------------------------------------


def reconcile_proportional(
    country_forecasts: dict[str, float],
    bu_total: float,
    td_total: float | None,
) -> ReconciliationResult:
    """比例校准：各国预测按 TD/BU 比例统一缩放。

    Args:
        country_forecasts: {国家名: 该国Bottom-Up预测值}
        bu_total: Bottom-Up 合成总量（各国加和）
        td_total: Top-Down 直接预测总量（可为 None）

    Returns:
        ReconciliationResult，若 td_total 为 None 则 status='skipped'
    """
    if td_total is None:
        return ReconciliationResult(
            algorithm="proportional",
            status="skipped",
            skip_reason="Top-Down 总量为 None，比例校准不可用",
        )

    if td_total <= 0:
        return ReconciliationResult(
            algorithm="proportional",
            status="skipped",
            skip_reason=f"Top-Down 总量 ({td_total}) 必须大于 0",
        )

    countries, forecasts = _validate_inputs(country_forecasts, bu_total)

    scaling_factor = td_total / bu_total
    reconciled = forecasts * scaling_factor
    reconciled_total = float(np.sum(reconciled))

    reconciled_map = dict(zip(countries, reconciled.tolist(), strict=False))

    return ReconciliationResult(
        algorithm="proportional",
        status="success",
        reconciled_forecasts=reconciled_map,
        reconciled_total=reconciled_total,
        scaling_factor=float(scaling_factor),
    )


# ---------------------------------------------------------------------------
# 算法二：OLS 最优调和
# ---------------------------------------------------------------------------


def reconcile_ols(
    country_forecasts: dict[str, float],
    bu_total: float,
    td_total: float | None,
    historical_errors: dict[str, list[float]],
) -> ReconciliationResult:
    """OLS 最优调和：用历史回测残差方差估计权重，加权分配 TD 与 BU 的差值。

    算法:
        reconciled_i = forecast_i + w_i * (td_total - bu_total)
        w_i = (1/σ_i²) / Σ(1/σ_j²)

    Args:
        country_forecasts: {国家名: 该国Bottom-Up预测值}
        bu_total: Bottom-Up 合成总量
        td_total: Top-Down 直接预测总量
        historical_errors: {国家名: [历史回测残差...]}

    Returns:
        ReconciliationResult
    """
    if td_total is None:
        return ReconciliationResult(
            algorithm="ols",
            status="skipped",
            skip_reason="Top-Down 总量为 None，OLS 调和不可用",
        )

    countries, forecasts = _validate_inputs(country_forecasts, bu_total)

    # 检查历史残差是否充足（至少需要 2 个点才能估计方差）
    total_error_points = sum(len(v) for v in historical_errors.values())
    if total_error_points < len(countries) * 2:
        return ReconciliationResult(
            algorithm="ols",
            status="skipped",
            skip_reason=(
                f"历史残差数据不足（总计 {total_error_points} 个点，"
                f"需要至少 {len(countries) * 2} 个），请使用 proportional 代替"
            ),
        )

    variances = _compute_error_variances(countries, historical_errors)
    # 权重：与方差成反比
    precision = 1.0 / variances  # shape (n,)
    total_precision = np.sum(precision)
    weights = precision / total_precision  # shape (n,)

    diff = td_total - bu_total
    reconciled = forecasts + weights * diff
    reconciled_total = float(np.sum(reconciled))

    reconciled_map = dict(zip(countries, reconciled.tolist(), strict=False))
    weights_map = dict(zip(countries, weights.tolist(), strict=False))

    return ReconciliationResult(
        algorithm="ols",
        status="success",
        reconciled_forecasts=reconciled_map,
        reconciled_total=reconciled_total,
        ols_weights=weights_map,
    )


# ---------------------------------------------------------------------------
# 算法三：MinT 最优调和（最小迹）
# ---------------------------------------------------------------------------


def reconcile_mint(
    country_forecasts: dict[str, float],
    bu_total: float,
    td_total: float | None,
    historical_errors: dict[str, list[float]],
) -> ReconciliationResult:
    """MinT 最优调和：基于完整协方差矩阵做加权调和。

    使用 scipy.linalg.solve 求解线性方程组。

    调和公式:
        reconciled = forecast + S · Cᵀ · (C · S · Cᵀ)⁻¹ · (td_total - bu_total)

    其中:
        S  = n×n 协方差矩阵（由各国历史残差估计）
        C  = 1×n 聚合矩阵（全1行向量，因为 BU 总量 = Σ forecast_i）
        td_total - bu_total 是标量差值

    简化为:
        reconciled = forecast + (S · 1) / (1ᵀ · S · 1) · (td_total - bu_total)

    Args:
        country_forecasts: {国家名: 该国Bottom-Up预测值}
        bu_total: Bottom-Up 合成总量
        td_total: Top-Down 直接预测总量
        historical_errors: {国家名: [历史回测残差...]}，至少12个月

    Returns:
        ReconciliationResult
    """
    if td_total is None:
        return ReconciliationResult(
            algorithm="mint",
            status="skipped",
            skip_reason="Top-Down 总量为 None，MinT 调和不可用",
        )

    countries, forecasts = _validate_inputs(country_forecasts, bu_total)
    n = len(countries)

    # 检查每个国家的历史残差长度
    short_countries = [c for c in countries if len(historical_errors.get(c, [])) < _MIN_MINT_ERROR_MONTHS]
    if short_countries:
        return ReconciliationResult(
            algorithm="mint",
            status="skipped",
            skip_reason=(
                f"以下国家历史残差不足 {_MIN_MINT_ERROR_MONTHS} 个月: "
                f"{', '.join(short_countries)}，请使用 proportional 或 ols 代替"
            ),
        )

    try:
        cov = _build_covariance_matrix(countries, historical_errors)
    except ValueError as exc:
        return ReconciliationResult(
            algorithm="mint",
            status="skipped",
            skip_reason=f"协方差矩阵构建失败: {exc}",
        )

    # C 是聚合矩阵：全1行向量 (1, n)
    ones = np.ones((n, 1), dtype=np.float64)  # (n, 1)

    # 分子: S @ 1  → (n, 1)
    s_ones = cov @ ones  # (n, 1)

    # 分母: 1ᵀ @ S @ 1  → 标量
    denom = float(ones.T @ s_ones)  # 1×n @ n×1 → scalar

    if abs(denom) < 1e-15:
        return ReconciliationResult(
            algorithm="mint",
            status="skipped",
            skip_reason=f"协方差矩阵数值退化（分母 ≈ {denom:.2e}），MinT 不可用",
        )

    # MinT 权重向量: (S @ 1) / (1ᵀ @ S @ 1)  → (n,)
    mint_weights = s_ones.flatten() / denom

    diff = td_total - bu_total
    reconciled = forecasts + mint_weights * diff
    reconciled_total = float(np.sum(reconciled))

    reconciled_map = dict(zip(countries, reconciled.tolist(), strict=False))

    return ReconciliationResult(
        algorithm="mint",
        status="success",
        reconciled_forecasts=reconciled_map,
        reconciled_total=reconciled_total,
        mint_cov_matrix=_format_cov_for_display(cov),
    )


# ---------------------------------------------------------------------------
# 历史区间调和
# ---------------------------------------------------------------------------


def reconcile_history(
    country_history: dict[str, list[float]],
    td_history: list[float] | None,
    months: list[str],
    algorithm: str = "proportional",
    historical_errors: dict[str, list[float]] | None = None,
) -> tuple[dict[str, list[float]], list[float]]:
    """对历史区间每个时间点的拟合值执行调和。

    对每个时间点 t：
      - BU 总量 = Σ各国拟合值[t]
      - TD 总量 = td_history[t]（若存在）
      - 调用对应的调和算法

    Args:
        country_history: {国家key: [各月拟合值...]} 所有国家序列长度必须一致
        td_history: Top-Down 总量拟合值序列（可为 None，此时比例调和不可用）
        months: 时间标签列表 ["2024-01", ...]
        algorithm: "proportional" | "ols" | "mint"
        historical_errors: 各国历史残差（ols/mint 需要）

    Returns:
        (reconciled_history: dict[str, list[float]], reconciled_total: list[float])
    """
    if not country_history:
        return {}, []

    countries = list(country_history.keys())
    n_months = len(next(iter(country_history.values())))

    # 验证所有序列长度一致
    for c, vals in country_history.items():
        if len(vals) != n_months:
            logger.warning("国家 %s 的历史序列长度不一致: %d vs %d", c, len(vals), n_months)
            return {}, []

    if td_history and len(td_history) != n_months:
        logger.warning("TD 历史序列长度 %d ≠ 国家序列长度 %d，跳过 TD 调和", len(td_history), n_months)
        td_history = None

    # 预计算 OLS/MinT 权重（若适用）
    ols_weights: np.ndarray | None = None
    mint_weights: np.ndarray | None = None
    if algorithm in ("ols", "mint") and historical_errors:
        try:
            if algorithm == "ols":
                variances = _compute_error_variances(countries, historical_errors)
                precision = 1.0 / variances
                ols_weights = precision / np.sum(precision)
            elif algorithm == "mint":
                cov = _build_covariance_matrix(countries, historical_errors)
                ones = np.ones((len(countries), 1), dtype=np.float64)
                s_ones = cov @ ones
                denom = float(ones.T @ s_ones)
                if abs(denom) > 1e-15:
                    mint_weights = s_ones.flatten() / denom
        except Exception as exc:
            logger.warning("历史调和权重计算失败（%s），回退到比例调和: %s", algorithm, exc)
            algorithm = "proportional"

    reconciled_history: dict[str, list[float]] = {c: [] for c in countries}
    reconciled_total: list[float] = []

    for t in range(n_months):
        # 当前时间点的各国拟合值
        bu_t = sum(country_history[c][t] for c in countries)

        if bu_t <= 0:
            # BU 总量无效，保留原始值
            for c in countries:
                reconciled_history[c].append(country_history[c][t])
            reconciled_total.append(bu_t)
            continue

        forecasts_t = np.array([country_history[c][t] for c in countries], dtype=np.float64)

        if td_history is None or td_history[t] is None or td_history[t] <= 0:
            # 无 TD 基准，保留原始值
            for i, c in enumerate(countries):
                reconciled_history[c].append(float(forecasts_t[i]))
            reconciled_total.append(float(bu_t))
            continue

        td_t = td_history[t]
        diff = td_t - bu_t

        if algorithm == "proportional":
            scaling = td_t / bu_t
            reconciled_t = forecasts_t * scaling
        elif algorithm == "ols" and ols_weights is not None:
            reconciled_t = forecasts_t + ols_weights * diff
        elif algorithm == "mint" and mint_weights is not None:
            reconciled_t = forecasts_t + mint_weights * diff
        else:
            # 回退：比例调和
            scaling = td_t / bu_t
            reconciled_t = forecasts_t * scaling

        for i, c in enumerate(countries):
            reconciled_history[c].append(float(reconciled_t[i]))
        reconciled_total.append(float(np.sum(reconciled_t)))

    return reconciled_history, reconciled_total


# ---------------------------------------------------------------------------
# 聚合入口
# ---------------------------------------------------------------------------


def run_all_reconciliations(
    country_forecasts: dict[str, float],
    bu_total: float,
    td_total: float | None,
    historical_errors: dict[str, list[float]],
    country_history: dict[str, list[float]] | None = None,
    td_history: list[float] | None = None,
    history_months: list[str] | None = None,
) -> dict[str, ReconciliationResult]:
    """一次性运行三种调和算法，返回 dict。

    Key: "proportional" | "ols" | "mint"

    降级规则：
      - td_total 为 None → proportional 返回 skipped
      - historical_errors 不足 → ols / mint 各自降级为 skipped

    Args:
        country_forecasts: {国家名: 该国Bottom-Up预测值}
        bu_total: Bottom-Up 合成总量
        td_total: Top-Down 直接预测总量（可为 None）
        historical_errors: {国家名: [历史回测残差...]}
        country_history: {国家名: [各月拟合值...]} 用于历史区间调和
        td_history: Top-Down 总量拟合值序列 用于历史区间调和
        history_months: 时间标签 ["2024-01", ...]

    Returns:
        {"proportional": ReconciliationResult, "ols": ..., "mint": ...}
    """
    results: dict[str, ReconciliationResult] = {}

    # 比例校准：始终尝试，仅 TD 为 None 时跳过
    results["proportional"] = reconcile_proportional(
        country_forecasts=country_forecasts,
        bu_total=bu_total,
        td_total=td_total,
    )

    # OLS
    results["ols"] = reconcile_ols(
        country_forecasts=country_forecasts,
        bu_total=bu_total,
        td_total=td_total,
        historical_errors=historical_errors,
    )

    # MinT
    results["mint"] = reconcile_mint(
        country_forecasts=country_forecasts,
        bu_total=bu_total,
        td_total=td_total,
        historical_errors=historical_errors,
    )

    # ── 历史区间调和（v2 新增） ──
    # proportional 算法不需要 td_history（内部有回退处理），ols/mint 需要
    if country_history and history_months:
        for algo_key in ("proportional", "ols", "mint"):
            # ols/mint 需要 td_history 作为调和基准，跳过否则
            if algo_key in ("ols", "mint") and not td_history:
                logger.info("历史调和跳过 [%s]：缺少 TD 历史数据", algo_key)
                continue
            r = results[algo_key]
            if r.status != "success":
                continue
            try:
                rec_hist, rec_hist_total = reconcile_history(
                    country_history=country_history,
                    td_history=td_history,
                    months=history_months,
                    algorithm=algo_key,
                    historical_errors=historical_errors if algo_key in ("ols", "mint") else None,
                )
                r.reconciled_history = rec_hist
                r.reconciled_history_total = rec_hist_total
                r.history_months = history_months
                logger.info(
                    "历史调和完成 [%s]: %d 个国家 × %d 个月",
                    algo_key,
                    len(rec_hist),
                    len(rec_hist_total),
                )
            except Exception as exc:
                logger.warning("历史调和失败 [%s]（不影响主流程）: %s", algo_key, exc)

    # 记录汇总日志
    succeeded = [k for k, v in results.items() if v.status == "success"]
    skipped = [k for k, v in results.items() if v.status == "skipped"]
    logger.info(
        "调和完成: 成功=%s, 跳过=%s",
        succeeded if succeeded else "无",
        skipped if skipped else "无",
    )

    return results
