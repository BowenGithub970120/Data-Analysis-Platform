"""SARIMAX 模型训练模块"""

import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX


def train_single_sarimax(train_dt: pd.DataFrame, exog_cols: list, params: dict, is_food: bool) -> SARIMAX | None:
    """训练单个 SARIMAX 模型。

    Parameters
    ----------
    train_dt : pd.DataFrame
        训练数据（须包含内生变量 food_ring 或 non_food_ring 及外生变量列）
    exog_cols : list[str]
        外生变量列名列表
    params : dict
        SARIMAX 参数，包含 order 和 seasonal_order 键
    is_food : bool
        True=食品CPI模型，False=非食品CPI模型

    Returns
    -------
    SARIMAXResultsWrapper or None
        训练好的模型对象，失败时返回 None
    """
    exog = train_dt[exog_cols].dropna()
    endog = train_dt.loc[exog.index, "food_ring" if is_food else "non_food_ring"]

    try:
        return SARIMAX(
            endog,
            exog=exog,
            order=params["order"],
            seasonal_order=params["seasonal_order"],
            enforce_stationarity=True,
            enforce_invertibility=True,
        ).fit(disp=False, maxiter=2000)
    except Exception as e:
        print(f"   模型训练失败: {e}")
        return None


def train_long_models(
    data: pd.DataFrame,
    food_exog: list,
    nonfood_exog: list,
    long_params: dict,
    train_window_months: int | None = None,
    end_date=None,
) -> tuple:
    """训练长期CPI预测模型（食品+非食品）。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    food_exog : list[str]
        食品模型的外生变量列名
    nonfood_exog : list[str]
        非食品模型的外生变量列名
    long_params : dict
        长期模型参数，含 food 和 nonfood 键
    train_window_months : int or None
        训练窗口月数，None 表示用全部历史数据
    end_date : str or pd.Timestamp, optional
        训练截止日期，None 表示用数据最后日期

    Returns
    -------
    tuple
        (model_food, model_nonfood, train_end_date)
        - model_food: 食品CPI SARIMAX 模型
        - model_nonfood: 非食品CPI SARIMAX 模型
        - train_end_date: 训练数据的最后有效日期
    """
    if train_window_months:
        full_end = pd.Timestamp(end_date) if end_date else data.index[-1]
        start_ts = full_end - pd.DateOffset(months=train_window_months)
        train_dt = data.loc[start_ts:full_end]
    else:
        train_dt = data.loc[:end_date]

    print("\n训练长期预测模型")
    print(f"   训练数据范围：{train_dt.index.min().date()} 至 {train_dt.index.max().date()}（共 {len(train_dt)} 个月）")

    cpi_dates = train_dt["cpi_ring"].dropna().index
    train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else train_dt.index.max()

    model_food = train_single_sarimax(train_dt, food_exog, long_params["food"], True)
    model_nonfood = train_single_sarimax(train_dt, nonfood_exog, long_params["nonfood"], False)

    print("\n长期模型训练完成")
    extract_coefficients(model_food, "食品CPI模型")
    extract_coefficients(model_nonfood, "非食品CPI模型")

    return model_food, model_nonfood, train_end_date


def extract_coefficients(model, model_name: str = None) -> pd.DataFrame:
    """提取并打印 SARIMAX 模型系数。

    Parameters
    ----------
    model : SARIMAXResultsWrapper
        已训练的模型
    model_name : str, optional
        模型名称，用于打印标题

    Returns
    -------
    pd.DataFrame
        包含系数值、标准差、P值、显著性标记的 DataFrame
    """
    if model is None:
        return pd.DataFrame()

    coef_df = pd.DataFrame({"系数值": model.params, "标准差": model.bse, "P值": model.pvalues})
    coef_df["显著性"] = ""
    coef_df.loc[coef_df["P值"] < 0.001, "显著性"] = "***"
    coef_df.loc[(coef_df["P值"] >= 0.001) & (coef_df["P值"] < 0.01), "显著性"] = "**"
    coef_df.loc[(coef_df["P值"] >= 0.01) & (coef_df["P值"] < 0.05), "显著性"] = "*"

    if model_name:
        print(f"\n{model_name}系数：")
        print(coef_df.round(4).to_string())

    return coef_df
