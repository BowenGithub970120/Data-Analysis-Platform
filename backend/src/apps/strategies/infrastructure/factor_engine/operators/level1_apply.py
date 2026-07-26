"""
算子库 — Level 1 应用函数

基于 Level 0 核心函数构建的应用层算子。
所有函数假设输入 Series 的 index 为 MultiIndex(date, symbol)。

来源: panda_factor/generate/factor_utils.py FactorUtils 静态方法
"""

import numpy as np
import pandas as pd

from .level0_core import (
    SUM,
)

# ---------- 条件选择 (自实现，不依赖 level0) ----------


def IF(condition, true_value, false_value):
    """条件选择函数"""
    return pd.Series(np.where(condition, true_value, false_value), index=condition.index)


def RANK(series: pd.Series) -> pd.Series:
    """截面排名, 归一化到 [-0.5, 0.5]"""

    def rank_group(group):
        valid = group.dropna()
        if len(valid) == 0:
            return pd.Series(0, index=group.index)
        ranks = valid.rank(method="average")
        ranks = (ranks - 1) / (len(valid) - 1) - 0.5
        result = pd.Series(index=group.index)
        result.loc[valid.index] = ranks
        result.fillna(0, inplace=True)
        return result

    if not isinstance(series.index, pd.MultiIndex):
        series.index = pd.MultiIndex.from_tuples(
            [(d, s) for d, s in zip(series.index, series.index, strict=False)], names=["date", "symbol"]
        )
    elif series.index.names != ["date", "symbol"]:
        series.index.names = ["date", "symbol"]

    result = series.groupby(level="date", group_keys=False).apply(rank_group)

    if isinstance(result.index, pd.MultiIndex):
        if len(result.index.names) > 2:
            result = result.droplevel(0)
        if result.index.names != ["date", "symbol"]:
            result.index.names = ["date", "symbol"]
    return result


def RETURNS(close: pd.Series, period: int = 1) -> pd.Series:
    """收益率 (按 symbol 分组)"""

    def calc(group):
        group = group.sort_index(level="date")
        result = group.pct_change(periods=period)
        result.iloc[:period] = 0
        return result

    return close.groupby(level="symbol", group_keys=False).apply(calc)


def FUTURE_RETURNS(close: pd.Series, period: int = 1) -> pd.Series:
    """未来收益率 (按 symbol 分组)"""

    def calc(group):
        group = group.sort_index(level="date")
        shifted = group.shift(-period)
        result = (shifted - group) / group
        result.iloc[-period:] = 0
        return result

    return close.groupby(level="symbol", group_keys=False).apply(calc)


def STDDEV(series: pd.Series, window: int = 20) -> pd.Series:
    """滚动标准差 (按 symbol 分组)"""

    def rolling_std(group):
        group = group.sort_index(level="date")
        return group.rolling(window=window, min_periods=max(2, window // 4)).std()

    return series.groupby(level="symbol", group_keys=False).apply(rolling_std)


def CORRELATION(series1: pd.Series, series2: pd.Series, window: int = 20) -> pd.Series:
    """滚动相关系数"""
    if hasattr(series1, "series"):
        series1 = series1.series
    if hasattr(series2, "series"):
        series2 = series2.series
    return series1.rolling(window=window, min_periods=window // 2).corr(series2)


def MIN(series1: pd.Series, series2: "pd.Series | float") -> pd.Series:
    """逐元素取最小值"""
    if isinstance(series2, (int, float)):
        return pd.Series(np.minimum(series1, series2), index=series1.index)
    return pd.Series(np.minimum(series1, series2), index=series1.index)


def MAX(series1: pd.Series, series2: "pd.Series | float") -> pd.Series:
    """逐元素取最大值"""
    if hasattr(series1, "series"):
        series1 = series1.series
    if not isinstance(series2, (int, float)) and hasattr(series2, "series"):
        series2 = series2.series
    if isinstance(series2, (int, float)):
        return pd.Series(np.maximum(series1, series2), index=series1.index)
    return pd.Series(np.maximum(series1, series2), index=series1.index)


# ---------- 时序算子 ----------


def TS_RANK(series: pd.Series, window: int = 20) -> pd.Series:
    """时序排名"""

    def ts_rank(group):
        return group.rolling(window=window, min_periods=1).apply(lambda x: pd.Series(x).rank(pct=True).iloc[-1])

    return series.groupby(level="symbol").apply(ts_rank).droplevel(0)


def DELTA(series: pd.Series, period: int = 1) -> pd.Series:
    """差分 (按 symbol 分组)"""
    return series.groupby(level="symbol").diff(period)


def ADV(volume: pd.Series, window: int = 20) -> pd.Series:
    """N 日平均成交量"""
    return volume.groupby(level="symbol").rolling(window=window).mean().droplevel(0)


def TS_MIN(series: pd.Series, window: int = 20) -> pd.Series:
    """时序最小值"""
    return series.groupby(level="symbol").rolling(window=window, min_periods=1).min().droplevel(0)


def TS_MAX(series: pd.Series, window: int = 20) -> pd.Series:
    """时序最大值"""
    return series.groupby(level="symbol").rolling(window=window, min_periods=1).max().droplevel(0)


def TS_ARGMAX(series: pd.Series, window: int) -> pd.Series:
    """时序最大值位置, 归一化到 [0, 1]"""

    def rolling_argmax(group):
        group = group.sort_index()
        result = pd.Series(index=group.index, dtype=float)
        for i in range(len(group)):
            start_idx = max(0, i - window + 1)
            window_data = group.iloc[start_idx : i + 1]
            if window_data.isna().all():
                result.iloc[i] = np.nan
                continue
            valid = window_data.fillna(-np.inf)
            max_val = valid.max()
            positions = np.where(valid == max_val)[0]
            weights = np.exp(positions / len(window_data))
            avg_pos = np.average(positions, weights=weights)
            result.iloc[i] = avg_pos / (len(window_data) - 1) if len(window_data) > 1 else 0
        return result

    result = series.groupby(level="symbol", group_keys=False).apply(rolling_argmax)
    if isinstance(result.index, pd.MultiIndex) and len(result.index.names) > 2:
        result = result.droplevel(0)
    return result


def TS_ARGMIN(series: pd.Series, window: int = 20) -> pd.Series:
    """时序最小值位置"""

    def rolling_argmin(group):
        return group.rolling(window=window, min_periods=1).apply(lambda x: pd.Series(x).argmin())

    return series.groupby(level="symbol").apply(rolling_argmin).droplevel(0)


def TS_MEAN(series: pd.Series, window: int = 20) -> pd.Series:
    """时序移动平均"""
    return series.groupby(level="symbol").rolling(window=window, min_periods=1).mean().droplevel(0)


def DECAY_LINEAR(series: pd.Series, window: int = 20) -> pd.Series:
    """线性衰减加权平均"""
    weights = np.linspace(1, 0, window)

    def weighted_mean(x):
        return np.average(x, weights=weights[: len(x)])

    return (
        series.groupby(level="symbol").rolling(window=window, min_periods=1).apply(weighted_mean, raw=True).droplevel(0)
    )


def PRODUCT(series: pd.Series, window: int = 20) -> pd.Series:
    """滚动乘积"""
    return series.groupby(level="symbol").rolling(window=window, min_periods=1).apply(lambda x: np.prod(x)).droplevel(0)


def COVARIANCE(series1: pd.Series, series2: pd.Series, window: int = 20) -> pd.Series:
    """滚动协方差"""
    result = pd.Series(index=series1.index, dtype=float)
    for symbol in series1.index.get_level_values("symbol").unique():
        s1 = series1[series1.index.get_level_values("symbol") == symbol]
        s2 = series2[series2.index.get_level_values("symbol") == symbol]
        s1, s2 = s1.align(s2)
        result[s1.index] = s1.rolling(window=window, min_periods=window // 4).cov(s2)
    return result


def VWAP(close: pd.Series, volume: pd.Series) -> pd.Series:
    """成交量加权平均价"""
    close, volume = close.align(volume)
    pv = close * volume
    pv_sum = pv.rolling(window=20, min_periods=1).sum()
    v_sum = volume.rolling(window=20, min_periods=1).sum()
    return pv_sum / v_sum


def CAP(close: pd.Series, shares: pd.Series) -> pd.Series:
    """市值"""
    return close * shares


# ---------- 条件/逻辑算子 ----------


def COUNT(S: pd.Series, N: int) -> pd.Series:
    """COUNT(COND, N): N 日内条件为真的次数"""
    return SUM(S, N)


def EVERY(S: pd.Series, N: int) -> pd.Series:
    """EVERY(COND, N): N 日内是否全部为真"""
    return IF(SUM(S, N) == N, True, False)


def EXIST(S: pd.Series, N: int) -> pd.Series:
    """EXIST(COND, N): N 日内是否存在为真"""
    return IF(SUM(S, N) > 0, True, False)


def FILTER(S: pd.Series, N: int) -> pd.Series:
    """FILTER: 条件满足后接下来 N 期置 0"""
    result = S.copy()
    for i in range(len(S)):
        if S.iloc[i]:
            result.iloc[i + 1 : i + 1 + N] = 0
    return result


def SUMIF(S1: pd.Series, S2: pd.Series, N: int) -> pd.Series:
    """条件求和"""
    return pd.Series([s if b else np.nan for s, b in zip(S1, S2, strict=False)]).rolling(N, min_periods=1).sum()


def BARSLAST(S: pd.Series) -> pd.Series:
    """距上次条件为真的期数"""
    M = np.concatenate(([0], np.where(S, 1, 0)))
    for i in range(1, len(M)):
        M[i] = 0 if M[i] else M[i - 1] + 1
    return pd.Series(M[1:], index=S.index)


def BARSLASTCOUNT(S: pd.Series) -> pd.Series:
    """连续为真的期数"""
    rt = np.zeros(len(S) + 1)
    for i in range(len(S)):
        rt[i + 1] = rt[i] + 1 if S.iloc[i] else rt[i + 1]
    return pd.Series(rt[1:], index=S.index)


def CROSS(S1: pd.Series, S2: pd.Series) -> pd.Series:
    """金叉判断 (上穿)"""
    S1, S2 = S1.align(S2)
    return (S1 > S2) & (S1.shift(1) <= S2.shift(1))


def LONGCROSS(S1: pd.Series, S2: pd.Series, N: int) -> pd.Series:
    """维持 N 期后上穿"""
    return pd.Series(
        np.logical_and(LAST(S1 < S2, N, 1), (S1 > S2)),
        index=S1.index,
    )


def VALUEWHEN(S: pd.Series, X: pd.Series) -> pd.Series:
    """条件为真时取 X 的当前值"""
    S, X = S.align(X)

    def apply_valuewhen(group):
        s_group = S.loc[group.index]
        x_group = X.loc[group.index]
        return pd.Series(np.where(s_group, x_group, np.nan), index=group.index)

    result = X.groupby(level="symbol", group_keys=False).apply(apply_valuewhen)
    if not isinstance(result.index, pd.MultiIndex):
        result.index = pd.MultiIndex.from_tuples(
            [(d, s) for d, s in zip(result.index, result.index, strict=False)], names=["date", "symbol"]
        )
    elif result.index.names != ["date", "symbol"]:
        result.index.names = ["date", "symbol"]
    return result


def INDUSTRY_NEUTRALIZE(series: pd.Series) -> pd.Series:
    """行业中性化 (简化版: 按日期减均值)"""
    return series.groupby(level="date").apply(lambda x: x - x.mean())


# ---------- Alpha101/191 兼容别名 ----------


def CORR(series1: pd.Series, series2: pd.Series, window: int = 20) -> pd.Series:
    """CORRELATION 的缩写别名"""
    return CORRELATION(series1, series2, window)


def COPY(S: pd.Series) -> pd.Series:
    """Series 深拷贝"""
    return S.copy()


def HIGHDAY(S: pd.Series, N: int) -> pd.Series:
    """N 日内最高值距今期数（等同 HHVBARS）"""
    return S.rolling(N).apply(lambda x: np.argmax(x[::-1]), raw=True)


def MEAN(S: pd.Series, N: int = 20) -> pd.Series:
    """时序移动平均（等同 TS_MEAN）"""
    return S.groupby(level="symbol").rolling(window=N, min_periods=1).mean().droplevel(0)


def SUMAC(S: pd.Series) -> pd.Series:
    """累计求和（无窗口参数版 cumsum）"""
    return S.cumsum()


def TSMAX(S: pd.Series, N: int = 20) -> pd.Series:
    """TS_MAX 缩写别名"""
    return TS_MAX(S, N)


def TSMIN(S: pd.Series, N: int = 20) -> pd.Series:
    """TS_MIN 缩写别名"""
    return TS_MIN(S, N)


def TSRANK(S: pd.Series, N: int = 20) -> pd.Series:
    """TS_RANK 缩写别名"""
    return TS_RANK(S, N)
