"""
算子库 — Level 2 技术指标

基于 Level 0 + Level 1 算子构建的技术指标。
所有函数假设输入 Series 的 index 为 MultiIndex(date, symbol)。

来源: panda_factor/generate/factor_utils.py FactorUtils 静态方法
"""

import numpy as np
import pandas as pd

from .level0_core import (
    ABS,
    AVEDEV,
    EMA,
    HHV,
    LLV,
    MA,
    RD,
    REF,
    SMA,
    SUM,
)
from .level1_apply import COUNT, IF, MAX

# ---------- 趋势类 ----------


def MACD(CLOSE: pd.Series, SHORT: int = 12, LONG: int = 26, M: int = 9) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD 指标 → (DIF, DEA, MACD柱)"""
    DIF = EMA(CLOSE, SHORT) - EMA(CLOSE, LONG)
    DEA = EMA(DIF, M)
    MACD_HIST = (DIF - DEA) * 2
    return DIF, DEA, RD(MACD_HIST)


def DMI(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, M1: int = 14, M2: int = 6) -> pd.Series:
    """DMI 指标 → ADX 线"""
    TR = SUM(MAX(MAX(HIGH - LOW, ABS(HIGH - REF(CLOSE, 1))), ABS(LOW - REF(CLOSE, 1))), M1)
    HD = HIGH - REF(HIGH, 1)
    LD = REF(LOW, 1) - LOW
    DMP = SUM(IF((HD > 0) & (HD > LD), HD, 0), M1)
    DMM = SUM(IF((LD > 0) & (LD > HD), LD, 0), M1)
    PDI = DMP * 100 / TR
    MDI = DMM * 100 / TR
    ADX = MA(ABS(MDI - PDI) / (PDI + MDI) * 100, M2)
    return ADX


def TRIX(CLOSE: pd.Series, M1: int = 12, M2: int = 20) -> pd.Series:
    """TRIX 指标"""
    TR = EMA(EMA(EMA(CLOSE, M1), M1), M1)
    return (TR - REF(TR, 1)) / REF(TR, 1) * 100


def EXPMA(CLOSE: pd.Series, N1: int = 12, N2: int = 50) -> pd.Series:
    """EXPMA 指标 → 短期 EMA"""
    return EMA(CLOSE, N1)


def DFMA(CLOSE: pd.Series, N1: int = 10, N2: int = 50, M: int = 10) -> pd.Series:
    """DFMA 指标 → DIF 线"""
    return MA(CLOSE, N1) - MA(CLOSE, N2)


# ---------- 震荡类 ----------


def KDJ(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, N: int = 9, M1: int = 3, M2: int = 3) -> pd.Series:
    """KDJ 指标 → K 线"""
    llv = LOW.groupby(level="symbol").transform(lambda x: x.rolling(window=N, min_periods=1).min())
    hhv = HIGH.groupby(level="symbol").transform(lambda x: x.rolling(window=N, min_periods=1).max())
    rsv = (CLOSE - llv) / (hhv - llv) * 100
    alpha = 2 / (M1 + 1)
    K = rsv.groupby(level="symbol").transform(lambda x: x.ewm(alpha=alpha, min_periods=1, adjust=False).mean())
    return K


def RSI(CLOSE: pd.Series, N: int = 24) -> pd.Series:
    """RSI 指标"""
    DIF = CLOSE - REF(CLOSE, 1)
    return RD(SMA(MAX(DIF, 0), N) / SMA(ABS(DIF), N) * 100)


def WR(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, N: int = 10, N1: int = 6) -> pd.Series:
    """威廉指标 → WR 线"""
    return RD((HHV(HIGH, N) - CLOSE) / (HHV(HIGH, N) - LLV(LOW, N)) * 100)


def CCI(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, N: int = 14) -> pd.Series:
    """CCI 指标"""
    TP = (HIGH + LOW + CLOSE) / 3
    return (TP - MA(TP, N)) / (0.015 * AVEDEV(TP, N))


def BIAS(CLOSE: pd.Series, L1: int = 6, L2: int = 12, L3: int = 24) -> pd.Series:
    """乖离率 → BIAS1 线"""
    return RD((CLOSE - MA(CLOSE, L1)) / MA(CLOSE, L1) * 100)


def PSY(CLOSE: pd.Series, N: int = 12, M: int = 6) -> pd.Series:
    """心理线 → PSY 线"""
    return RD(COUNT(REF(CLOSE, 1) < CLOSE, N) / N * 100)


# ---------- 通道类 ----------


def BOLL(CLOSE: pd.Series, N: int = 20, P: int = 2) -> pd.Series:
    """布林带 → 中轨"""
    return RD(MA(CLOSE, N))


def ATR(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, N: int = 20) -> pd.Series:
    """真实波幅均值"""
    TR = MAX(MAX(HIGH - LOW, ABS(REF(CLOSE, 1) - HIGH)), ABS(REF(CLOSE, 1) - LOW))
    return MA(TR, N)


def KTN(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, N: int = 20, M: int = 10) -> pd.Series:
    """肯特纳通道 → 中轨"""
    return EMA((HIGH + LOW + CLOSE) / 3, N)


def TAQ(HIGH: pd.Series, LOW: pd.Series, N: int) -> pd.Series:
    """唐奇安通道 → 上轨"""
    return HHV(HIGH, N)


def BBI(CLOSE: pd.Series, M1: int = 3, M2: int = 6, M3: int = 12, M4: int = 20) -> pd.Series:
    """BBI 多空指标"""
    return (MA(CLOSE, M1) + MA(CLOSE, M2) + MA(CLOSE, M3) + MA(CLOSE, M4)) / 4


# ---------- 量价类 ----------


def OBV(CLOSE: pd.Series, VOL: pd.Series) -> pd.Series:
    """能量潮"""
    price_changes = CLOSE - REF(CLOSE, 1)
    signed_volume = pd.Series(
        np.where(price_changes > 0, VOL, np.where(price_changes < 0, -VOL, 0)),
        index=VOL.index,
    )
    return signed_volume.groupby(level="symbol").cumsum() / 10000


def MFI(CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, VOL: pd.Series, N: int = 14) -> pd.Series:
    """资金流量指数"""
    TYP = (HIGH + LOW + CLOSE) / 3
    raw_mf = TYP * VOL
    price_changes = TYP.groupby(level="symbol").diff()
    pos_flow = raw_mf.where(price_changes > 0, 0)
    neg_flow = raw_mf.where(price_changes < 0, 0)
    pos_sum = pos_flow.groupby(level="symbol").rolling(window=N, min_periods=1).sum().droplevel(0)
    neg_sum = neg_flow.groupby(level="symbol").rolling(window=N, min_periods=1).sum().droplevel(0)
    money_ratio = pos_sum / neg_sum.replace(0, 1e-10)
    mfi = 100 - (100 / (1 + money_ratio))
    total_flow = pos_sum + neg_sum
    mfi = np.where(total_flow == 0, 50, np.where(neg_sum == 0, 100, np.where(pos_sum == 0, 0, mfi)))
    return pd.Series(mfi, index=CLOSE.index)


def EMV(HIGH: pd.Series, LOW: pd.Series, VOL: pd.Series, N: int = 14, M: int = 9) -> pd.Series:
    """简易波动指标"""
    VOLUME = MA(VOL, N) / VOL
    MID = 100 * (HIGH + LOW - REF(HIGH + LOW, 1)) / (HIGH + LOW)
    return MA(MID * VOLUME * (HIGH - LOW) / MA(HIGH - LOW, N), N)


# ---------- 动量类 ----------


def MTM(CLOSE: pd.Series, N: int = 12, M: int = 6) -> pd.Series:
    """动量指标"""
    return CLOSE - REF(CLOSE, N)


def ROC(CLOSE: pd.Series, N: int = 12) -> pd.Series:
    """变动率指标"""
    prev = CLOSE.groupby(level="symbol").shift(N)
    return ((CLOSE - prev) / prev * 100).fillna(0)


def DPO(CLOSE: pd.Series, M1: int = 20, M2: int = 10, M3: int = 6) -> pd.Series:
    """DPO 区间振荡"""
    return CLOSE - REF(MA(CLOSE, M1), M2)


def BRAR(OPEN: pd.Series, CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, M1: int = 26) -> pd.Series:
    """BRAR 人气意愿 → AR 线"""
    return SUM(HIGH - OPEN, M1) / SUM(OPEN - LOW, M1) * 100


def MASS(HIGH: pd.Series, LOW: pd.Series, N1: int = 9, N2: int = 25, M: int = 6) -> pd.Series:
    """MASS 指标"""
    return SUM(MA(HIGH - LOW, N1) / MA(MA(HIGH - LOW, N1), N1), N2)


def ASI(OPEN: pd.Series, CLOSE: pd.Series, HIGH: pd.Series, LOW: pd.Series, M1: int = 26, M2: int = 10) -> pd.Series:
    """ASI 振动指标"""
    LC = REF(CLOSE, 1)
    AA = ABS(HIGH - LC)
    BB = ABS(LOW - LC)
    CC = ABS(HIGH - REF(LOW, 1))
    DD = ABS(LC - REF(OPEN, 1))
    R = IF((AA > BB) & (AA > CC), AA + BB / 2 + DD / 4, IF((BB > CC) & (BB > AA), BB + AA / 2 + DD / 4, CC + DD / 4))
    X = CLOSE - LC + (CLOSE - OPEN) / 2 + LC - REF(OPEN, 1)
    SI = 16 * X / R * MAX(AA, BB)
    return SUM(SI, M1)
