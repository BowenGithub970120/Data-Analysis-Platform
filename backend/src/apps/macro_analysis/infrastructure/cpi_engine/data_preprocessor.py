"""数据加载与预处理模块。

负责：春节因子生成、ADF平稳性检验、差分处理、滞后变量构建。
所有函数接收参数并返回结果，不依赖类实例。
"""

import pandas as pd
from statsmodels.tsa.stattools import adfuller

from .config import EXOG_META
from .spring_factors import generate_spring_factors


def load_data(df: pd.DataFrame, weight_df: pd.DataFrame = None, adf_alpha: float = 0.05) -> tuple:
    """加载原始数据，完成预处理全流程。

    流程：排序 → 生成春节因子 → ADF检验 → 差分处理 → 构建滞后变量 → 食品权重对齐。

    Parameters
    ----------
    df : pd.DataFrame
        原始数据 DataFrame，须包含 food_ring、non_food_ring、cpi_ring 及外生变量列。
        索引应为 pd.DatetimeIndex。
    weight_df : pd.DataFrame, optional
        食品权重 DataFrame，须包含 food_weight 列，索引为日期。

    Returns
    -------
    tuple
        (data, data_raw, food_weight, stationarity, sub_weights)
        - data: 预处理后的 DataFrame（含差分和滞后列）
        - data_raw: 原始数据的副本（含春节因子）
        - food_weight: 食品权重 Series
        - stationarity: dict，各列的ADF平稳性结果
        - sub_weights: dict，{endog_col: weight_series} 子项权重
    """
    data = df.sort_index().copy()
    data_raw = data.copy()
    print(f"数据加载完成 | 区间: {data.index.min().date()} ~ {data.index.max().date()}")
    print(f"   观测值数量: {len(data)} 个月")

    # ---- 生成春节三连续因子 ----
    spring_df = generate_spring_factors(data.index)
    data["spring_pre"] = spring_df["spring_pre"].values
    data["spring_dur"] = spring_df["spring_dur"].values
    data["spring_post"] = spring_df["spring_post"].values

    # 同步三因子到 data_raw
    data_raw["spring_pre"] = data["spring_pre"].copy()
    data_raw["spring_dur"] = data["spring_dur"].copy()
    data_raw["spring_post"] = data["spring_post"].copy()

    stationarity = check_stationarity(data, alpha=adf_alpha)
    data = apply_differencing(data, stationarity)
    data = build_lag_variables(data)
    data = _fill_lag_and_diff_nan(data, exog_meta=EXOG_META)

    if weight_df is not None:
        food_weight = weight_df["food_weight"].reindex(data.index)
    else:
        food_weight = pd.Series(30.0, index=data.index, name="food_weight")

    # 提取子项权重
    sub_weights = {}
    SUB_WEIGHT_TO_ENDOG = {
        "oil_weight": "food_oil_ring",
        "meat_weight": "food_meat_ring",
        "pork_weight": "food_pork_ring",
        "egg_weight": "food_egg_ring",
        "vegetable_weight": "food_veg_ring",
        "fruit_weight": "food_fruit_ring",
        "aquatic_weight": "food_aquatic_ring",
    }
    if weight_df is not None:
        for w_col, endog_col in SUB_WEIGHT_TO_ENDOG.items():
            if w_col in weight_df.columns:
                sub_weights[endog_col] = weight_df[w_col].reindex(data.index)

    return data, data_raw, food_weight, stationarity, sub_weights


def check_stationarity(data: pd.DataFrame, alpha: float = 0.05) -> dict:
    """对 DataFrame 各列执行 ADF 单位根检验。

    Parameters
    ----------
    data : pd.DataFrame
        待检验的数据（range索引或DatetimeIndex均可）
    alpha : float
        显著性水平，默认 0.05

    Returns
    -------
    dict
        {列名: bool}，True 表示平稳
    """
    print("\nADF单位根检验结果：")
    stationarity = {}
    for col in data.columns:
        if col in ["spring_pre", "spring_dur", "spring_post"]:
            stationarity[col] = True
            print(f"   变量{col}: 平稳（虚拟变量）")
            continue

        ser = data[col].dropna()
        if len(ser) < 30:
            stationarity[col] = True
            print(f"   变量{col}: 平稳（样本量不足）")
            continue

        adf_p = adfuller(ser)[1]
        stationarity[col] = adf_p < alpha
        print(f"   变量{col}: {'平稳' if stationarity[col] else '非平稳'} (p={adf_p:.4f})")

    return stationarity


def apply_differencing(data: pd.DataFrame, stationarity: dict) -> pd.DataFrame:
    """对非平稳外生变量执行一阶差分（内生变量和春节因子保持不变）。

    Parameters
    ----------
    data : pd.DataFrame
        待处理的数据
    stationarity : dict
        {列名: bool}，check_stationarity 的返回结果

    Returns
    -------
    pd.DataFrame
        差分后的数据（原地修改并返回）
    """
    print("\n差分处理（外生变量）：")
    endog_vars = {"food_ring", "non_food_ring", "cpi_ring", "spring_pre", "spring_dur", "spring_post"}
    for col in data.columns:
        if col in endog_vars:
            continue
        if col in stationarity and not stationarity[col]:
            print(f"   对非平稳变量{col}进行一阶差分")
            data[col] = data[col].diff()

    return data


def build_lag_variables(data: pd.DataFrame, exog_meta: dict = None) -> pd.DataFrame:
    """通过 EXOG_META 元数据驱动构建滞后变量。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    exog_meta : dict, optional
        外生变量元数据，默认使用 config.EXOG_META

    Returns
    -------
    pd.DataFrame
        含新滞后列的数据（原地修改并返回）
    """
    if exog_meta is None:
        exog_meta = EXOG_META

    for base_col, meta in exog_meta.items():
        if not meta["lags"]:
            continue
        if base_col not in data.columns:
            continue
        for lag in meta["lags"]:
            data[f"{base_col}_l{lag}"] = data[base_col].shift(lag)

    return data


def _fill_lag_and_diff_nan(data: pd.DataFrame, exog_meta: dict = None) -> pd.DataFrame:
    """补全 lag/diff 操作产生的初始 NaN，确保训练数据完整无断点。

    lag 变量 (shift): 前 N 个月无历史数据 → bfill 用最早可用值填充
    diff 变量 (diff):  首月无前值可差分 → bfill 用最早可用差分填充
    内生变量、春节因子不处理。

    Parameters
    ----------
    data : pd.DataFrame
        含 lag 和 diff 列的数据
    exog_meta : dict, optional
        外生变量元数据，用于识别 lag 列

    Returns
    -------
    pd.DataFrame
        补全后的数据（原地修改并返回）
    """
    if exog_meta is None:
        exog_meta = EXOG_META

    # 识别所有 lag 列
    lag_base_cols = {f"{base_col}_l{lag}" for base_col, meta in exog_meta.items() for lag in meta.get("lags", [])}

    filled_count = 0
    for col in data.columns:
        if col not in lag_base_cols:
            # 非内生变量、非春节因子、非 lag 列 → 可能是 diff 列
            if col in {"food_ring", "non_food_ring", "cpi_ring", "spring_pre", "spring_dur", "spring_post"}:
                continue
            if not data[col].isna().any():
                continue

        nan_count = data[col].isna().sum()
        if nan_count == 0:
            continue

        data[col] = data[col].bfill().ffill()
        filled_count += 1
        print(f"   补全 {col}: {nan_count} 个 NaN → bfill")

    if filled_count > 0:
        print(f"共补全 {filled_count} 列初始 NaN")
    return data
