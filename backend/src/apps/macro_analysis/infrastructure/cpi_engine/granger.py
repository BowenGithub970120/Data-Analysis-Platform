import logging

logger = logging.getLogger(__name__)

"""格兰杰因果检验模块"""

import logging

import pandas as pd
from statsmodels.tsa.stattools import grangercausalitytests

from .config import get_base_name

logger = logging.getLogger(__name__)


def granger_filter(
    data_raw: pd.DataFrame, food_candidate: list, nonfood_candidate: list, alpha: float = 0.1
) -> tuple[set, set]:
    """格兰杰因果预筛选。

    分别对食品/非食品候选外生变量做格兰杰检验，
    滞后1/3/6/12期，min_p < alpha 为通过。

    Parameters
    ----------
    data_raw : pd.DataFrame
        原始数据（未经差分/滞后的数据，须含 food_ring、non_food_ring 及各外生变量）
    food_candidate : list[list[str]]
        食品候选外生变量组合（含 lag 后缀的列名）
    nonfood_candidate : list[list[str]]
        非食品候选外生变量组合
    alpha : float
        显著性阈值，默认 0.1

    Returns
    -------
    tuple[set, set]
        (food_passed, nonfood_passed) — 通过检验的基础变量名集合
    """
    # 收集食品候选中的基础变量名（排除春节因子）
    food_base_vars = set()
    for combo in food_candidate:
        for var in combo:
            base = get_base_name(var)
            if base not in ("spring_pre", "spring_dur", "spring_post"):
                food_base_vars.add(base)

    # 收集非食品候选中的基础变量名
    nonfood_base_vars = set()
    for combo in nonfood_candidate:
        for var in combo:
            base = get_base_name(var)
            if base not in ("spring_pre", "spring_dur", "spring_post"):
                nonfood_base_vars.add(base)

    def _test_vars(y_col, var_list):
        passed = set()
        for var in var_list:
            if var not in data_raw.columns:
                continue
            dt = data_raw[[y_col, var]].dropna()
            if len(dt) < 30:
                continue
            try:
                g = grangercausalitytests(dt, maxlag=[1, 3, 6, 12], verbose=False)
                p1 = g[1][0]["ssr_ftest"][1]
                p3 = g[3][0]["ssr_ftest"][1]
                p6 = g[6][0]["ssr_ftest"][1]
                p12 = g[12][0]["ssr_ftest"][1]
                min_p = min(p1, p3, p6, p12)
                if min_p < alpha:
                    passed.add(var)
            except Exception as _exc:
                logger.exception("Suppressed error in granger")
                continue
        return passed

    food_passed = _test_vars("food_ring", list(food_base_vars))
    nonfood_passed = _test_vars("non_food_ring", list(nonfood_base_vars))

    logger.info(f"\n格兰杰因果预筛选（alpha={alpha}）：")
    logger.info(f"   食品候选变量通过: {sorted(food_passed) if food_passed else '(无)'}")
    logger.info(f"   非食品候选变量通过: {sorted(nonfood_passed) if nonfood_passed else '(无)'}")

    return food_passed, nonfood_passed


def granger_test_report(
    data_raw: pd.DataFrame, maxlag: int = 12, alpha: float = 0.1
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """公开的格兰杰因果检验（供外部调用/报告展示）。

    对食品环比和非食品环比分别检验一组外生变量的因果性。

    Parameters
    ----------
    data_raw : pd.DataFrame
        原始数据
    maxlag : int
        最大滞后阶数，默认 12
    alpha : float
        显著性阈值，默认 0.1

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (food_res, nonfood_res) — 食品和非食品的检验结果表
    """
    data_for_test = data_raw.copy()

    def test_core(y_col, x_list):
        res = []
        for x in x_list:
            if x not in data_for_test.columns:
                continue
            dt = data_for_test[[y_col, x]].dropna()
            if len(dt) < 30:
                continue
            g = grangercausalitytests(dt, maxlag=maxlag, verbose=False)
            p1 = g[1][0]["ssr_ftest"][1]
            p3 = g[3][0]["ssr_ftest"][1]
            p6 = g[6][0]["ssr_ftest"][1]
            p12 = g[12][0]["ssr_ftest"][1]
            min_p = min(p1, p3, p6, p12)
            res.append(
                {
                    "变量": x,
                    "滞后1期p": p1,
                    "滞后3期p": p3,
                    "滞后6期p": p6,
                    "滞后12期p": p12,
                    "最小p": min_p,
                    "通过": min_p < alpha,
                }
            )
        return pd.DataFrame(res)

    food_res = test_core(
        "food_ring", ["spring_pre", "spring_dur", "spring_post", "veg", "pork", "sow", "crb", "crude", "pmi"]
    )
    nonfood_res = test_core(
        "non_food_ring", ["spring_pre", "spring_dur", "spring_post", "crb", "crude", "pmi", "veg", "pork", "sow"]
    )
    return food_res, nonfood_res
