"""
算子库 — Level 0 核心工具函数

纯 pandas/numpy 实现，零外部依赖。
所有函数假设输入 Series 的 index 为 MultiIndex(date, symbol) 或普通 index。

来源: panda_factor/generate/factor_utils.py FactorUtils 静态方法
"""

import numpy as np
import pandas as pd

# ---------- 基础工具 ----------


def RD(S: pd.Series, D: int = 3) -> pd.Series:
    """四舍五入到 D 位小数"""
    return S.round(D)


def RET(S: pd.Series, N: int = 1) -> pd.Series:
    """返回 Series 倒数第 N 个值，保持 index"""
    return pd.Series(S.iloc[-N], index=S.index)


def REF(S: pd.Series, N: int = 1) -> pd.Series:
    """整体向后平移 N 期（产生 NaN）"""
    if hasattr(S, "series"):  # 兼容 FactorSeries
        S = S.series
    return S.shift(N)


def DIFF(S: pd.Series, N: int = 1) -> pd.Series:
    """当前值与 N 期前的差值"""
    return S.diff(N)


def STD(S: pd.Series, N: int) -> pd.Series:
    """N 日标准差"""
    return S.rolling(N).std(ddof=0)


def SUM(S: pd.Series, N: int) -> pd.Series:
    """N 日滚动求和; N=0 时为累计求和"""
    if hasattr(S, "series"):
        S = S.series
    return S.rolling(N).sum() if N > 0 else S.cumsum()


def CONST(S: pd.Series) -> pd.Series:
    """用最后一个值填充整个 Series"""
    return pd.Series(S.iloc[-1], index=S.index)


def HHV(S: pd.Series, N: int) -> pd.Series:
    """N 日最高值"""
    return S.rolling(N).max()


def LLV(S: pd.Series, N: int) -> pd.Series:
    """N 日最低值"""
    return S.rolling(N).min()


def HHVBARS(S: pd.Series, N: int) -> pd.Series:
    """N 日内最高值距今的期数"""
    return S.rolling(N).apply(lambda x: np.argmax(x[::-1]), raw=True)


def LLVBARS(S: pd.Series, N: int) -> pd.Series:
    """N 日内最低值距今的期数"""
    return S.rolling(N).apply(lambda x: np.argmin(x[::-1]), raw=True)


def MA(S: pd.Series, N: int) -> pd.Series:
    """N 日简单移动平均"""
    return S.rolling(N).mean()


def EMA(S: pd.Series, N: int) -> pd.Series:
    """指数移动平均, alpha=2/(span+1)"""
    return S.ewm(span=N, adjust=False).mean()


def SMA(S: pd.Series, N: int, M: int = 1) -> pd.Series:
    """中式 SMA, alpha=M/N"""
    return S.ewm(alpha=M / N, adjust=False).mean()


def DMA(S: pd.Series, A: float) -> pd.Series:
    """动态移动平均, 平滑因子 A, 0<A<1"""
    return S.ewm(alpha=A, adjust=False).mean()


def WMA(S: pd.Series, N: int) -> pd.Series:
    """N 日加权移动平均"""
    return S.rolling(N).apply(lambda x: x[::-1].cumsum().sum() * 2 / N / (N + 1), raw=True)


def AVEDEV(S: pd.Series, N: int) -> pd.Series:
    """N 日平均绝对偏差"""
    return S.rolling(N).apply(lambda x: np.abs(x - x.mean()).mean())


def SLOPE(S: pd.Series, N: int) -> pd.Series:
    """N 日线性回归斜率"""
    return S.rolling(N).apply(lambda x: np.polyfit(range(N), x, deg=1)[0], raw=True)


def FORCAST(S: pd.Series, N: int) -> pd.Series:
    """N 日线性回归预测值"""
    return S.rolling(N).apply(lambda x: np.polyval(np.polyfit(range(N), x, deg=1), N - 1), raw=True)


def LAST(S: pd.Series, A: int, B: int) -> pd.Series:
    """从 A 期前到 B 期前是否持续为真 (A>B, A>0, B>=0)"""
    return S.rolling(A + 1).apply(lambda x: np.all(x[::-1][B:]), raw=True).astype(bool)


def DECAYLINEAR(S: pd.Series, d: int) -> pd.Series:
    """线性衰减加权平均, 权重 d,d-1,...,1"""
    return S.rolling(d).apply(lambda x: (x * np.arange(1, d + 1)).sum() * 2 / d / (d + 1), raw=True)


def SIGN(S: pd.Series) -> pd.Series:
    """符号函数"""
    return pd.Series(np.sign(S), index=S.index)


def SIGNEDPOWER(S: pd.Series, n: float) -> pd.Series:
    """sign(X) * (abs(X) ^ n)"""
    return pd.Series(np.sign(S) * np.abs(S) ** n, index=S.index)


def ABS(S: pd.Series) -> pd.Series:
    """绝对值"""
    return pd.Series(np.abs(S), index=S.index)


def LOG(S: pd.Series) -> pd.Series:
    """自然对数"""
    return pd.Series(np.log(S), index=S.index)


def POWER(S: pd.Series, n: float) -> pd.Series:
    """幂运算"""
    return pd.Series(np.power(S, n), index=S.index)


def DELAY(S: pd.Series, period: int = 1) -> pd.Series:
    """截面滞后 (按 symbol 分组 shift)"""
    return S.groupby(level="symbol").shift(period)


def SCALE(S: pd.Series) -> pd.Series:
    """截面缩放到 [-1, 1]"""
    original_index = S.index

    def scale_group(group):
        min_val, max_val = group.min(), group.max()
        if min_val == max_val:
            return pd.Series(0, index=group.index)
        return 2 * (group - min_val) / (max_val - min_val) - 1

    result = S.groupby(level="date", group_keys=False).apply(scale_group)
    if result.index.names != original_index.names:
        result.index = original_index
    return result


def AS_FLOAT(condition: pd.Series) -> pd.Series:
    """布尔转浮点"""
    return condition.astype(float)
