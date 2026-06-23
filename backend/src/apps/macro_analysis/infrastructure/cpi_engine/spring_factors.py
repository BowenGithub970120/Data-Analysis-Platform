"""春节三连续因子计算模块"""

import pandas as pd
from pandas.tseries.offsets import MonthEnd

from .config import SPRING_TABLE


def compute_spring_factors(month_ts: pd.Timestamp, spring_date_str: str) -> tuple[float, float, float]:
    """计算某个月的春节三连续因子（节前14天 / 节中7天 / 节后19天）。

    Parameters
    ----------
    month_ts : pd.Timestamp
        目标月份的时间戳
    spring_date_str : str
        该年正月初一的日期字符串 "YYYY-MM-DD"

    Returns
    -------
    tuple[float, float, float]
        (spring_pre, spring_dur, spring_post) 各因子取值 0~1
    """
    spring_date = pd.Timestamp(spring_date_str)

    # 三阶段区间
    pre_start = spring_date - pd.DateOffset(days=14)  # 节前14天开始
    pre_end = spring_date - pd.DateOffset(days=1)  # 节前最后一天
    dur_start = spring_date  # 正月初一
    dur_end = spring_date + pd.DateOffset(days=6)  # 共7天
    post_start = spring_date + pd.DateOffset(days=7)  # 节后第一天
    post_end = spring_date + pd.DateOffset(days=25)  # 节后19天

    # 月份起止
    month_start = month_ts.replace(day=1)
    month_end = month_start + MonthEnd(0)

    def overlap(start1, end1, start2, end2):
        s = max(start1, start2)
        e = min(end1, end2)
        return max(0, (e - s).days + 1)

    pre_days = overlap(month_start, month_end, pre_start, pre_end)
    dur_days = overlap(month_start, month_end, dur_start, dur_end)
    post_days = overlap(month_start, month_end, post_start, post_end)

    return pre_days / 14.0, dur_days / 7.0, post_days / 19.0


def generate_spring_factors(df_index: pd.DatetimeIndex) -> pd.DataFrame:
    """遍历整个 DataFrame 索引，生成春节三因子 DataFrame。

    Parameters
    ----------
    df_index : pd.DatetimeIndex
        DataFrame 的日期索引

    Returns
    -------
    pd.DataFrame
        包含 spring_pre、spring_dur、spring_post 三列，
        索引与输入一致，值在 0~1 之间
    """
    result = pd.DataFrame(index=df_index, columns=["spring_pre", "spring_dur", "spring_post"], dtype=float)
    result[:] = 0.0
    for ts in df_index:
        spring_str = SPRING_TABLE.get(ts.year)
        if spring_str:
            pre, dur, post = compute_spring_factors(ts, spring_str)
            result.loc[ts, "spring_pre"] = pre
            result.loc[ts, "spring_dur"] = dur
            result.loc[ts, "spring_post"] = post
    return result
