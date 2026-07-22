"""外生变量未来值预测模块。

负责：生成未来月份的春节因子、检查已发布数据、SARIMA外推预测缺失变量、
差分处理、构建未来 lag 变量、NaN/Inf 清洗。
"""

import logging

logger = logging.getLogger(__name__)


import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .cache import compute_exog_cache_key, load_exog_cache, save_exog_cache
from .config import EXOG_META, SPRING_TABLE
from .spring_factors import compute_spring_factors


def predict_exog_future(
    data: pd.DataFrame,
    data_raw: pd.DataFrame,
    train_end_date,
    stationarity: dict,
    train_window_months: int | None = None,
    steps: int = 12,
    cache_dir: str = None,
    exog_meta: dict = None,
) -> pd.DataFrame:
    """预测未来外生变量。

    流程：
    1. 尝试从缓存加载
    2. 生成未来月份春节三因子
    3. 检查已发布的未来数据
    4. 用 SARIMA 外推预测缺失变量
    5. 差分处理并连接历史序列
    6. 构建 lag 变量
    7. NaN/Inf 清洗
    8. 保存缓存

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据（含差分和滞后列）
    data_raw : pd.DataFrame
        原始数据（未经差分）
    train_end_date : pd.Timestamp or None
        训练数据最后日期（预测起点）
    stationarity : dict
        ADF 检验结果
    train_window_months : int or None
        训练窗口月数
    steps : int
        预测步数（月数），默认 12
    cache_dir : str, optional
        缓存目录路径
    exog_meta : dict, optional
        外生变量元数据，默认使用 config.EXOG_META

    Returns
    -------
    pd.DataFrame
        未来外生变量 DataFrame（含差分和 lag 列），索引为预测日期
    """
    if exog_meta is None:
        exog_meta = EXOG_META

    # 使用训练结束日期作为预测起点；若未训练则使用数据最后日期
    if train_end_date is not None:
        last_actual_date = train_end_date
    else:
        last_actual_date = data.index[-1]

    # 尝试从缓存加载
    if cache_dir:
        cache_key = compute_exog_cache_key(data, data_raw, last_actual_date, steps, train_window_months)
        fut_df = load_exog_cache(cache_dir, cache_key, required_steps=steps)
        if fut_df is not None:
            return fut_df

    future_dates = pd.date_range(last_actual_date + pd.DateOffset(months=1), periods=steps, freq="M")
    fut_raw = pd.DataFrame(index=future_dates)

    # ---- 生成未来月份的春节三连续因子 ----
    fut_raw["spring_pre"] = 0.0
    fut_raw["spring_dur"] = 0.0
    fut_raw["spring_post"] = 0.0
    for ts in future_dates:
        spring_str = SPRING_TABLE.get(ts.year)
        if spring_str:
            pre, dur, post = compute_spring_factors(ts, spring_str)
            fut_raw.loc[ts, "spring_pre"] = pre
            fut_raw.loc[ts, "spring_dur"] = dur
            fut_raw.loc[ts, "spring_post"] = post

    # ---- 检查已发布的未来数据（从 data_raw 中提取） ----
    all_exog_cols = [k for k, v in exog_meta.items() if v["category"] not in ("spring", "endog")]
    logger.info("检查已发布的未来数据：")
    for col in all_exog_cols:
        if col in data_raw.columns:
            future_with_data = data_raw[data_raw.index > last_actual_date].index
            for date in future_with_data:
                if date in fut_raw.index:
                    fut_raw.loc[date, col] = data_raw.loc[date, col]
                    logger.info("   变量%s已发布%s的数据：%.2f", col, date.date(), data_raw.loc[date, col])

    # ---- 预测缺失的外生变量 ----
    logger.info("外生变量预测：")
    success_cols: list[str] = []
    fail_cols: list[str] = []
    for col in all_exog_cols:
        if col not in data_raw.columns:
            continue

        if col not in fut_raw.columns:
            missing_dates = fut_raw.index
        else:
            missing_dates = fut_raw[fut_raw[col].isna()].index
        if len(missing_dates) == 0:
            logger.info("   变量%s：全部数据已发布，无需预测", col)
            success_cols.append(col)
            continue

        logger.info("   预测%s（%d个月）...", col, len(missing_dates))

        # 训练集：若设置窗口，仅用最近 N 个月
        series_full = data_raw[col].dropna()
        if train_window_months and len(series_full) > train_window_months:
            series_train = series_full.iloc[-train_window_months:]
        else:
            series_train = series_full

        try:
            model = SARIMAX(
                series_train,
                order=(1, 1, 1),
                seasonal_order=(1, 1, 0, 12),
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False)
        except Exception as e:
            logger.exception("Unexpected error in exog_predictor")

            logger.error("外生变量 %s 的 SARIMAX(1,1,1)(1,0,0,12) 训练失败，尝试 fallback order", col)
            try:
                model = SARIMAX(
                    series_train,
                    order=(0, 1, 1),
                    seasonal_order=(0, 1, 0, 12),
                    enforce_stationarity=True,
                    enforce_invertibility=True,
                ).fit(disp=False)
            except Exception as e:
                logger.exception("Unexpected error in exog_predictor")

                logger.error("外生变量 %s 的 fallback SARIMAX 也失败，该变量将无预测值", col)
                model = None

        if model is not None:
            pred = model.get_forecast(steps=len(missing_dates)).predicted_mean
            fut_raw.loc[missing_dates, col] = pred.values
            success_cols.append(col)
        else:
            logger.error("外生变量 %s 的所有 SARIMAX 模型训练均失败，该变量将无预测值", col)
            fail_cols.append(col)

    # ---- 构建最终外生变量 DataFrame（差分处理） ----
    fut_df = fut_raw[["spring_pre", "spring_dur", "spring_post"]].copy()
    for col in all_exog_cols:
        if col not in fut_raw.columns:
            continue
        if col in stationarity and not stationarity[col]:
            hist_last = data_raw[col].dropna().iloc[-1]
            diff_series = fut_raw[col].diff()
            diff_series.iloc[0] = fut_raw[col].iloc[0] - hist_last
            fut_df[col] = diff_series
        else:
            fut_df[col] = fut_raw[col]

    # ---- 构建未来 lag 变量（通过 EXOG_META 元数据驱动） ----
    for base_col, meta in exog_meta.items():
        if not meta["lags"]:
            continue
        if base_col not in fut_df.columns or base_col not in data.columns:
            continue
        hist = data[base_col].dropna()
        if len(hist) == 0:
            continue
        for lag in meta["lags"]:
            lag_col = f"{base_col}_l{lag}"
            fut_df[lag_col] = fut_df[base_col].shift(lag)
            gap_size = min(lag, len(fut_df))
            vals = fut_df[lag_col].values
            for i in range(gap_size):
                if np.isnan(vals[i]):
                    vals[i] = hist.iloc[-(gap_size - i)]
            fut_df[lag_col] = vals

    logger.info(
        "外生变量预测完成：成功 %d/%d，失败 %d", len(success_cols), len(success_cols) + len(fail_cols), len(fail_cols)
    )
    if fail_cols:
        logger.error("以下外生变量预测失败: %s", fail_cols)

    # ── NaN/Inf 清洗 ──
    for col in fut_df.columns:
        if fut_df[col].isna().any() or np.isinf(fut_df[col].values).any():
            if col in data.columns:
                hist_val = data[col].dropna().iloc[-1] if len(data[col].dropna()) > 0 else None
            else:
                hist_val = None
            fut_df[col] = fut_df[col].replace([np.inf, -np.inf], np.nan)
            if hist_val is not None:
                fut_df[col] = fut_df[col].fillna(method="ffill").fillna(hist_val)
            col_mean = fut_df[col].mean()
            if pd.notna(col_mean):
                fut_df[col] = fut_df[col].fillna(col_mean)
            fut_df[col] = fut_df[col].fillna(0.0)
            logger.warning("   外生变量 %s 含 NaN/Inf，已自动填充", col)

    # 保存缓存
    if cache_dir:
        cache_key = compute_exog_cache_key(data, data_raw, last_actual_date, steps, train_window_months)
        save_exog_cache(cache_dir, cache_key, fut_df)

    return fut_df
